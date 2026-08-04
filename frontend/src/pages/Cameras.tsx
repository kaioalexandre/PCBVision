import { useQuery } from '@tanstack/react-query'
import { api } from '../services/api'
import { Panel, Button, LoadingSpinner } from '../components/ui'
import { Camera, Wifi, WifiOff } from 'lucide-react'
import CameraPreview from '../components/CameraPreview'

export default function CamerasPage() {
  const { data: status, isLoading } = useQuery({
    queryKey: ['camera'],
    queryFn: api.getCameraStatus,
    refetchInterval: 3000,
  })

  if (isLoading) return <LoadingSpinner />

  return (
    <div className="p-6 space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Câmeras</h1>
        <p className="text-pcb-text-secondary text-sm">
          Conecte uma câmera USB externa para captura e inspeção
        </p>
      </div>

      <Panel title="Preview da Câmera USB">
        <CameraPreview />
      </Panel>

      <Panel title="Status">
        <div className="flex items-center gap-4">
          <Camera className="w-8 h-8 text-pcb-cyan" />
          <div>
            <p className="font-medium">Tipo: {status?.type || '—'}</p>
            <div className="flex items-center gap-1 text-sm">
              {status?.connected
                ? <><Wifi className="w-4 h-4 text-pcb-green" /><span className="text-pcb-green">Conectada</span></>
                : <><WifiOff className="w-4 h-4 text-pcb-red" /><span className="text-pcb-red">Desconectada</span></>}
            </div>
            {status?.width > 0 && (
              <p className="text-sm text-pcb-text-secondary">Resolução: {status.width}x{status.height}</p>
            )}
          </div>
        </div>
        <p className="text-xs text-pcb-text-secondary mt-4 border-t border-pcb-border pt-3">
          <strong>Nota:</strong> Câmeras USB precisam do backend rodando localmente (fora do Docker) no Windows.
          Use: <code className="bg-pcb-bg px-1 rounded">py -3.13 -m uvicorn app.main:app --port 8000</code>
        </p>
      </Panel>
    </div>
  )
}
