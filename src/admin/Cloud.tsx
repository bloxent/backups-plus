import { Button, http, Input, PasswordInput, Switch, toast } from '@pterodactyl/sdk';
import { useEffect, useRef, useState } from 'react';
import { Dot, Field, Stopped } from '../parts';
import { useWords, why } from '../words';
import { base, type Config, type Place } from './api';

type Kind = 'drive' | 'onedrive';
type Look = { done: boolean; ok?: boolean; account?: string; message?: string };

/** A folder of names with a slash in between, as both of them take it. */
export const isCloudFolder = (folder: string) => folder.split('/').every((name) => /^(?![ .])[^\\/:*?"<>|\p{Cc}]+(?<![ .])$/u.test(name));

/** Google Drive and OneDrive: the client of the owner, the sign-in in a window of its own, and the folder. The browser never sees a token. */
export default function Cloud({ kind, place, redirect, config, set, signIn, onSignIn, wrongAt }: { kind: Kind; place?: Place; redirect: string; config: Config; set: (some: Config) => void; signIn: string; onSignIn: (id: string) => void; wrongAt: (field: string) => string | false | undefined }) {
    const { t } = useWords();
    const [waits, setWaits] = useState(false);
    const [stopped, setStopped] = useState('');
    const [account, setAccount] = useState('');
    const attempt = useRef(0);
    const other = useRef<Window | null>(null);
    // Whoever closes the dialog no longer waits.
    useEffect(() => () => void attempt.current++, []);
    const text = (key: string) => String(config[key] ?? '');
    const work = config.work === true;
    /** Another client or another directory needs a sign-in of its own. */
    const change = (some: Config) => {
        attempt.current++;
        setWaits(false);
        setStopped('');
        onSignIn('');
        set(some);
    };
    const secretKept = place !== undefined && place.config.client === text('client');
    const already = secretKept && String(place.config.tenant ?? '') === (kind === 'onedrive' ? (work ? text('tenant') : 'consumers') : '');
    const ready = text('client') !== '' && (text('secret') !== '' || secretKept) && (!work || text('tenant') !== '');

    const go = async () => {
        const mine = ++attempt.current;
        // Opened by the click itself, or the browser holds it back.
        const window_ = window.open('', '_blank', 'popup,width=560,height=720');
        if (!window_) return setStopped(t('admin.signin_blocked'));
        // Two of them side by side would only confuse; the older one counts no longer.
        other.current?.close();
        other.current = window_;
        setStopped('');
        setWaits(true);
        try {
            const { data } = await http.post<{ id: string; url: string }>(`${base}/signin`, { kind, client: text('client'), secret: text('secret') || null, tenant: work ? text('tenant') : null, place: place?.id ?? null });
            // The other side gets no hold on this page.
            window_.opener = null;
            window_.location.replace(data.url);
            let missed = 0;
            for (const until = Date.now() + 15 * 60_000; mine === attempt.current && Date.now() < until; ) {
                await new Promise((next) => setTimeout(next, 1500));
                if (mine !== attempt.current) return;
                // One question that got lost does not end what goes on in the other window.
                const look = await http.get<Look>(`${base}/signin/${data.id}`).then((answer) => answer.data).catch((error: unknown) => {
                    if (++missed > 5 || (error as { response?: { status?: number } } | null)?.response?.status === 404) throw error;
                });
                if (!look) continue;
                missed = 0;
                if (!look.done || mine !== attempt.current) continue;
                setWaits(false);
                if (!look.ok) return setStopped(look.message ?? '');
                setAccount(look.account ?? '');
                onSignIn(data.id);
                return;
            }
        } catch (error) {
            window_.close();
            if (mine === attempt.current) setStopped(why(error, t));
        }
        if (mine === attempt.current) setWaits(false);
    };

    const steps = ([1, 2, 3, 4] as const).map((step) => (kind === 'drive' ? t(`admin.drive_step_${step}`) : t(`admin.onedrive_step_${step}`)));
    const name = signIn ? account : already ? String(place?.config.account ?? '') : '';
    const over = !signIn && already && Boolean(place?.sign);
    return (
        <>
            <Field id='bakplus-p-redirect' label={t('admin.redirect')} help={t('admin.redirect_help')} wrong={!redirect.startsWith('https://') && t('admin.redirect_https')}>
                <div className='bakplus-copy'>
                    <Input id='bakplus-p-redirect' dir='ltr' readOnly value={redirect} aria-describedby='bakplus-p-redirect-help' onFocus={(event) => event.target.select()} />
                    <Button isSecondary onClick={() => void Promise.resolve().then(() => navigator.clipboard.writeText(redirect)).then(() => toast.success(t('admin.copied'))).catch(() => document.querySelector<HTMLInputElement>('#bakplus-p-redirect')?.focus())}>
                        {t('admin.copy')}
                    </Button>
                </div>
            </Field>
            <details className='bakplus-extra' open={place === undefined || undefined}>
                <summary>{t('admin.cloud_steps')}</summary>
                <ol className='bakplus-steps bakplus:text-sm'>
                    {steps.map((step) => (
                        <li key={step}>{step}</li>
                    ))}
                </ol>
            </details>
            {kind === 'onedrive' && <Switch checked={work} onChange={(on) => change({ work: on, tenant: '' })} label={t('admin.work')} description={t('admin.work_help')} />}
            {work && (
                <Field id='bakplus-p-tenant' label={t('admin.tenant')} wrong={wrongAt('tenant')}>
                    <Input id='bakplus-p-tenant' dir='ltr' autoComplete='off' spellCheck={false} value={text('tenant')} onChange={(event) => change({ tenant: event.target.value.trim() })} />
                </Field>
            )}
            <Field id='bakplus-p-client' label={t(kind === 'drive' ? 'admin.client' : 'admin.client_app')} wrong={wrongAt('client')}>
                <Input id='bakplus-p-client' dir='ltr' autoComplete='off' spellCheck={false} value={text('client')} onChange={(event) => change({ client: event.target.value.trim() })} />
            </Field>
            <Field id='bakplus-p-client-secret' label={t('admin.client_secret')} help={secretKept ? t('admin.secret_stays') : undefined} wrong={wrongAt('secret')}>
                <PasswordInput id='bakplus-p-client-secret' dir='ltr' autoComplete='new-password' value={text('secret')} onValueChange={(value) => set({ secret: value.trim() })} />
            </Field>
            <div className='bakplus-field bakplus:grid bakplus:justify-items-start bakplus:gap-2' data-wrong={wrongAt('signin') ? '' : undefined}>
                {(signIn || already) && (
                    <p role='status' className='bakplus:flex bakplus:items-baseline bakplus:gap-2 bakplus:text-sm'>
                        <Dot tone={over ? 'bad' : 'good'} />
                        <span className='bakplus:min-w-0 bakplus:break-words'>{over ? place?.sign : name ? t('admin.signed_in_as', { name }) : t('admin.signed_in')}</span>
                    </p>
                )}
                <Button className='bakplus:min-h-10' isSecondary={Boolean(signIn) || already || waits} disabled={!ready} onClick={() => void go()}>
                    {/* Whether the other window is still open cannot be seen from here, so it can always be opened again. */}
                    {signIn || already || waits ? t('admin.signin_again') : t(kind === 'drive' ? 'admin.signin_drive' : 'admin.signin_onedrive')}
                </Button>
                {waits && (
                    <p role='status' className='bakplus:text-sm bakplus-quiet'>
                        {t('admin.signin_wait')}
                    </p>
                )}
                <Stopped text={stopped || wrongAt('signin') || ''} />
            </div>
            <Field id='bakplus-p-cloud-folder' label={t('admin.drive_folder')} help={t(kind === 'drive' ? 'admin.drive_folder_help' : 'admin.onedrive_folder_help')} wrong={wrongAt('folder')}>
                <Input id='bakplus-p-cloud-folder' dir='auto' maxLength={150} value={text('folder')} aria-describedby='bakplus-p-cloud-folder-help' onChange={(event) => set({ folder: event.target.value })} />
            </Field>
        </>
    );
}
