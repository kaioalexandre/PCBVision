import { Panel } from '../components/ui'
import { Settings } from 'lucide-react'

export default function SettingsPage() {
  return (
    <div className="p-6 space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Configurações</h1>
        <p className="text-pcb-text-secondary text-sm">Parâmetros gerais do sistema</p>
      </div>

      <Panel title="Sistema">
        <div className="space-y-3 text-sm">
          <div className="flex justify-between py-2 border-b border-pcb-border">
            <span className="text-pcb-text-secondary">Versão</span>
            <span>0.1.0</span>
          </div>
          <div className="flex justify-between py-2 border-b border-pcb-border">
            <span className="text-pcb-text-secondary">Modo</span>
            <span>Demonstração</span>
          </div>
          <div className="flex justify-between py-2 border-b border-pcb-border">
            <span className="text-pcb-text-secondary">Backend API</span>
            <span className="font-mono text-xs">/api/v1</span>
          </div>
          <div className="flex justify-between py-2">
            <span className="text-pcb-text-secondary">Atalho Inspeção</span>
            <span className="font-mono bg-pcb-bg px-2 py-0.5 rounded">F5</span>
          </div>
        </div>
      </Panel>
    </div>
  )
}
