import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import type { Role } from '../api/types'

export type ThemeMode = 'light' | 'dark' | 'system'
export type Lang = 'en' | 'fr'
export type Density = 'compact' | 'comfortable'

interface UiState {
  theme: ThemeMode
  lang: Lang
  reduceMotion: boolean
  density: Density
  user: string
  role: Role
  navCollapsed: boolean
  settingsOpen: boolean
  setTheme: (t: ThemeMode) => void
  cycleTheme: () => void
  setLang: (l: Lang) => void
  setReduceMotion: (v: boolean) => void
  setDensity: (d: Density) => void
  setUser: (u: string) => void
  setRole: (r: Role) => void
  toggleNav: () => void
  setSettingsOpen: (v: boolean) => void
}

const order: ThemeMode[] = ['light', 'dark', 'system']

export const useUi = create<UiState>()(
  persist(
    (set) => ({
      theme: 'system',
      lang: 'en',
      reduceMotion: false,
      density: 'comfortable',
      user: 'supervisor@contoso-demo.example',
      role: 'admin',
      navCollapsed: false,
      settingsOpen: false,
      setTheme: (theme) => set({ theme }),
      cycleTheme: () => set((s) => ({ theme: order[(order.indexOf(s.theme) + 1) % order.length] })),
      setLang: (lang) => set({ lang }),
      setReduceMotion: (reduceMotion) => set({ reduceMotion }),
      setDensity: (density) => set({ density }),
      setUser: (user) => set({ user }),
      setRole: (role) => set({ role }),
      toggleNav: () => set((s) => ({ navCollapsed: !s.navCollapsed })),
      setSettingsOpen: (settingsOpen) => set({ settingsOpen }),
    }),
    {
      name: 'r2p-ui',
      partialize: (s) => ({
        theme: s.theme,
        lang: s.lang,
        reduceMotion: s.reduceMotion,
        density: s.density,
        user: s.user,
        role: s.role,
        navCollapsed: s.navCollapsed,
      }),
    },
  ),
)
