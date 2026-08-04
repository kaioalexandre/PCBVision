import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import {
  LayoutDashboard, Scan, FileEdit, Cpu, Radio, Camera, Settings, LogOut, CircuitBoard, PlusCircle,
} from 'lucide-react'
import clsx from 'clsx'
import { useAppStore } from '../stores/appStore'
import { usePermissions } from '../hooks/usePermissions'

const baseNavItems = [
  { to: '/', icon: LayoutDashboard, label: 'Dashboard' },
  { to: '/inspection', icon: Scan, label: 'Inspeção' },
  { to: '/recipes', icon: FileEdit, label: 'Receitas' },
  { to: '/modbus', icon: Radio, label: 'Modbus' },
  { to: '/cameras', icon: Camera, label: 'Câmeras' },
  { to: '/ai-models', icon: Cpu, label: 'Modelos IA' },
  { to: '/settings', icon: Settings, label: 'Configurações' },
]

const adminNavItems = [
  { to: '/recipes/new', icon: PlusCircle, label: 'Cadastrar Placa' },
]

export default function Layout() {
  const { user, logout } = useAppStore()
  const { isAdmin } = usePermissions()
  const navigate = useNavigate()

  const navItems = isAdmin
    ? [baseNavItems[0], baseNavItems[1], adminNavItems[0], ...baseNavItems.slice(2)]
    : baseNavItems

  const handleLogout = () => {
    logout()
    navigate('/login')
  }

  const roleLabel = user?.role_name === 'administrator' ? 'Administrador' : 'Operador'

  return (
    <div className="flex h-screen overflow-hidden">
      <aside className="w-56 bg-pcb-sidebar border-r border-pcb-border flex flex-col shrink-0">
        <div className="p-4 border-b border-pcb-border">
          <div className="flex items-center gap-2">
            <CircuitBoard className="w-7 h-7 text-pcb-green" />
            <div>
              <h1 className="text-lg font-bold text-pcb-text">PCBVision</h1>
              <p className="text-[10px] text-pcb-text-secondary">Inspeção Visual v0.1</p>
            </div>
          </div>
        </div>

        <nav className="flex-1 p-2 space-y-0.5">
          {navItems.map(({ to, icon: Icon, label }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              className={({ isActive }) =>
                clsx(
                  'flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors',
                  isActive
                    ? 'bg-pcb-green/15 text-pcb-green'
                    : 'text-pcb-text-secondary hover:bg-pcb-panel hover:text-pcb-text'
                )
              }
            >
              <Icon className="w-4 h-4" />
              {label}
            </NavLink>
          ))}
        </nav>

        <div className="p-3 border-t border-pcb-border">
          <div className="flex items-center justify-between">
            <div className="text-xs">
              <p className="text-pcb-text font-medium">{user?.full_name || 'Usuário'}</p>
              <p className={clsx(
                'font-medium',
                isAdmin ? 'text-pcb-blue' : 'text-pcb-text-secondary'
              )}>
                {roleLabel}
              </p>
            </div>
            <button onClick={handleLogout} className="p-1.5 rounded hover:bg-pcb-panel text-pcb-text-secondary hover:text-pcb-red">
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </div>
      </aside>

      <main className="flex-1 overflow-auto bg-pcb-bg">
        <Outlet />
      </main>
    </div>
  )
}
