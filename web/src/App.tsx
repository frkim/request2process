import { lazy, Suspense, useEffect } from 'react'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { QueryClientProvider } from '@tanstack/react-query'
import { MotionConfig } from 'motion/react'
import { queryClient } from './api/queryClient'
import { loadSnapshot, startStream } from './api/stream'
import { endpoints } from './api/endpoints'
import { useLive } from './store/live'
import { useDocumentPreferences, useReducedMotion } from './utils/hooks'
import { AppShell } from './components/layout/AppShell'
import { SkeletonRows } from './components/ui'
import Overview from './pages/Overview'

const Requests = lazy(() => import('./pages/Requests'))
const RequestDetailPage = lazy(() => import('./pages/RequestDetail'))
const Approvals = lazy(() => import('./pages/Approvals'))
const Agents = lazy(() => import('./pages/Agents'))
const Systems = lazy(() => import('./pages/Systems'))
const Mailbox = lazy(() => import('./pages/Mailbox'))
const Assistant = lazy(() => import('./pages/Assistant'))
const Audit = lazy(() => import('./pages/Audit'))
const Scenarios = lazy(() => import('./pages/Scenarios'))
const NotFound = lazy(() => import('./pages/NotFound'))

function useLiveBootstrap() {
  useEffect(() => {
    void loadSnapshot()
    const stop = startStream()
    // Keep polling health; when the API is unreachable, retry the snapshot until it comes back.
    const id = window.setInterval(async () => {
      const live = useLive.getState()
      if (!live.apiReachable || !live.snapshotLoaded) {
        await loadSnapshot()
        return
      }
      try {
        live.setHealth(await endpoints.health())
      } catch {
        live.setApiReachable(false)
      }
    }, 5000)
    return () => {
      stop()
      window.clearInterval(id)
    }
  }, [])
}

function Fallback() {
  return <div className="panel p-4"><SkeletonRows rows={8} /></div>
}

export default function App() {
  useDocumentPreferences()
  useLiveBootstrap()
  const reduce = useReducedMotion()
  return (
    <QueryClientProvider client={queryClient}>
      <MotionConfig reducedMotion={reduce ? 'always' : 'user'}>
        <BrowserRouter>
          <Suspense fallback={<Fallback />}>
            <Routes>
              <Route element={<AppShell />}>
                <Route index element={<Overview />} />
                <Route path="requests" element={<Suspense fallback={<Fallback />}><Requests /></Suspense>} />
                <Route path="requests/:id" element={<Suspense fallback={<Fallback />}><RequestDetailPage /></Suspense>} />
                <Route path="approvals" element={<Suspense fallback={<Fallback />}><Approvals /></Suspense>} />
                <Route path="agents" element={<Suspense fallback={<Fallback />}><Agents /></Suspense>} />
                <Route path="systems" element={<Suspense fallback={<Fallback />}><Systems /></Suspense>} />
                <Route path="mailbox" element={<Suspense fallback={<Fallback />}><Mailbox /></Suspense>} />
                <Route path="assistant" element={<Suspense fallback={<Fallback />}><Assistant /></Suspense>} />
                <Route path="audit" element={<Suspense fallback={<Fallback />}><Audit /></Suspense>} />
                <Route path="scenarios" element={<Suspense fallback={<Fallback />}><Scenarios /></Suspense>} />
                <Route path="*" element={<Suspense fallback={<Fallback />}><NotFound /></Suspense>} />
              </Route>
            </Routes>
          </Suspense>
        </BrowserRouter>
      </MotionConfig>
    </QueryClientProvider>
  )
}
