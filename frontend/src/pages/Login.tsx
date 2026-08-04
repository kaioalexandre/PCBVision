import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { CircuitBoard } from 'lucide-react'
import { useAppStore } from '../stores/appStore'
import { Button } from '../components/ui'

export default function LoginPage() {
  const [email, setEmail] = useState('admin@pcbvision.com')
  const [password, setPassword] = useState('admin123')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const login = useAppStore((s) => s.login)
  const navigate = useNavigate()

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      await login(email, password)
      navigate('/')
    } catch (err: any) {
      setError(err.message || 'Falha no login')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-pcb-bg">
      <div className="w-full max-w-md">
        <div className="text-center mb-8">
          <CircuitBoard className="w-16 h-16 text-pcb-green mx-auto mb-4" />
          <h1 className="text-3xl font-bold text-pcb-text">PCBVision</h1>
          <p className="text-pcb-text-secondary mt-2">Sistema de Inspeção Visual de PCB</p>
        </div>

        <form onSubmit={handleSubmit} className="bg-pcb-panel border border-pcb-border rounded-xl p-6 space-y-4">
          {error && (
            <div className="bg-pcb-red/10 border border-pcb-red/30 text-pcb-red text-sm px-3 py-2 rounded-lg">
              {error}
            </div>
          )}

          <div>
            <label className="block text-sm text-pcb-text-secondary mb-1">E-mail</label>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full bg-pcb-bg border border-pcb-border rounded-lg px-3 py-2 text-pcb-text focus:outline-none focus:border-pcb-blue"
            />
          </div>

          <div>
            <label className="block text-sm text-pcb-text-secondary mb-1">Senha</label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full bg-pcb-bg border border-pcb-border rounded-lg px-3 py-2 text-pcb-text focus:outline-none focus:border-pcb-blue"
            />
          </div>

          <Button variant="success" size="lg" className="w-full" disabled={loading}>
            {loading ? 'Entrando...' : 'Entrar'}
          </Button>

          <p className="text-xs text-pcb-text-secondary text-center space-y-1">
            <span className="block">Admin: admin@pcbvision.com / admin123</span>
            <span className="block">Operador: operador@pcbvision.com / operador123</span>
          </p>
        </form>
      </div>
    </div>
  )
}
