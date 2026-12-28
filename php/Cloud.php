<?php

declare(strict_types=1);

namespace Backups;

use Closure;
use Illuminate\Http\Client\ConnectionException;
use Illuminate\Http\Client\PendingRequest;
use Illuminate\Http\Client\Response;
use Illuminate\Support\Facades\Cache;
use Illuminate\Support\Facades\Crypt;
use Illuminate\Support\Facades\Http;
use Illuminate\Support\Str;
use Node\Program;
use Node\Trouble;
use Pterodactyl\Models\Node;
use Pterodactyl\Models\User;

/**
 * Google Drive and OneDrive: the sign-in of the owner, and tokens that never run out. The owner makes a client of their own there, so nobody
 * stands between the panel and the account. Tokens lie encrypted in the storage's config and reach nobody but the program on the node.
 */
final class Cloud
{
    public const array KINDS = ['drive', 'onedrive'];

    /** What is renewed all the time, unlike the rest of the config. `out` is the code of a sign-in that is over. */
    private const array TOKENS = ['refresh', 'access', 'until', 'out'];

    /** Somebody who signs in has this long, and as long again to finish the storage. */
    private const int SECONDS = 900;

    /** A job that begins has this many seconds left at least. Longer ones get the next token by themselves. */
    private const int LEFT = 900;

    /** The rights that are asked for: only what this client makes itself. An organisation's OneDrive knows no such folder. */
    private const string GOOGLE = 'https://www.googleapis.com/auth/drive.file';

    private const string PERSON = 'Files.ReadWrite.AppFolder';

    private const string ORGANISATION = 'Files.ReadWrite';

    public static function is(Place $place): bool
    {
        return in_array($place->kind, self::KINDS, true);
    }

    /** Where Google and Microsoft send people back to. The owner types it in there, so it is always this one. */
    public static function redirect(): string
    {
        return rtrim((string) config('app.url'), '/').'/extensions/backups-plus/signed-in';
    }

    /**
     * Sends somebody to Google or Microsoft.
     *
     * @param array{client: string, secret: string, tenant?: string|null} $client
     * @return array{id: string, url: string}
     */
    public static function begin(string $kind, array $client, User $user): array
    {
        $tenant = $kind === 'onedrive' ? ($client['tenant'] ?? null) ?: 'consumers' : null;
        [$id, $state, $verifier] = [Str::random(40), self::random(), self::random()];
        self::keep($id, ['user' => $user->id, 'kind' => $kind, 'client' => $client['client'], 'secret' => $client['secret'], 'tenant' => $tenant, 'verifier' => $verifier, 'redirect' => self::redirect(), 'end' => null]);
        Cache::put('bakplus:signin-state:'.hash('sha256', $state), Crypt::encryptString($id), self::SECONDS);
        $asks = ['client_id' => $client['client'], 'redirect_uri' => self::redirect(), 'response_type' => 'code', 'state' => $state, 'code_challenge' => self::plain(hash('sha256', $verifier, true)), 'code_challenge_method' => 'S256'];

        return ['id' => $id, 'url' => $kind === 'drive'
            // Only with both of the last ones does Google hand out a refresh token every time.
            ? 'https://accounts.google.com/o/oauth2/v2/auth?'.http_build_query($asks + ['scope' => self::GOOGLE, 'access_type' => 'offline', 'prompt' => 'consent select_account'], '', '&', PHP_QUERY_RFC3986)
            : "https://login.microsoftonline.com/$tenant/oauth2/v2.0/authorize?".http_build_query($asks + ['scope' => self::scope($tenant), 'response_mode' => 'query', 'prompt' => 'select_account'], '', '&', PHP_QUERY_RFC3986)];
    }

    /** Somebody came back. @param array<string, mixed> $said state, code and error of the address */
    public static function back(array $said, User $user): void
    {
        $text = fn (string $what): string => is_string($said[$what] ?? null) && strlen($said[$what]) <= 5000 ? $said[$what] : '';
        $key = hash('sha256', $text('state'));
        $id = Cache::get("bakplus:signin-state:$key");
        // Whoever is first gets it, also when two answers come at the same moment.
        if ($id === null || ! Cache::add("bakplus:signin-used:$key", 1, self::SECONDS + 60)) {
            throw new Refusal('signin_expired');
        }
        $id = Crypt::decryptString($id);
        $attempt = self::read($id);
        if ($attempt === null || $attempt['end'] !== null) {
            throw new Refusal('signin_expired');
        }
        if ($attempt['user'] !== $user->id) {
            // Used up all the same: this state is known to somebody else now.
            throw new Refusal('signin_other');
        }
        Cache::forget("bakplus:signin-state:$key");
        try {
            if ($text('error') !== '' || $text('code') === '') {
                throw new Refusal(in_array($text('error'), ['access_denied', 'consent_required'], true) || $text('error') === '' ? 'signin_refused' : 'signin_failed');
            }
            $attempt['end'] = ['ok' => true, 'config' => self::first($attempt, $text('code'))];
        } catch (Refusal|Trouble $trouble) {
            $attempt['end'] = ['ok' => false, 'code' => $trouble->reason];
            throw $trouble;
        } finally {
            self::keep($id, $attempt);
        }
    }

    /** How far a sign-in is, for the dialog that waits. @return array<string, mixed> */
    public static function look(string $id, User $user): array
    {
        $attempt = self::read($id);
        abort_if($attempt === null || $attempt['user'] !== $user->id, 404);
        $end = $attempt['end'];

        return match (true) {
            $end === null => ['done' => false],
            $end['ok'] => ['done' => true, 'ok' => true, 'account' => $end['config']['account'] ?? ''],
            default => ['done' => true, 'ok' => false, 'message' => Refusal::words($end['code'])],
        };
    }

    /** What a finished sign-in brought, for the config of the storage. @return array<string, mixed> */
    public static function result(string $id, string $kind, string $client, ?string $tenant, User $user): array
    {
        $attempt = self::read($id);
        if ($attempt === null || $attempt['user'] !== $user->id || ! ($attempt['end']['ok'] ?? false) || $attempt['kind'] !== $kind || $attempt['client'] !== $client || ($kind === 'onedrive' && $attempt['tenant'] !== ($tenant ?: 'consumers'))) {
            throw new Refusal('signin_first');
        }

        return $attempt['end']['config'];
    }

    /** The place as it can be used now: with a token that lasts for a while. Throws when the sign-in is over. */
    public static function fresh(Place $place): void
    {
        $is = $place->config;
        if (isset($is['out'])) {
            throw new Trouble($is['out']);
        }
        if ($is['until'] > time() + self::LEFT) {
            return;
        }
        try {
            self::renewed($place);
        } catch (Trouble $trouble) {
            // Google or Microsoft cannot be asked now, but the token they gave last still opens the storage.
            if ($trouble->reason !== 'cloud_silent' || $is['until'] < time() + 60) {
                throw $trouble;
            }
        }
    }

    /**
     * A new token now. Microsoft gives a new refresh token with each, so whoever comes second takes what the first one has stored and does
     * not ask again. A place that is only being tried is renewed for this moment.
     */
    public static function renewed(Place $place): void
    {
        if (! $place->exists || ($place->config['signed'] ?? null) !== (Place::query()->find($place->id)?->config['signed'] ?? null)) {
            $place->config = [...array_diff_key($place->config, ['out' => 0]), ...self::renew($place->config)];

            return;
        }
        $had = $place->config['access'] ?? '';
        self::alone($place->id, function () use ($place, $had): void {
            $row = Place::query()->find($place->id) ?? throw new Refusal('place_gone');
            if ($row->config['signed'] !== $place->config['signed']) {
                throw new Trouble('cloud_silent');
            }
            if ($row->config['access'] === $had || $row->config['until'] < time() + self::LEFT) {
                try {
                    $row->config = [...array_diff_key($row->config, ['out' => 0]), ...self::renew($row->config)];
                } catch (Trouble $trouble) {
                    if ($trouble->reason !== 'cloud_silent') {
                        $row->config = ['out' => $trouble->reason] + $row->config;
                        $row->save();
                        self::newest($place, $row);
                    }
                    throw $trouble;
                }
                $row->save();
            }
            self::newest($place, $row);
        });
    }

    /**
     * Is the sign-in still good? Asked when a node says no, by the test of the owner, and once a day. What is wrong stays at the place, and
     * then only the owner's own test asks again.
     */
    public static function ask(Place $place, bool $again = false): void
    {
        if (self::is($place) && ($again || ! isset(Place::query()->find($place->id)?->config['out']))) {
            try {
                self::renewed($place);
            } catch (Trouble|Refusal) {
                // It stands at the place now, or nobody could be asked.
            }
        }
    }

    /** Once a day: a sign-in nobody uses runs out after some months. One that is over is not asked about again. */
    public static function daily(): void
    {
        foreach (Place::query()->whereIn('kind', self::KINDS)->get() as $place) {
            self::ask($place);
        }
    }

    /** Saves a place that was open for a while, without putting older tokens over the ones that were stored meanwhile. */
    public static function save(Place $place): void
    {
        if (! self::is($place) || ! $place->exists) {
            $place->save();

            return;
        }
        self::alone($place->id, function () use ($place): void {
            self::newest($place);
            $place->save();
        });
    }

    /** The same sign-in has one set of tokens, the stored one. */
    public static function newest(Place $place, ?Place $row = null): void
    {
        $row ??= self::is($place) && $place->exists ? Place::query()->find($place->id) : null;
        if ($row !== null && ($row->config['signed'] ?? null) === ($place->config['signed'] ?? null)) {
            $tokens = array_flip(self::TOKENS);
            $place->config = array_diff_key($place->config, $tokens) + array_intersect_key($row->config, $tokens);
        }
    }

    /** A place that begins a new line of tokens, because the owner typed another secret. @param array<string, mixed> $config @return array<string, mixed> */
    public static function again(array $config): array
    {
        return [...array_diff_key($config, ['out' => 0]), ...self::renew($config), 'signed' => Str::random(16)];
    }

    /** Why this node cannot use Google Drive and OneDrive, or null: its program is older than they are, or was installed without them. */
    public static function whyNot(Node $node): ?string
    {
        $reason = Program::on($node)->whyNot('backup_clouds');

        return in_array($reason, ['old', 'not_there'], true) ? 'no_rclone' : $reason;
    }

    /** As the program on the node wants it. @return array<string, mixed> */
    public static function store(Place $place, string $folder): array
    {
        self::fresh($place);
        $is = $place->config;
        $store = ['kind' => $place->kind, 'folder' => $folder, 'sign_in' => ['client' => $is['client'], 'secret' => $is['secret'], 'access' => $is['access'], 'refresh' => $is['refresh'], 'until' => gmdate('Y-m-d\TH:i:s\Z', $is['until'])]];

        return $place->kind === 'drive' ? $store : $store + ['tenant' => $is['tenant'], 'drive' => $is['drive'], 'root' => $is['root'] ?? ''];
    }

    /** @param array<string, mixed> $attempt @return array<string, mixed> */
    private static function first(array $attempt, string $code): array
    {
        [$client, $tenant] = [['client' => $attempt['client'], 'secret' => $attempt['secret']], $attempt['tenant']];
        $got = self::token($attempt['kind'], $tenant, $client, ['grant_type' => 'authorization_code', 'code' => $code, 'redirect_uri' => $attempt['redirect'], 'code_verifier' => $attempt['verifier']]);
        if ($got['refresh'] === null) {
            throw new Refusal('signin_no_refresh');
        }
        // Google lets people untick a right. What was not given is missed later, so it is looked for now.
        $right = $attempt['kind'] === 'drive' ? self::GOOGLE : ($tenant === 'consumers' ? self::PERSON : self::ORGANISATION);
        if ($got['scope'] !== null && ! in_array(strtolower($right), array_map(fn (string $one): string => (string) preg_replace('#^https://graph\.microsoft\.com/#', '', strtolower($one)), explode(' ', $got['scope'])), true)) {
            throw new Refusal('signin_no_right');
        }
        $tokens = $client + ['signed' => Str::random(16), 'refresh' => $got['refresh'], 'access' => $got['access'], 'until' => $got['until']];
        if ($attempt['kind'] === 'drive') {
            $about = self::about('https://www.googleapis.com/drive/v3/about?fields=user', $got['access']);

            return $tokens + ['drive' => self::word($about['user']['permissionId'] ?? null), 'account' => self::name($about['user']['emailAddress'] ?? $about['user']['displayName'] ?? '')];
        }
        if ($tenant === 'consumers') {
            $folder = self::about('https://graph.microsoft.com/v1.0/me/drive/special/approot', $got['access']);

            // Microsoft's own example of this answer has no parentReference. The id of a file begins with that of its drive there.
            $drive = $folder['parentReference']['driveId'] ?? (is_string($folder['id'] ?? null) && str_contains($folder['id'], '!') ? strstr($folder['id'], '!', true) : null);

            return $tokens + ['tenant' => $tenant, 'drive' => self::word($drive), 'root' => self::word($folder['id'] ?? null), 'account' => self::name($folder['createdBy']['user']['email'] ?? $folder['createdBy']['user']['displayName'] ?? '')];
        }
        $drive = self::about('https://graph.microsoft.com/v1.0/me/drive', $got['access']);

        return $tokens + ['tenant' => $tenant, 'drive' => self::word($drive['id'] ?? null), 'account' => self::name($drive['owner']['user']['email'] ?? $drive['owner']['user']['displayName'] ?? '')];
    }

    /** @param array<string, mixed> $config @return array<string, mixed> */
    private static function renew(array $config): array
    {
        $got = self::token(isset($config['tenant']) ? 'onedrive' : 'drive', $config['tenant'] ?? null, $config, ['grant_type' => 'refresh_token', 'refresh_token' => $config['refresh']]);

        // Google keeps the one there is and sends none.
        return ['access' => $got['access'], 'until' => $got['until'], 'refresh' => $got['refresh'] ?? $config['refresh']];
    }

    /** @param array<string, mixed> $client @param array<string, string> $asks @return array{access: string, until: int, refresh: string|null, scope: string|null} */
    private static function token(string $kind, ?string $tenant, array $client, array $asks): array
    {
        $url = $kind === 'drive' ? 'https://oauth2.googleapis.com/token' : 'https://login.microsoftonline.com/'.rawurlencode((string) $tenant).'/oauth2/v2.0/token';
        $answer = self::send(fn (PendingRequest $http): Response => $http->asForm()->post($url, $asks + ['client_id' => $client['client'], 'client_secret' => $client['secret']]));
        $said = (array) $answer->json();
        $error = is_string($said['error'] ?? null) ? $said['error'] : '';
        if (in_array($error, ['invalid_grant', 'interaction_required', 'consent_required', 'login_required'], true)) {
            throw new Trouble($asks['grant_type'] === 'refresh_token' ? 'store_signed_out' : 'signin_expired');
        }
        if (in_array($error, ['invalid_client', 'unauthorized_client', 'deleted_client'], true)) {
            throw new Trouble('store_client');
        }
        if (! $answer->successful() || ! is_string($said['access_token'] ?? null) || $said['access_token'] === '') {
            throw new Trouble('cloud_silent', [], mb_substr("HTTP {$answer->status()} ".preg_replace('/[^\w -]/', '', $error), 0, 100));
        }

        return ['access' => $said['access_token'], 'until' => time() + max(0, (int) ($said['expires_in'] ?? 3600)), 'refresh' => is_string($said['refresh_token'] ?? null) && $said['refresh_token'] !== '' ? $said['refresh_token'] : null, 'scope' => is_string($said['scope'] ?? null) ? $said['scope'] : null];
    }

    /** @return array<string, mixed> */
    private static function about(string $url, string $access): array
    {
        $answer = self::send(fn (PendingRequest $http): Response => $http->withToken($access)->get($url));
        if ($answer->successful()) {
            return (array) $answer->json();
        }
        $reasons = json_encode($answer->json('error')) ?: '';
        throw new Trouble(match (true) {
            preg_match('/accessNotConfigured|SERVICE_DISABLED/', $reasons) === 1 => 'store_off',
            in_array($answer->status(), [401, 403], true) => 'store_rights',
            $answer->status() === 404 => 'signin_no_drive',
            default => 'cloud_silent',
        });
    }

    /** Only ever to the addresses above, with an end to time and size. */
    private static function send(Closure $ask): Response
    {
        try {
            $answer = $ask(Http::acceptJson()->withHeaders(['User-Agent' => 'Byteprint-Backups'])->connectTimeout(5)->timeout(12)->withOptions(['allow_redirects' => false, 'progress' => function (int $all, int $got): void {
                if ($got > 1 << 20) {
                    throw new ConnectionException('This answer has no end.');
                }
            }]));
        } catch (\Throwable) {
            // The words of the client may hold the question, and that one holds secrets.
            throw new Trouble('cloud_silent');
        }

        return $answer;
    }

    /** One after the other for one place. The question inside takes 12 seconds at most. */
    private static function alone(int $place, Closure $work): void
    {
        try {
            Cache::lock("bakplus:cloud:$place", 40)->block(30, $work);
        } catch (\Illuminate\Contracts\Cache\LockTimeoutException) {
            throw new Trouble('cloud_silent');
        }
    }

    private static function scope(string $tenant): string
    {
        return ($tenant === 'consumers' ? self::PERSON : self::ORGANISATION).' offline_access';
    }

    /** An id of theirs, which goes into addresses on the node. */
    private static function word(mixed $id): string
    {
        return is_string($id) && preg_match('/^[A-Za-z0-9._!-]{1,200}$/', $id) === 1 ? $id : throw new Refusal('signin_no_drive');
    }

    private static function name(mixed $name): string
    {
        return is_string($name) ? mb_substr(trim((string) preg_replace('/\p{C}+/u', '', $name)), 0, 200) : '';
    }

    /** @param array<string, mixed> $attempt */
    private static function keep(string $id, array $attempt): void
    {
        Cache::put("bakplus:signin:$id", Crypt::encrypt($attempt), $attempt['end'] === null ? self::SECONDS : 2 * self::SECONDS);
    }

    /** @return array<string, mixed>|null */
    private static function read(string $id): ?array
    {
        $kept = Cache::get("bakplus:signin:$id");

        return $kept === null ? null : Crypt::decrypt($kept);
    }

    private static function random(): string
    {
        return self::plain(random_bytes(32));
    }

    private static function plain(string $bytes): string
    {
        return rtrim(strtr(base64_encode($bytes), '+/', '-_'), '=');
    }
}
