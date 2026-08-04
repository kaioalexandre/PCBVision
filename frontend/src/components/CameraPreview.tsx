import { useEffect, useRef, useState } from 'react'
import { Camera, RefreshCw } from 'lucide-react'
import { Button } from './ui'
import { api } from '../services/api'
import { preferredCameraIndex } from '../utils/camera'

type Props = {
  onCapture?: (blob: Blob, width: number, height: number) => void
}

export default function CameraPreview({ onCapture }: Props) {
  const [previewUrl, setPreviewUrl] = useState<string | null>(null)
  const [devices, setDevices] = useState<{ index: number; width: number; height: number }[]>([])
  const [deviceIndex, setDeviceIndex] = useState(1)
  const [connected, setConnected] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const intervalRef = useRef<number | null>(null)

  const refreshDevices = () => {
    api.listCameras().then((r) => {
      setDevices(r.devices)
      if (r.devices.length > 0) {
        setDeviceIndex(preferredCameraIndex(r.devices))
      } else {
        setError('Nenhuma câmera detectada. Se usa Docker, rode o backend localmente.')
      }
    }).catch(() => setError('Erro ao listar câmeras'))
  }

  useEffect(() => {
    refreshDevices()
    return () => stopPreview()
  }, [])

  const stopPreview = () => {
    if (intervalRef.current) {
      clearInterval(intervalRef.current)
      intervalRef.current = null
    }
    api.stopLiveView().catch(() => {})
  }

  const connectUsb = async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await api.switchCamera('usb', deviceIndex)
      setConnected(res.connected)
      if (!res.connected) {
        setError('Não foi possível abrir a câmera. Tente outro índice (0, 1, 2...).')
        return
      }
      await api.startLiveView()
      intervalRef.current = window.setInterval(async () => {
        try {
          const blob = await api.getPreview()
          setPreviewUrl((prev) => {
            if (prev) URL.revokeObjectURL(prev)
            return URL.createObjectURL(blob)
          })
        } catch { /* ignore */ }
      }, 200)
    } catch (e: any) {
      const msg = e.message || 'Erro ao conectar'
      if (msg.includes('fetch') || msg.includes('Failed')) {
        setError('Backend no Docker não acessa câmera USB. Rode o backend localmente (veja instruções abaixo).')
      } else {
        setError(msg)
      }
    } finally {
      setLoading(false)
    }
  }

  const capture = async () => {
    setLoading(true)
    try {
      const { blob, width, height } = await api.captureFrame()
      setPreviewUrl((prev) => {
        if (prev) URL.revokeObjectURL(prev)
        return URL.createObjectURL(blob)
      })
      onCapture?.(blob, width, height)
    } catch (e: any) {
      alert(e.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-2 items-center">
        <select
          value={deviceIndex}
          onChange={(e) => setDeviceIndex(Number(e.target.value))}
          className="bg-pcb-bg border border-pcb-border rounded-lg px-3 py-2 text-sm"
        >
          {devices.length === 0 && <option value={0}>Câmera 0</option>}
          {devices.map((d) => (
            <option key={d.index} value={d.index}>
              Câmera {d.index} ({d.width}x{d.height})
            </option>
          ))}
        </select>
        <Button variant="primary" size="sm" icon={<Camera className="w-4 h-4" />}
          onClick={connectUsb} disabled={loading}>
          Conectar USB
        </Button>
        <Button variant="success" size="sm" icon={<RefreshCw className="w-4 h-4" />}
          onClick={capture} disabled={loading || !connected}>
          Capturar
        </Button>
        <Button variant="secondary" size="sm" onClick={refreshDevices} disabled={loading}>
          Atualizar lista
        </Button>
        {connected && <span className="text-pcb-green text-sm">● Conectada</span>}
      </div>

      {error && (
        <div className="bg-pcb-red/10 border border-pcb-red/30 text-pcb-red text-sm px-3 py-2 rounded-lg">
          {error}
          <p className="text-xs mt-1 text-pcb-text-secondary">
            Pare o backend Docker e rode: <code className="bg-pcb-bg px-1 rounded">.\scripts\start-backend-usb.ps1</code>
            {' '}— depois acesse via <code className="bg-pcb-bg px-1 rounded">npm run dev</code> na pasta frontend
          </p>
        </div>
      )}

      <div className="aspect-video bg-black rounded-lg border border-pcb-border flex items-center justify-center overflow-hidden">
        {previewUrl ? (
          <img src={previewUrl} alt="Preview" className="max-w-full max-h-full object-contain" />
        ) : (
          <p className="text-pcb-text-secondary text-sm">Conecte a câmera USB para ver o preview</p>
        )}
      </div>
    </div>
  )
}
