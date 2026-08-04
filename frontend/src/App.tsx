import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { useEffect } from 'react'
import Layout from './components/Layout'
import LoginPage from './pages/Login'
import DashboardPage from './pages/Dashboard'
import InspectionPage from './pages/Inspection'
import RecipesPage from './pages/Recipes'
import ModbusPage from './pages/Modbus'
import CamerasPage from './pages/Cameras'
import AIModelsPage from './pages/AIModels'
import RecipeWizardPage from './pages/RecipeWizard'
import SettingsPage from './pages/Settings'
import { useAppStore } from './stores/appStore'
import { usePermissions } from './hooks/usePermissions'
import { LoadingSpinner } from './components/ui'

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: 1, staleTime: 3000 } },
})

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const isAuthenticated = useAppStore((s) => s.isAuthenticated)
  if (!isAuthenticated) return <Navigate to="/login" replace />
  return <>{children}</>
}

function AdminRoute({ children }: { children: React.ReactNode }) {
  const isAuthenticated = useAppStore((s) => s.isAuthenticated)
  const user = useAppStore((s) => s.user)
  const { isAdmin } = usePermissions()
  if (!isAuthenticated) return <Navigate to="/login" replace />
  if (!user) return <LoadingSpinner />
  if (!isAdmin) return <Navigate to="/recipes" replace />
  return <>{children}</>
}

function AppRoutes() {
  const loadUser = useAppStore((s) => s.loadUser)

  useEffect(() => {
    loadUser()
  }, [loadUser])

  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/" element={<ProtectedRoute><Layout /></ProtectedRoute>}>
        <Route index element={<DashboardPage />} />
        <Route path="inspection" element={<InspectionPage />} />
        <Route path="recipes" element={<RecipesPage />} />
        <Route path="modbus" element={<ModbusPage />} />
        <Route path="cameras" element={<CamerasPage />} />
        <Route path="ai-models" element={<AIModelsPage />} />
        <Route path="recipes/new" element={<AdminRoute><RecipeWizardPage /></AdminRoute>} />
        <Route path="recipes/:id/edit" element={<AdminRoute><RecipeWizardPage /></AdminRoute>} />
        <Route path="settings" element={<SettingsPage />} />
      </Route>
    </Routes>
  )
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <AppRoutes />
      </BrowserRouter>
    </QueryClientProvider>
  )
}
