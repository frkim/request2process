import { useEffect, useRef, useState, useSyncExternalStore, type RefObject } from 'react'
import { useUi } from '../store/ui'

/** Current timestamp refreshed every `intervalMs`. */
export function useNow(intervalMs = 1000): number {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    const id = window.setInterval(() => setNow(Date.now()), intervalMs)
    return () => window.clearInterval(id)
  }, [intervalMs])
  return now
}

export function useMediaQuery(query: string): boolean {
  return useSyncExternalStore(
    (cb) => {
      const mq = window.matchMedia(query)
      mq.addEventListener('change', cb)
      return () => mq.removeEventListener('change', cb)
    },
    () => window.matchMedia(query).matches,
    () => false,
  )
}

export function useResolvedTheme(): 'light' | 'dark' {
  const theme = useUi((s) => s.theme)
  const prefersDark = useMediaQuery('(prefers-color-scheme: dark)')
  if (theme === 'system') return prefersDark ? 'dark' : 'light'
  return theme
}

/** True when motion should be reduced (OS preference or the user setting). */
export function useReducedMotion(): boolean {
  const setting = useUi((s) => s.reduceMotion)
  const os = useMediaQuery('(prefers-reduced-motion: reduce)')
  return setting || os
}

/** Applies theme, density, language and motion preferences on <html>. */
export function useDocumentPreferences(): void {
  const resolved = useResolvedTheme()
  const density = useUi((s) => s.density)
  const lang = useUi((s) => s.lang)
  const reduce = useReducedMotion()
  useEffect(() => {
    const el = document.documentElement
    el.classList.toggle('dark', resolved === 'dark')
    el.style.colorScheme = resolved
  }, [resolved])
  useEffect(() => {
    document.documentElement.dataset.density = density
  }, [density])
  useEffect(() => {
    document.documentElement.lang = lang
  }, [lang])
  useEffect(() => {
    document.documentElement.classList.toggle('reduce-motion', reduce)
  }, [reduce])
}

const trapStack: symbol[] = []

const FOCUSABLE = 'a[href], button:not([disabled]), textarea:not([disabled]), input:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])'

/** Traps focus inside `ref` while active, closes on Escape and restores focus on exit. */
export function useFocusTrap(ref: RefObject<HTMLElement | null>, active: boolean, onClose: () => void): void {
  const closeRef = useRef(onClose)
  useEffect(() => {
    closeRef.current = onClose
  }, [onClose])
  useEffect(() => {
    if (!active) return
    const previous = document.activeElement as HTMLElement | null
    const node = ref.current
    const me = Symbol('trap')
    trapStack.push(me)
    const focusFirst = window.setTimeout(() => {
      const target = node?.querySelector<HTMLElement>('[data-autofocus]') ?? node?.querySelector<HTMLElement>(FOCUSABLE)
      target?.focus()
    }, 30)
    const onKey = (e: KeyboardEvent) => {
      if (trapStack[trapStack.length - 1] !== me) return
      if (e.key === 'Escape') {
        e.stopPropagation()
        closeRef.current()
        return
      }
      if (e.key !== 'Tab' || !node) return
      const items = Array.from(node.querySelectorAll<HTMLElement>(FOCUSABLE)).filter((el) => el.offsetParent !== null)
      if (items.length === 0) return
      const first = items[0]
      const last = items[items.length - 1]
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault()
        last.focus()
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault()
        first.focus()
      }
    }
    document.addEventListener('keydown', onKey, true)
    return () => {
      window.clearTimeout(focusFirst)
      document.removeEventListener('keydown', onKey, true)
      const i = trapStack.indexOf(me)
      if (i >= 0) trapStack.splice(i, 1)
      previous?.focus?.()
    }
  }, [active, ref])
}

/** Closes a popover when clicking outside of `ref`. */
export function useClickOutside(ref: RefObject<HTMLElement | null>, active: boolean, onOutside: () => void): void {
  const cb = useRef(onOutside)
  useEffect(() => {
    cb.current = onOutside
  }, [onOutside])
  useEffect(() => {
    if (!active) return
    const handler = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) cb.current()
    }
    const key = (e: KeyboardEvent) => {
      if (e.key === 'Escape') cb.current()
    }
    document.addEventListener('mousedown', handler)
    document.addEventListener('keydown', key)
    return () => {
      document.removeEventListener('mousedown', handler)
      document.removeEventListener('keydown', key)
    }
  }, [active, ref])
}
