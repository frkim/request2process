import { useMemo } from 'react'
import { useNavigate } from 'react-router-dom'
import { AnimatePresence, motion } from 'motion/react'
import type { State } from '../api/types'
import { useLive } from '../store/live'
import { STATE_TONE, TONE } from '../utils/meta'
import { useReducedMotion } from '../utils/hooks'
import { useT } from '../i18n'

const W = 1160
const H = 300
const MAIN_Y = 150

const NODES: Record<State, { x: number; y: number }> = {
  Received: { x: 50, y: MAIN_Y },
  Qualified: { x: 160, y: MAIN_Y },
  Extracted: { x: 270, y: MAIN_Y },
  Enriched: { x: 380, y: MAIN_Y },
  Checked: { x: 490, y: MAIN_Y },
  ProposalReady: { x: 600, y: MAIN_Y },
  Executing: { x: 790, y: MAIN_Y },
  Executed: { x: 900, y: MAIN_Y },
  Replied: { x: 1010, y: MAIN_Y },
  Closed: { x: 1110, y: MAIN_Y },
  AwaitingRequester: { x: 325, y: 52 },
  AwaitingApproval: { x: 695, y: 52 },
  Rejected: { x: 160, y: 252 },
  Escalated: { x: 695, y: 252 },
  Failed: { x: 845, y: 252 },
}

const EDGES: [State, State][] = [
  ['Received', 'Qualified'], ['Qualified', 'Extracted'], ['Extracted', 'Enriched'], ['Enriched', 'Checked'],
  ['Checked', 'ProposalReady'], ['ProposalReady', 'Executing'], ['Executing', 'Executed'], ['Executed', 'Replied'],
  ['Replied', 'Closed'], ['ProposalReady', 'AwaitingApproval'], ['AwaitingApproval', 'Executing'],
  ['Qualified', 'Rejected'], ['Extracted', 'AwaitingRequester'], ['AwaitingRequester', 'Enriched'],
  ['ProposalReady', 'Escalated'], ['AwaitingApproval', 'Escalated'], ['Executing', 'Failed'], ['Failed', 'Escalated'],
  ['Escalated', 'AwaitingApproval'],
]

function pathFor(from: State, to: State): string {
  const a = NODES[from]
  const b = NODES[to]
  if (!a || !b) return ''
  if (a.y === b.y) {
    if (b.x > a.x) return `M${a.x},${a.y} L${b.x},${b.y}`
    const lift = a.y === MAIN_Y ? -70 : 50
    return `M${a.x},${a.y} C${a.x},${a.y + lift} ${b.x},${b.y + lift} ${b.x},${b.y}`
  }
  const mx = (a.x + b.x) / 2
  return `M${a.x},${a.y} C${mx},${a.y} ${mx},${b.y} ${b.x},${b.y}`
}

export function ProcessFlow() {
  const kpis = useLive((s) => s.kpis)
  const requests = useLive((s) => s.requests)
  const pulses = useLive((s) => s.pulses)
  const reduce = useReducedMotion()
  const navigate = useNavigate()
  const t = useT()

  const counts = useMemo(() => {
    const fromStore: Partial<Record<State, number>> = {}
    for (const r of Object.values(requests)) fromStore[r.state] = (fromStore[r.state] ?? 0) + 1
    if (kpis?.byState && Object.keys(kpis.byState).length > 0) return { ...fromStore, ...kpis.byState }
    return fromStore
  }, [kpis, requests])

  const hot = useMemo(() => new Set(pulses.map((p) => p.to)), [pulses])

  return (
    <div className="relative w-full overflow-x-auto">
      <svg viewBox={`0 0 ${W} ${H}`} className="min-w-[860px]" role="img" aria-label="Live state machine with request counts per state">
        <defs>
          <radialGradient id="pf-particle">
            <stop offset="0" stopColor="#ffffff" />
            <stop offset="0.35" stopColor="#22d3ee" />
            <stop offset="1" stopColor="#6366f1" stopOpacity="0" />
          </radialGradient>
          <linearGradient id="pf-main" x1="0" x2="1">
            <stop offset="0" stopColor="#6366f1" />
            <stop offset="1" stopColor="#22d3ee" />
          </linearGradient>
          <filter id="pf-glow" x="-50%" y="-50%" width="200%" height="200%">
            <feGaussianBlur stdDeviation="6" result="b" />
            <feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge>
          </filter>
        </defs>

        {EDGES.map(([a, b]) => {
          const main = NODES[a].y === MAIN_Y && NODES[b].y === MAIN_Y && NODES[b].x > NODES[a].x
          return (
            <g key={`${a}-${b}`}>
              <path d={pathFor(a, b)} fill="none" stroke={main ? 'url(#pf-main)' : 'var(--line-strong)'} strokeOpacity={main ? 0.35 : 0.9} strokeWidth={main ? 3 : 1.5} />
              <path d={pathFor(a, b)} fill="none" stroke={main ? '#818cf8' : 'var(--subtle)'} strokeOpacity={0.55} strokeWidth="1.2" className="flow-edge" />
            </g>
          )
        })}

        {!reduce && pulses.map((p) => {
          const d = pathFor(p.from, p.to)
          if (!d) return null
          return (
            <g key={p.key}>
              <circle r="9" fill="url(#pf-particle)" opacity="0.9">
                <animateMotion dur="1.3s" fill="freeze" path={d} calcMode="spline" keyTimes="0;1" keySplines="0.4 0 0.2 1" />
              </circle>
              <circle r="2.8" fill="#fff">
                <animateMotion dur="1.3s" fill="freeze" path={d} calcMode="spline" keyTimes="0;1" keySplines="0.4 0 0.2 1" />
              </circle>
            </g>
          )
        })}

        {(Object.keys(NODES) as State[]).map((s) => {
          const n = NODES[s]
          const c = counts[s] ?? 0
          const tone = TONE[STATE_TONE[s]]
          const active = c > 0
          return (
            <g key={s} transform={`translate(${n.x},${n.y})`} className="cursor-pointer" onClick={() => navigate(`/requests?state=${s}`)}
              role="link" aria-label={`${t(`enum.${s}`)}: ${c}`} tabIndex={0}
              onKeyDown={(e) => { if (e.key === 'Enter') navigate(`/requests?state=${s}`) }}>
              {active && <circle r="27" fill={tone.hex} opacity="0.14" filter="url(#pf-glow)" />}
              <AnimatePresence>
                {hot.has(s) && !reduce && (
                  <motion.circle key="ring" r="24" fill="none" stroke={tone.hex} strokeWidth="2"
                    initial={{ scale: 0.8, opacity: 0.9 }} animate={{ scale: 1.7, opacity: 0 }} exit={{ opacity: 0 }} transition={{ duration: 1.1, ease: 'easeOut' }} />
                )}
              </AnimatePresence>
              <circle r="23" fill="var(--elevated)" stroke={tone.hex} strokeWidth={active ? 2.4 : 1.4} strokeOpacity={active ? 1 : 0.5} />
              <motion.text key={c} textAnchor="middle" dy="0.36em" className="tabular" fontSize="15" fontWeight="700" fill={active ? 'var(--fg)' : 'var(--subtle)'}
                initial={{ scale: 1.35, opacity: 0.4 }} animate={{ scale: 1, opacity: 1 }} transition={{ type: 'spring', stiffness: 400, damping: 18 }}>
                {c}
              </motion.text>
              <text y={n.y === MAIN_Y ? 42 : n.y < MAIN_Y ? -32 : 42} textAnchor="middle" fontSize="11" fontWeight="500" fill="var(--muted)">{t(`enum.${s}`)}</text>
            </g>
          )
        })}
      </svg>
    </div>
  )
}
