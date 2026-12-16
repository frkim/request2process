import { useRef, type ReactNode } from 'react'
import { createPortal } from 'react-dom'
import { AnimatePresence, motion } from 'motion/react'
import { X } from 'lucide-react'
import { useFocusTrap } from '../utils/hooks'
import { cx } from '../utils/format'
import { IconButton } from './ui'

export function Dialog({ open, onClose, title, description, children, footer, size = 'md', icon }: {
  open: boolean; onClose: () => void; title: ReactNode; description?: ReactNode; children?: ReactNode; footer?: ReactNode; size?: 'sm' | 'md' | 'lg'; icon?: ReactNode
}) {
  const ref = useRef<HTMLDivElement>(null)
  useFocusTrap(ref, open, onClose)
  return createPortal(
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-[70] grid place-items-center p-4">
          <motion.div
            className="absolute inset-0 bg-slate-950/40 backdrop-blur-sm"
            initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
            onClick={onClose}
          />
          <motion.div
            ref={ref}
            role="dialog"
            aria-modal="true"
            aria-label={typeof title === 'string' ? title : undefined}
            className={cx('panel-solid relative w-full overflow-hidden', size === 'sm' ? 'max-w-md' : size === 'md' ? 'max-w-xl' : 'max-w-3xl')}
            initial={{ opacity: 0, scale: 0.94, y: 12 }}
            animate={{ opacity: 1, scale: 1, y: 0, transition: { type: 'spring', stiffness: 420, damping: 32 } }}
            exit={{ opacity: 0, scale: 0.96, y: 8, transition: { duration: 0.14 } }}
          >
            <div className="flex items-start gap-3 border-b border-line px-5 py-4">
              {icon && <div className="mt-0.5 grid size-9 shrink-0 place-items-center rounded-xl bg-indigo-500/12 text-accent">{icon}</div>}
              <div className="min-w-0 flex-1">
                <h2 className="text-base font-semibold text-fg">{title}</h2>
                {description && <p className="mt-0.5 text-sm text-muted">{description}</p>}
              </div>
              <IconButton label="Close" onClick={onClose}><X className="size-4" /></IconButton>
            </div>
            {children && <div className="max-h-[65vh] overflow-y-auto px-5 py-4">{children}</div>}
            {footer && <div className="flex justify-end gap-2 border-t border-line bg-surface-2 px-5 py-3">{footer}</div>}
          </motion.div>
        </div>
      )}
    </AnimatePresence>,
    document.body,
  )
}

export function Flyout({ open, onClose, title, children, side = 'left', width = 440, icon }: {
  open: boolean; onClose: () => void; title: ReactNode; children: ReactNode; side?: 'left' | 'right'; width?: number; icon?: ReactNode
}) {
  const ref = useRef<HTMLDivElement>(null)
  useFocusTrap(ref, open, onClose)
  const x = side === 'left' ? '-100%' : '100%'
  return createPortal(
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-[60]">
          <motion.div className="absolute inset-0 bg-slate-950/30 backdrop-blur-md" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onClick={onClose} />
          <motion.aside
            ref={ref}
            role="dialog"
            aria-modal="true"
            aria-label={typeof title === 'string' ? title : 'Panel'}
            className={cx('panel-solid absolute top-0 bottom-0 flex flex-col rounded-none', side === 'left' ? 'left-0 border-r' : 'right-0 border-l')}
            style={{ width: `min(${width}px, 100vw)` }}
            initial={{ x }}
            animate={{ x: 0, transition: { type: 'spring', stiffness: 320, damping: 34 } }}
            exit={{ x, transition: { duration: 0.2, ease: 'easeIn' } }}
          >
            <header className="flex items-center gap-3 border-b border-line px-5 py-4">
              {icon && <div className="grid size-8 place-items-center rounded-lg bg-accent-gradient text-white">{icon}</div>}
              <h2 className="flex-1 text-base font-semibold text-fg">{title}</h2>
              <span className="kbd">Esc</span>
              <IconButton label="Close" onClick={onClose}><X className="size-4" /></IconButton>
            </header>
            <div className="flex-1 overflow-y-auto">{children}</div>
          </motion.aside>
        </div>
      )}
    </AnimatePresence>,
    document.body,
  )
}
