import { useEffect, useRef, useState, type ReactNode } from 'react'
import { Camera } from 'lucide-react'
import { Button } from './ui'
import { api } from '../services/api'
import { preferredCameraIndex } from '../utils/camera'

type Props = {
  autoConnect?: boolean
  showControls?: boolean
  overlay?: ReactNode
  overlayViewBox?: { width: number; height: number }
  onConnected?: (connected: boolean) => void
  onResolution?: (width: number, height: number) => void
}

const FALLBACK_INDICES = [1, 0, 2, 3]
const PREVIEW_INTERVAL_MS = 250
const MAX_PREVIEW_ERRORS = 8

async function connectWithFallback(preferred: number): Promise<{ connected: boolean; index: number; width?: number; height?: number }> {
  const order = [preferred, ...FALLBACK_INDICES.filter((i) => i !== preferred)]
  for (const index of order) {
    const res = await api.switchCamera('usb', index)
    if (res.connected) {
      return { connected: true, index, width: res.width, height: res.height }
    }
  }
  return { connected: false, index: preferred }
}

export default function LiveCameraFeed({
  autoConnect = false,
  showControls = true,
  overlay,
  overlayViewBox,
  onConnected,
  onResolution,
}: Props) {
  const [previewUrl, setPreviewUrl] = useState<string | null>(null)
  const [devices, setDevices] = useState<{ index: number; width: number; height: number }[]>([])
  const [deviceIndex, setDeviceIndex] = useState(1)
  const [connected, setConnected] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const previewActiveRef = useRef(false)
  const previewErrorsRef = useRef(0)
  const autoConnectAttempted = useRef(false)

  const stopPreview = () => {
    previewActiveRef.current = false
    api.stopLiveView().catch(() => {})
  }

  const refreshDevices = (force = false) => {
    api.listCameras(force).then((r) => {
      setDevices(r.devices)
      if (!connected) {
        const preferred = preferredCameraIndex(r.devices)
        setDeviceIndex(preferred)
      }
    }).catch(() => {})
  }

  const startPreviewLoop = () => {
    if (previewActiveRef.current) return
    previewActiveRef.current = true
    previewErrorsRef.current = 0

    const tick = async () => {
      if (!previewActiveRef.current) return
      try {
        const blob = await api.getPreview()
        previewErrorsRef.current = 0
        setPreviewUrl((prev) => {
          if (prev) URL.revokeObjectURL(prev)
          return URL.createObjectURL(blob)
        })
      } catch {
        previewErrorsRef.current += 1
        if (previewErrorsRef.current >= MAX_PREVIEW_ERRORS) {
          previewActiveRef.current = false
          setConnected(false)
          onConnected?.(false)
          setError('Perda de sinal da câmera. Clique em Reconectar.')
          return
        }
      }
      if (previewActiveRef.current) {
        window.setTimeout(tick, PREVIEW_INTERVAL_MS)
      }
    }

    window.setTimeout(tick, PREVIEW_INTERVAL_MS)
  }

  const connectUsb = async (index = deviceIndex) => {
    stopPreview()
    setLoading(true)
    setError(null)
    try {
      const { connected: ok, index: usedIndex, width, height } = await connectWithFallback(index)
      setDeviceIndex(usedIndex)
      setConnected(ok)
      onConnected?.(ok)
      if (!ok) {
        setError('Não foi possível abrir a câmera. Tente outro índice.')
        return
      }
      if (width && height) {
        onResolution?.(width, height)
        setDevices([{ index: usedIndex, width, height }])
      }
      await api.startLiveView()
      startPreviewLoop()
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : 'Erro ao conectar'
      setError(msg.includes('fetch') || msg.includes('Failed')
        ? 'Backend no Docker não acessa câmera USB. Rode o backend localmente.'
        : msg)
      onConnected?.(false)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (autoConnect && !autoConnectAttempted.current) {
      autoConnectAttempted.current = true
      connectUsb(1)
    } else if (!autoConnect) {
      refreshDevices()
    }
    return () => stopPreview()
  }, [])

  const viewBox = overlayViewBox || { width: 640, height: 480 }

  return (
    <div className="space-y-3">
      {showControls && (
        <div className="flex flex-wrap gap-2 items-center">
          <select
            value={deviceIndex}
            onChange={(e) => setDeviceIndex(Number(e.target.value))}
            className="bg-pcb-bg border border-pcb-border rounded-lg px-3 py-2 text-sm"
          >
            {devices.length === 0 && <option value={1}>Câmera 1</option>}
            {devices.map((d) => (
              <option key={d.index} value={d.index}>
                Câmera {d.index} ({d.width}x{d.height})
              </option>
            ))}
          </select>
          <Button variant="primary" size="sm" icon={<Camera className="w-4 h-4" />}
            onClick={() => connectUsb()} disabled={loading}>
            {connected ? 'Reconectar' : 'Conectar USB'}
          </Button>
          <Button variant="secondary" size="sm" onClick={() => refreshDevices(true)} disabled={loading}>
            Atualizar
          </Button>
          {connected && <span className="text-pcb-green text-sm">● Live</span>}
        </div>
      )}

      {error && (
        <div className="bg-pcb-red/10 border border-pcb-red/30 text-pcb-red text-sm px-3 py-2 rounded-lg">
          {error}
        </div>
      )}

      <div className="relative aspect-video bg-black rounded-lg border border-pcb-border flex items-center justify-center overflow-hidden">
        {previewUrl ? (
          <>
            <img src={previewUrl} alt="Live" className="w-full h-full object-contain" />
            {overlay && (
              <svg
                className="absolute inset-0 w-full h-full pointer-events-none"
                viewBox={`0 0 ${viewBox.width} ${viewBox.height}`}
                preserveAspectRatio="xMidYMid meet"
              >
                {overlay}
              </svg>
            )}
          </>
        ) : (
          <div className="text-center text-pcb-text-secondary p-6">
            <Camera className="w-10 h-10 mx-auto mb-2 opacity-50" />
            <p className="text-sm">
              {loading ? 'Conectando câmera...' : 'Conecte a câmera USB para ver o live'}
            </p>
          </div>
        )}
      </div>
    </div>
  )
}

export function useCameraCapture() {
  const [loading, setLoading] = useState(false)

  const capture = async () => {
    setLoading(true)
    try {
      return await api.captureFrame()
    } finally {
      setLoading(false)
    }
  }

  return { capture, loading }
}
