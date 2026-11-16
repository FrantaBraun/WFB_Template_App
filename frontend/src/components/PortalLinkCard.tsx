/**
 * Part of the With FBraun project template.
 * Author: František Braun <frantisek.braun95@gmail.com>
 * Freely available as a template for building custom applications.
 */

import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { apiFetch } from '../api/client'
import { useAuth } from '../context/AuthContext'

/** The tabs of My Account on the auth portal a link can open (the auth service's own names). */
type PortalTarget = 'profile' | 'security' | 'consents'

const LINKS: { target: PortalTarget; labelKey: string }[] = [
  { target: 'profile', labelKey: 'account.portalCard.profile' },
  { target: 'security', labelKey: 'account.portalCard.security' },
  { target: 'consents', labelKey: 'account.portalCard.consents' },
]

/**
 * Account page card linking to the user's account on the auth service (My
 * Account: profile, security settings, consents) - and the user arrives there
 * already signed in, while this application's own session stays as it is.
 *
 * The URL is made at the click, not when the card renders: the auth service
 * hands out a one-time ticket (it works once, for about a minute) inside it,
 * so it is a credential. It is therefore never put into state, a link's href,
 * the console or storage - it goes from the backend's answer straight into
 * `window.location.assign` (same tab). The backend is asked with `apiFetch`,
 * which answers an expired access token with one token refresh and a retry.
 *
 * On the way back (the portal's "Back to ..." link is a fresh page load, which
 * reads the user again) nothing is needed. When the browser's Back button
 * restores this page from its cache instead, the buttons would still be
 * disabled and what the user changed on the portal unseen - so that case
 * re-enables them and reads the user again (loadUser also sends a user whose
 * consent was withdrawn there on to /consent).
 */
export default function PortalLinkCard() {
  const { t } = useTranslation()
  const { loadUser } = useAuth()
  const [opening, setOpening] = useState<PortalTarget | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    function onPageShow(event: PageTransitionEvent) {
      if (!event.persisted) return
      setOpening(null)
      void loadUser()
    }
    window.addEventListener('pageshow', onPageShow)
    return () => window.removeEventListener('pageshow', onPageShow)
  }, [loadUser])

  async function open(target: PortalTarget) {
    setError(null)
    setOpening(target)
    try {
      const resp = await apiFetch('/api/auth/portal-link', {
        method: 'POST',
        body: JSON.stringify({ target }),
      })
      if (!resp.ok) {
        // 403: the auth service does not take this sign-in as one made through
        // this application (an older session without the claims the link
        // needs) - signing in once more makes a new one. Anything else: neutral.
        setError(resp.status === 403 ? t('account.portalCard.signInAgain') : t('account.portalCard.error'))
        setOpening(null)
        return
      }
      const { url } = await resp.json()
      if (typeof url !== 'string') throw new Error('no url')
      // Same tab, at once; the page is left, so the buttons stay disabled.
      window.location.assign(url)
    } catch {
      setError(t('account.portalCard.error'))
      setOpening(null)
    }
  }

  return (
    <div className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
      <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-600 dark:text-slate-400">
        {t('account.portalCard.title')}
      </h2>

      <p className="text-sm text-slate-600 dark:text-slate-400">{t('account.portalCard.description')}</p>

      <div className="flex flex-wrap gap-3">
        {LINKS.map(({ target, labelKey }) => (
          <button
            key={target}
            type="button"
            disabled={opening !== null}
            onClick={() => open(target)}
            className={
              target === 'profile'
                ? 'rounded-lg bg-slate-900 px-4 py-2 font-medium text-slate-100 disabled:opacity-50 dark:bg-slate-100 dark:text-slate-900'
                : 'rounded-lg border border-slate-200 px-4 py-2 font-medium text-slate-900 disabled:opacity-50 dark:border-slate-700 dark:text-slate-100'
            }
          >
            {opening === target ? t('account.portalCard.opening') : t(labelKey)}
          </button>
        ))}
      </div>

      {error && (
        <p role="alert" className="text-sm text-red-600 dark:text-red-400">
          {error}
        </p>
      )}
    </div>
  )
}
