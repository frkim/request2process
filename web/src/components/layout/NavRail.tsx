import { NavLink } from 'react-router-dom'
import { motion } from 'motion/react'
import { Bot, ChevronsLeft, ChevronsRight, ClipboardCheck, Database, FlaskConical, LayoutDashboard, ListChecks, Mail, MessagesSquare, Presentation, ScrollText } from 'lucide-react'
import type { ReactNode } from 'react'
import { useUi } from '../../store/ui'
import { useLive } from '../../store/live'
import { useT } from '../../i18n'
import { cx } from '../../utils/format'

interface Item { to: string; key: string; icon: ReactNode; badge?: number }
interface PresentationLink { href: string; key: string; icon: ReactNode }

export function NavRail() {
  const t = useT()
  const collapsed = useUi((s) => s.navCollapsed)
  const toggle = useUi((s) => s.toggleNav)
  const requests = useLive((s) => s.requests)
  const approvals = Object.values(requests).filter((r) => r.state === 'AwaitingApproval' || r.state === 'Escalated' || r.state === 'Failed').length
  const presentations: PresentationLink[] = [
    { href: '/presentations/internal.html', key: 'nav.internalDeck', icon: <Presentation className="size-[18px]" /> },
    { href: '/presentations/customer.html', key: 'nav.customerDeck', icon: <Presentation className="size-[18px]" /> },
  ]
  const items: Item[] = [
    { to: '/', key: 'nav.overview', icon: <LayoutDashboard className="size-[18px]" /> },
    { to: '/requests', key: 'nav.requests', icon: <ListChecks className="size-[18px]" /> },
    { to: '/approvals', key: 'nav.approvals', icon: <ClipboardCheck className="size-[18px]" />, badge: approvals },
    { to: '/agents', key: 'nav.agents', icon: <Bot className="size-[18px]" /> },
    { to: '/systems', key: 'nav.systems', icon: <Database className="size-[18px]" /> },
    { to: '/mailbox', key: 'nav.mailbox', icon: <Mail className="size-[18px]" /> },
    { to: '/assistant', key: 'nav.assistant', icon: <MessagesSquare className="size-[18px]" /> },
    { to: '/audit', key: 'nav.audit', icon: <ScrollText className="size-[18px]" /> },
    { to: '/scenarios', key: 'nav.scenarios', icon: <FlaskConical className="size-[18px]" /> },
  ]
  return (
    <motion.nav
      aria-label="Main"
      initial={false}
      animate={{ width: collapsed ? 64 : 268 }}
      transition={{ type: 'spring', stiffness: 400, damping: 38 }}
      className="sticky top-14 hidden h-[calc(100vh-3.5rem)] shrink-0 flex-col border-r border-line bg-[color-mix(in_srgb,var(--bg)_50%,transparent)] py-3 backdrop-blur-xl md:flex"
    >
      <ul className="flex flex-1 flex-col gap-0.5 px-2">
        {items.map((it) => (
          <li key={it.to}>
            <NavLink
              to={it.to}
              end={it.to === '/'}
              title={collapsed ? t(it.key) : undefined}
              className={({ isActive }) => cx(
                'group relative flex h-10 items-center gap-3 rounded-xl px-3 text-sm font-medium transition-colors',
                isActive ? 'text-fg' : 'text-subtle hover:bg-surface-2 hover:text-fg',
              )}
            >
              {({ isActive }) => (
                <>
                  {isActive && (
                    <motion.span layoutId="nav-active" className="absolute inset-0 rounded-xl bg-indigo-500/12 ring-1 ring-indigo-500/25" transition={{ type: 'spring', stiffness: 500, damping: 38 }}>
                      <span className="absolute top-2 bottom-2 left-0 w-0.5 rounded-full bg-accent-gradient" />
                    </motion.span>
                  )}
                  <span className={cx('relative shrink-0', isActive && 'text-accent')}>{it.icon}</span>
                  {!collapsed && <span className="relative truncate">{t(it.key)}</span>}
                  {!!it.badge && (
                    <span className={cx('relative grid h-5 min-w-5 place-items-center rounded-full bg-violet-500 px-1 text-[10px] font-bold text-white tabular', collapsed ? 'absolute top-1 right-1 h-4 min-w-4' : 'ml-auto')}>
                      {it.badge}
                    </span>
                  )}
                </>
              )}
            </NavLink>
          </li>
        ))}
        {presentations.map((link) => (
          <li key={link.href}>
            <a
              href={link.href}
              title={collapsed ? t(link.key) : undefined}
              className="group relative flex h-10 items-center gap-3 rounded-xl px-3 text-sm font-medium text-subtle transition-colors hover:bg-surface-2 hover:text-fg"
            >
              <span className="relative shrink-0">{link.icon}</span>
              {!collapsed && <span className="relative truncate">{t(link.key)}</span>}
            </a>
          </li>
        ))}
      </ul>
      <div className="px-2">
        <button type="button" onClick={toggle} aria-label={collapsed ? t('nav.expand') : t('nav.collapse')}
          className="flex h-9 w-full items-center gap-3 rounded-xl px-3 text-xs text-subtle hover:bg-surface-2 hover:text-fg">
          {collapsed ? <ChevronsRight className="size-4" /> : <ChevronsLeft className="size-4" />}
          {!collapsed && <span>{t('nav.collapse')}</span>}
        </button>
      </div>
    </motion.nav>
  )
}

export function MobileNav() {
  const t = useT()
  const links = [
    ['/', 'nav.overview'], ['/requests', 'nav.requests'], ['/approvals', 'nav.approvals'], ['/agents', 'nav.agents'], ['/systems', 'nav.systems'],
    ['/mailbox', 'nav.mailbox'], ['/assistant', 'nav.assistant'], ['/audit', 'nav.audit'], ['/scenarios', 'nav.scenarios'],
  ] as const
  const presentations: PresentationLink[] = [
    { href: '/presentations/internal.html', key: 'nav.internalDeck', icon: <Presentation className="size-4" /> },
    { href: '/presentations/customer.html', key: 'nav.customerDeck', icon: <Presentation className="size-4" /> },
  ]
  return (
    <nav aria-label="Main (mobile)" className="flex gap-1 overflow-x-auto border-b border-line px-3 py-2 md:hidden">
      {links.map(([to, key]) => (
        <NavLink key={to} to={to} end={to === '/'} className={({ isActive }) => cx('shrink-0 rounded-lg px-2.5 py-1 text-xs font-medium', isActive ? 'bg-indigo-500/12 text-accent' : 'text-subtle')}>
          {t(key)}
        </NavLink>
      ))}
      {presentations.map((link) => (
        <a key={link.href} href={link.href} className="flex shrink-0 items-center gap-1.5 rounded-lg px-2.5 py-1 text-xs font-medium text-subtle">
          {link.icon}
          {t(link.key)}
        </a>
      ))}
    </nav>
  )
}
