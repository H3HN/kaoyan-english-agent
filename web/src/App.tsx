import { Navigate, Route, Routes } from 'react-router-dom'
import { ErrorBoundary } from './components/ErrorBoundary'
import { Layout } from './components/Layout'
import { ToastProvider } from './components/Toast'
import { AppStoreProvider } from './store/AppStore'
import { AuthProvider, useAuth } from './lib/auth'
import AdminLayout from './admin/AdminLayout'
import AdminKnowledgePage from './admin/KnowledgePage'
import MonitorPage from './admin/MonitorPage'
import WorkbenchPage from './admin/WorkbenchPage'
import AgentTaskPage from './pages/AgentTaskPage'
import ChatPage from './pages/ChatPage'
import DashboardPage from './pages/DashboardPage'
import KnowledgePage from './pages/KnowledgePage'
import LibraryPage from './pages/LibraryPage'
import LoginPage from './pages/LoginPage'
import OptionsPage from './pages/OptionsPage'
import PlanPage from './pages/PlanPage'
import ReportPage from './pages/ReportPage'
import SentencePage from './pages/SentencePage'
import WordbookPage from './pages/WordbookPage'

function RequireAuth({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth()
  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 text-sm text-slate-500">
        正在验证登录…
      </div>
    )
  }
  if (!user) return <LoginPage />
  return <>{children}</>
}

function StudentShell() {
  return (
    <Layout>
      <Routes>
        <Route path="/" element={<DashboardPage />} />
        <Route path="/sentence" element={<SentencePage />} />
        <Route path="/options" element={<OptionsPage />} />
        <Route path="/library" element={<LibraryPage />} />
        <Route path="/agent" element={<AgentTaskPage />} />
        <Route path="/chat" element={<ChatPage />} />
        <Route path="/plan" element={<PlanPage />} />
        <Route path="/wordbook" element={<WordbookPage />} />
        <Route path="/report" element={<ReportPage />} />
        <Route path="/knowledge" element={<KnowledgePage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Layout>
  )
}

export default function App() {
  return (
    <AuthProvider>
      <ToastProvider>
        <Routes>
          <Route
            path="/admin"
            element={
              <ErrorBoundary title="管理台加载遇到问题">
                <AdminLayout />
              </ErrorBoundary>
            }
          >
            <Route index element={<Navigate to="workbench" replace />} />
            <Route path="workbench" element={<WorkbenchPage />} />
            <Route
              path="knowledge"
              element={<AdminKnowledgePage />}
            />
            <Route
              path="monitor"
              element={<MonitorPage />}
            />
            <Route path="*" element={<Navigate to="workbench" replace />} />
          </Route>
          <Route
            path="/*"
            element={
              <ErrorBoundary title="页面加载遇到问题">
                <RequireAuth>
                  <AppStoreProvider>
                    <StudentShell />
                  </AppStoreProvider>
                </RequireAuth>
              </ErrorBoundary>
            }
          />
        </Routes>
      </ToastProvider>
    </AuthProvider>
  )
}