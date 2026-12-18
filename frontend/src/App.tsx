
import { lazy, Suspense } from 'react'
import type { ReactNode } from 'react'

import {
  Navigate,
  Outlet,
  Route,
  Routes,
  useLocation,
} from 'react-router-dom'

import { Toaster } from 'sonner'

import { useAuth } from './features/auth/auth-context-state'
import { WorkspaceProvider } from './features/workspaces/workspace-context'

const LoginPage = lazy(() => import('./features/auth/LoginPage'))
const RegisterPage = lazy(() => import('./features/auth/RegisterPage'))
const AppLayout = lazy(() => import('./app/AppLayout'))
const OverviewPage = lazy(() => import('./pages/OverviewPage'))
const FeaturePlaceholderPage = lazy(
  () => import('./pages/FeaturePlaceholderPage'),
)
const ProjectsPage = lazy(() => import('./pages/ProjectsPage'))
const TasksPage = lazy(() => import('./pages/TasksPage'))
const DocumentsPage = lazy(() => import('./pages/DocumentsPage'))
function LoadingScreen() {
  return (
    <main className="auth-loading">
      <div className="auth-loading-mark">{'\u2726'}</div>
      <p>Preparing your AURA workspace...</p>
    </main>
  )
}

function ProtectedRoute() {
  const { user, isAuthenticated, isLoading } = useAuth()
  const location = useLocation()

  if (isLoading) {
    return <LoadingScreen />
  }

  if (!isAuthenticated || !user) {
    return (
      <Navigate
        to="/login"
        replace
        state={{ from: location.pathname }}
      />
    )
  }

  return (
    <WorkspaceProvider key={user.id}>
      <Outlet />
    </WorkspaceProvider>
  )
}

function PublicOnlyRoute({
  children,
}: {
  children: ReactNode
}) {
  const { isAuthenticated, isLoading } = useAuth()

  if (isLoading) {
    return <LoadingScreen />
  }

  if (isAuthenticated) {
    return <Navigate to="/" replace />
  }

  return children
}

export default function App() {
  return (
    <>
      <Toaster
        position="top-right"
        theme="dark"
        richColors
        closeButton
      />

      <Suspense fallback={<LoadingScreen />}>
        <Routes>
          <Route
            path="/login"
            element={
              <PublicOnlyRoute>
                <LoginPage />
              </PublicOnlyRoute>
            }
          />

          <Route
            path="/register"
            element={
              <PublicOnlyRoute>
                <RegisterPage />
              </PublicOnlyRoute>
            }
          />

          <Route element={<ProtectedRoute />}>
            <Route element={<AppLayout />}>
              <Route index element={<OverviewPage />} />

              <Route
                path="assistant"
                element={
                  <FeaturePlaceholderPage
                    title="AI Assistant"
                    description="Ask questions and discover knowledge across your workspace."
                  />
                }
              />

              <Route
                path="documents"
                element={<DocumentsPage />}
              />

              <Route path="projects" element={<ProjectsPage />} />

              <Route path="tasks" element={<TasksPage />} />

              <Route
                path="settings"
                element={
                  <FeaturePlaceholderPage
                    title="Settings"
                    description="Manage your account and workspace preferences."
                  />
                }
              />

              <Route
                path="*"
                element={<Navigate to="/" replace />}
              />
            </Route>
          </Route>

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Suspense>
    </>
  )
}

