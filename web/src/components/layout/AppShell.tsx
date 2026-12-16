import { useEffect, useState } from 'react'
import { Link, useLocation, useOutlet } from 'react-router-dom'
import { AnimatePresence, motion } from 'motion/react'
import { AlertTriangle, CheckCircle2, Info, WifiOff, X, XCircle } from 'lucide-react'
import { TopBar } from './TopBar'
import { MobileNav, NavRail } from './NavRail'
import { SettingsFlyout } from './SettingsFlyout'
import { useLive } from '../../store/live'
import { useT } from '../../i18n'
import { cx } from '../../utils/format'
import { pageTransition } from '../../utils/motion'

function Toasts() {
  const toasts = useLive((s) => s.toasts)
  const dismiss = useLive((s) => s.dismissToast)
  return (
    <div className="pointer-events-none fixed top-16 right-4 z-[80] flex w-[360px] max-w-[calc(100vw-2rem)] flex-col gap-2" aria-live="polite" role="region" aria-label="Notifications">
      <AnimatePresence initial={false}>
        {toasts.map((t) => {
          const Icon = t.level === 'success' ? CheckCircle2 : t.level === 'warning' ? AlertTriangle : t.level === 'error' ? XCircle : Info
          const tone = t.level === 'success' ? 'text-emerald-500' : t.level === 'warning' ? 'text-amber-500' : t.level === 'error' ? 'text-rose-500' : 'text-sky-500'
          const bar = t.level === 'success' ? 'bg-emerald-500' : t.level === 'warning' ? 'bg-amber-500' : t.level === 'error' ? 'bg-rose-500' : 'bg-sky-500'
          return (
            <motion.div
              key={t.id}
              layout
              initial={{ opacity: 0, x: 40, scale: 0.96 }}
              animate={{ opacity: 1, x: 0, scale: 1 }}
              exit={{ opacity: 0, x: 40, scale: 0.96, transition: { duration: 0.18 } }}
              transition={{ type: 'spring', stiffness: 420, damping: 32 }}
              className="panel-solid pointer-events-auto relative overflow-hidden"
            >
              <span className={cx('absolute top-0 bottom-0 left-0 w-1', bar)} />
              <div className="flex items-start gap-3 py-3 pr-2 pl-4">
                <Icon className={cx('mt-0.5 size-5 shrink-0', tone)} aria-hidden />
                <div className="min-w-0 flex-1">
                  <p className="text-sm font-medium text-fg">{t.title}</p>
                  {t.detail && <p className="mt-0.5 text-xs text-muted">{t.detail}</p>}
                  {t.requestId && <Link to={`/requests/${t.requestId}`} onClick={() => dismiss(t.id)} className="mt-1 inline-block font-mono text-xs text-accent hover:underline">{t.requestId} →</Link>}
                </div>
                <button type="button" aria-label="Dismiss" onClick={() => dismiss(t.id)} className="rounded-md p-1 text-subtle hover:bg-surface-2 hover:text-fg"><X className="size-3.5" /></button>
              </div>
            </motion.div>
          )
        })}
      </AnimatePresence>
    </div>
  )
}

function OfflineBanner() {
  const t = useT()
  const reachable = useLive((s) => s.apiReachable)
  const conn = useLive((s) => s.conn)
  // Avoid flashing the banner during the very first connection attempt.
  const [grace, setGrace] = useState(true)
  useEffect(() => {
    const id = window.setTimeout(() => setGrace(false), 2500)
    return () => window.clearTimeout(id)
  }, [])
  const show = !grace && (!reachable || conn === 'reconnecting')
  return (
    <AnimatePresence>
      {show && (
        <motion.div
          initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }} exit={{ height: 0, opacity: 0 }}
          className="overflow-hidden"
          role="alert"
        >
          <div className="mb-4 flex items-center gap-3 rounded-xl border border-amber-500/30 bg-amber-500/10 px-4 py-2.5 text-sm text-amber-800 dark:text-amber-200">
            <WifiOff className="size-4 shrink-0" />
            <span className="font-medium">{reachable ? t('top.reconnecting') : t('offline.title')}</span>
            <span className="text-xs opacity-80">{t('offline.detail')}</span>
            <span className="ml-auto flex gap-1" aria-hidden>
              {[0, 1, 2].map((i) => <span key={i} className="typing-dot size-1.5 rounded-full bg-amber-500" style={{ animationDelay: `${i * 0.15}s` }} />)}
            </span>
          </div>
        </motion.div>
      )}
    </AnimatePresence>
  )
}

export function AppShell() {
  const outlet = useOutlet()
  const location = useLocation()
  const segs = location.pathname.split('/').filter(Boolean)
  const key = segs[0] === 'requests' && segs[1] ? location.pathname : `/${segs[0] ?? ''}`
  return (
    <div className="min-h-screen">
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-[90] focus:rounded-lg focus:bg-elevated focus:px-3 focus:py-2">Skip to content</a>
      <TopBar />
      <MobileNav />
      <div className="flex">
        <NavRail />
        <main id="main" className="min-w-0 flex-1 px-3 py-4 sm:px-5 lg:px-7 lg:py-6">
          <OfflineBanner />
          <AnimatePresence mode="wait" initial={false}>
            <motion.div key={key} {...pageTransition}>
              {outlet}
            </motion.div>
          </AnimatePresence>
        </main>
      </div>
      <SettingsFlyout />
      <Toasts />
    </div>
  )
}
