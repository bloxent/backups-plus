<?php

declare(strict_types=1);

namespace Backups;

use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;
use Illuminate\Http\Response;
use Node\Trouble;
use Pterodactyl\Models\User;

/** The way of the owner to Google or Microsoft and back. The first two are routes of the admin API, the last one is where the browser returns to. */
final readonly class SignInController
{
    public function begin(Request $request): JsonResponse
    {
        $asked = $request->validate(['kind' => 'required|in:drive,onedrive', 'place' => 'nullable|integer', ...self::client()]);
        $old = isset($asked['place']) ? Place::query()->where('kind', $asked['kind'])->findOrFail($asked['place']) : null;
        // The stored secret goes with the client it belongs to, and with no other.
        $secret = $asked['secret'] ?? (($old->config['client'] ?? null) === $asked['client'] ? $old->config['secret'] : null);
        if ($secret === null) {
            throw new Refusal('client_secret');
        }

        return new JsonResponse(Cloud::begin($asked['kind'], ['client' => $asked['client'], 'secret' => $secret, 'tenant' => $asked['tenant'] ?? null], $request->user()), 201);
    }

    /** What makes up a client, in the form and here. @return array<string, string> */
    public static function client(string $before = ''): array
    {
        return ["{$before}client" => 'required|string|max:300|regex:/^[\x21-\x7e]+$/', "{$before}secret" => 'nullable|string|max:500|regex:/^[\x21-\x7e]+$/', "{$before}tenant" => 'nullable|string|max:200|regex:/^[A-Za-z0-9][A-Za-z0-9.-]+$/'];
    }

    public function look(Request $request, string $signin): JsonResponse
    {
        return new JsonResponse(Cloud::look($signin, $request->user()));
    }

    public function back(Request $request): Response
    {
        $user = $request->user();
        abort_unless($user instanceof User && $user->root_admin === true, 403);

        return Language::of($user, function () use ($request, $user): Response {
            try {
                Cloud::back($request->query(), $user);

                return self::page(true, trans('ext-backups-plus::ui.admin.signin_done'));
            } catch (Refusal|Trouble $trouble) {
                return self::page(false, Refusal::words($trouble->reason));
            }
        });
    }

    /** A page of one sentence. The dialog in the other window knows already. */
    private static function page(bool $good, string $words): Response
    {
        [$language, $side, $words, $nonce] = [str_replace('_', '-', app()->getLocale()), app()->getLocale() === 'ar' ? 'rtl' : 'ltr', e($words), bin2hex(random_bytes(12))];
        $close = $good ? "<script nonce=\"$nonce\">window.close()</script>" : '';

        return new Response(<<<HTML
            <!doctype html><html lang="$language" dir="$side"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Backups</title>
            <style nonce="$nonce">:root{color-scheme:light dark}body{font:1rem/1.6 system-ui,sans-serif;max-width:32rem;margin:20vh auto;padding:0 1.5rem}</style></head><body><p>$words</p>$close</body></html>
            HTML, $good ? 200 : 422, ['Content-Type' => 'text/html; charset=utf-8', 'Cache-Control' => 'no-store', 'Referrer-Policy' => 'no-referrer', 'Content-Security-Policy' => "default-src 'none'; style-src 'nonce-$nonce'; script-src 'nonce-$nonce'; frame-ancestors 'none'; base-uri 'none'"]);
    }
}
