import { Panel } from '../components/ui'
import { Cpu, Brain } from 'lucide-react'

export default function AIModelsPage() {
  const demoModels = [
    {
      name: 'Classificador Demo',
      type: 'classification',
      version: '1.0.0',
      classes: ['normal', 'damaged', 'displaced', 'wrong_polarity', 'insufficient_solder'],
      status: 'Ativo (Fictício)',
      device: 'CPU',
    },
  ]

  return (
    <div className="p-6 space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Modelos de IA</h1>
        <p className="text-pcb-text-secondary text-sm">Cadastro e gestão de modelos ONNX</p>
      </div>

      {demoModels.map((model) => (
        <Panel key={model.name} title={model.name}>
          <div className="flex items-start gap-4">
            <Brain className="w-8 h-8 text-pcb-cyan shrink-0" />
            <div className="flex-1 space-y-2 text-sm">
              <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                <div><span className="text-pcb-text-secondary">Tipo</span><p>{model.type}</p></div>
                <div><span className="text-pcb-text-secondary">Versão</span><p>{model.version}</p></div>
                <div><span className="text-pcb-text-secondary">Dispositivo</span><p>{model.device}</p></div>
                <div><span className="text-pcb-text-secondary">Status</span><p className="text-pcb-yellow">{model.status}</p></div>
              </div>
              <div>
                <span className="text-pcb-text-secondary">Classes: </span>
                {model.classes.map((c) => (
                  <span key={c} className="inline-block bg-pcb-bg border border-pcb-border rounded px-2 py-0.5 mr-1 text-xs">{c}</span>
                ))}
              </div>
              <p className="text-xs text-pcb-text-secondary">
                Modelo fictício para demonstração. Pode ser ativado/desativado por ROI na receita demo (U1).
              </p>
            </div>
          </div>
        </Panel>
      ))}
    </div>
  )
}
