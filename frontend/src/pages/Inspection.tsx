import { useState, useEffect, useMemo } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { Play, RotateCcw, XCircle, CheckCircle, Loader2 } from 'lucide-react'
import { api, type Inspection, type AlignmentPreview } from '../services/api'
import { Panel, Button, StatusBadge, LoadingSpinner } from '../components/ui'
import LiveCameraFeed from '../components/LiveCameraFeed'
import clsx from 'clsx'

function buildRotatedOverlay(
  preview: AlignmentPreview | null,
  rois: any[],
  lastInspection: Inspection | null,
) {
  if (!preview || preview.rois.length === 0) return null

  const boardOutline = preview.board_corners.length >= 4 ? (
    <polygon
      points={preview.board_corners.map((p) => `${p.x},${p.y}`).join(' ')}
      fill="none"
      stroke="#FFD700"
      strokeWidth={2}
      strokeDasharray="8 4"
    />
  ) : null

  const roiShapes = preview.rois.map((roi) => {
    const base = rois.find((r: any) => r.id === roi.id)
    const inspResult = lastInspection?.region_results?.find((r) => r.roi_name === roi.name)
    const stroke = inspResult?.result === 'OK' ? '#35C76F'
      : inspResult?.result === 'NOK' ? '#EF4444'
      : (roi.color || base?.color || '#2F8FFF')
    const pts = roi.corners.map((p) => `${p.x},${p.y}`).join(' ')
    const label = roi.corners[0]
    return (
      <g key={roi.id}>
        <polygon points={pts} fill={`${stroke}33`} stroke={stroke} strokeWidth={3} />
        {label && (
          <text
            x={label.x + 4}
            y={label.y + 16}
            fill={stroke}
            fontSize={14}
            fontWeight="bold"
            stroke="#000"
            strokeWidth={0.5}
          >
            {roi.name}
          </text>
        )}
      </g>
    )
  })

  return (
    <>
      {boardOutline}
      {roiShapes}
    </>
  )
}

export default function InspectionPage() {
  const [serialNumber, setSerialNumber] = useState('')
  const [selectedRecipeId, setSelectedRecipeId] = useState<number | null>(null)
  const [lastInspection, setLastInspection] = useState<Inspection | null>(null)
  const [cameraConnected, setCameraConnected] = useState(false)
  const [alignmentPreview, setAlignmentPreview] = useState<AlignmentPreview | null>(null)
  const [threshold, setThreshold] = useState(60)
  const queryClient = useQueryClient()

  const { data: recipes, isLoading } = useQuery({ queryKey: ['recipes'], queryFn: api.getRecipes })

  const publishedRecipes = recipes?.filter(
    (r: any) => r.current_version?.status === 'published' && r.current_version?.rois?.length > 0
  ) || []

  useEffect(() => {
    if (publishedRecipes.length === 0) return
    if (selectedRecipeId && publishedRecipes.some((r: any) => r.id === selectedRecipeId)) return
    const active = publishedRecipes.find((r: any) => r.is_active)
    setSelectedRecipeId(active?.id ?? publishedRecipes[0].id)
  }, [publishedRecipes, selectedRecipeId])

  const selectedRecipe = publishedRecipes.find((r: any) => r.id === selectedRecipeId)
  const rois = selectedRecipe?.current_version?.rois || []

  useEffect(() => {
    if (!cameraConnected || !selectedRecipeId) {
      setAlignmentPreview(null)
      return
    }
    let cancelled = false
    let timer: number | null = null
    let inFlight = false

    const poll = async () => {
      if (cancelled || inFlight) return
      inFlight = true
      try {
        const data = await api.getAlignmentPreview(selectedRecipeId)
        if (!cancelled) setAlignmentPreview(data)
      } catch {
        if (!cancelled) setAlignmentPreview(null)
      } finally {
        inFlight = false
        if (!cancelled) timer = window.setTimeout(poll, 1500)
      }
    }

    timer = window.setTimeout(poll, 800)
    return () => {
      cancelled = true
      if (timer) clearTimeout(timer)
    }
  }, [cameraConnected, selectedRecipeId])

  const overlayViewBox = useMemo(() => {
    if (alignmentPreview?.capture_width && alignmentPreview?.capture_height) {
      return { width: alignmentPreview.capture_width, height: alignmentPreview.capture_height }
    }
    const [w, h] = (selectedRecipe?.current_version?.expected_resolution || '800x600').split('x').map(Number)
    return { width: w, height: h }
  }, [alignmentPreview, selectedRecipe])

  const roiOverlay = useMemo(
    () => buildRotatedOverlay(alignmentPreview, rois, lastInspection),
    [alignmentPreview, rois, lastInspection],
  )

  const triggerMutation = useMutation({
    mutationFn: () => api.triggerInspection(serialNumber || undefined, selectedRecipeId ?? undefined, {
      presenceThreshold: threshold / 100,
    }),
    onSuccess: (data) => {
      setLastInspection(data)
      queryClient.invalidateQueries({ queryKey: ['dashboard'] })
      queryClient.invalidateQueries({ queryKey: ['inspections'] })
    },
  })

  const resultColor = (result: string) => {
    if (result === 'OK') return 'border-pcb-green bg-pcb-green/10'
    if (result === 'NOK') return 'border-pcb-red bg-pcb-red/10'
    return 'border-pcb-yellow bg-pcb-yellow/10'
  }

  const presenceLabel = (result: string) => {
    if (result === 'OK') return 'Presente'
    if (result === 'NOK') return 'Ausente'
    return result
  }

  if (isLoading) return <LoadingSpinner />

  return (
    <div className="p-6 h-full flex flex-col">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold">Inspeção — Presença / Ausência</h1>
          <p className="text-pcb-text-secondary text-sm">
            {selectedRecipe ? (
              <>
                Receita: <strong>{selectedRecipe.name}</strong> | {rois.length} ROIs |{' '}
                {cameraConnected ? (
                  <span className="text-pcb-green">Câmera conectada</span>
                ) : (
                  <span className="text-pcb-yellow">Câmera desconectada</span>
                )}
                {cameraConnected && alignmentPreview && (
                  <>
                    {' | '}
                    {alignmentPreview.aligned ? (
                      <span className="text-pcb-green">
                        Placa detectada · rotação {alignmentPreview.rotation_deg}°
                      </span>
                    ) : (
                      <span className="text-pcb-yellow">Localizando placa...</span>
                    )}
                  </>
                )}
              </>
            ) : (
              'Nenhuma receita publicada disponível'
            )}
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 flex-1">
        <div className="lg:col-span-2">
          <Panel className="h-full">
            {selectedRecipe ? (
              <>
                <LiveCameraFeed
                  autoConnect
                  onConnected={setCameraConnected}
                  overlayViewBox={overlayViewBox}
                  overlay={roiOverlay}
                />
                <p className="text-xs text-pcb-text-secondary mt-2">
                  A placa é detectada automaticamente — ROIs acompanham posição e rotação.
                  Marque pontos de referência no cadastro para melhor precisão.
                </p>
              </>
            ) : (
              <div className="aspect-video bg-pcb-bg rounded-lg border border-pcb-border flex items-center justify-center">
                <div className="text-center text-pcb-text-secondary p-8">
                  <p>Nenhuma receita publicada</p>
                  <p className="text-sm mt-2">Cadastre e publique uma placa em <strong>Receitas</strong></p>
                </div>
              </div>
            )}
          </Panel>
        </div>

        <div className="space-y-4">
          <Panel title="Controles">
            <div className="space-y-3">
              <div>
                <label className="text-xs text-pcb-text-secondary">Receita</label>
                <select
                  value={selectedRecipeId ?? ''}
                  onChange={(e) => {
                    setSelectedRecipeId(Number(e.target.value))
                    setLastInspection(null)
                  }}
                  className="w-full mt-1 bg-pcb-bg border border-pcb-border rounded-lg px-3 py-2 text-sm"
                  disabled={publishedRecipes.length === 0}
                >
                  {publishedRecipes.length === 0 && (
                    <option value="">Nenhuma receita publicada</option>
                  )}
                  {publishedRecipes.map((r: any) => (
                    <option key={r.id} value={r.id}>
                      {r.name} {r.is_active ? '(ativa)' : ''} — {r.current_version?.rois?.length || 0} ROIs
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="text-xs text-pcb-text-secondary">Número de Série</label>
                <input
                  value={serialNumber}
                  onChange={(e) => setSerialNumber(e.target.value)}
                  placeholder="Opcional"
                  className="w-full mt-1 bg-pcb-bg border border-pcb-border rounded-lg px-3 py-2 text-sm focus:outline-none focus:border-pcb-blue"
                />
              </div>

              <div>
                <label className="text-xs text-pcb-text-secondary">
                  Sensibilidade presença: <strong>{threshold}%</strong>
                </label>
                <input
                  type="range"
                  min={30}
                  max={95}
                  value={threshold}
                  onChange={(e) => setThreshold(Number(e.target.value))}
                  className="w-full mt-1 accent-pcb-green"
                />
                <p className="text-[10px] text-pcb-text-secondary mt-0.5">
                  Verifica se o componente está presente ou ausente na ROI
                </p>
              </div>

              <Button
                variant="success"
                size="lg"
                className="w-full"
                icon={triggerMutation.isPending ? <Loader2 className="w-5 h-5 animate-spin" /> : <Play className="w-5 h-5" />}
                disabled={triggerMutation.isPending || !selectedRecipe || !cameraConnected}
                onClick={() => triggerMutation.mutate()}
              >
                {triggerMutation.isPending ? 'Inspecionando...' : 'Iniciar Inspeção'}
              </Button>

              {!cameraConnected && selectedRecipe && (
                <p className="text-xs text-pcb-yellow">Conecte a câmera USB antes de inspecionar</p>
              )}

              <Button
                variant="secondary"
                size="sm"
                className="w-full"
                icon={<RotateCcw className="w-4 h-4" />}
                disabled={triggerMutation.isPending || !selectedRecipe || !cameraConnected}
                onClick={() => {
                  setLastInspection(null)
                  triggerMutation.mutate()
                }}
              >
                Repetir Inspeção
              </Button>

              {triggerMutation.isError && (
                <div className="text-pcb-red text-sm bg-pcb-red/10 px-3 py-2 rounded-lg">
                  {(triggerMutation.error as Error).message}
                </div>
              )}
            </div>
          </Panel>

          {lastInspection && (
            <Panel title="Resultado">
              <div className={clsx('rounded-lg border-2 p-4 text-center mb-4', resultColor(lastInspection.overall_result))}>
                <div className="flex items-center justify-center gap-2">
                  {lastInspection.overall_result === 'OK'
                    ? <CheckCircle className="w-8 h-8 text-pcb-green" />
                    : <XCircle className="w-8 h-8 text-pcb-red" />}
                  <span className="text-3xl font-bold">{lastInspection.overall_result}</span>
                </div>
                <p className="text-sm text-pcb-text-secondary mt-2">
                  {lastInspection.total_time_ms ? `${Math.round(lastInspection.total_time_ms)}ms total` : ''}
                  {' | '}{lastInspection.recipe_name || selectedRecipe?.name}
                </p>
              </div>

              <div className="space-y-2 max-h-[300px] overflow-y-auto">
                {lastInspection.region_results.map((rr) => (
                  <div key={rr.id} className="border border-pcb-border rounded-lg p-3">
                    <div className="flex items-center justify-between mb-1">
                      <span className="text-sm font-medium">{rr.roi_name}</span>
                      <StatusBadge status={presenceLabel(rr.result)} />
                    </div>
                    {rr.tool_results.filter((tr) => tr.tool_type === 'presence').map((tr) => (
                      <div key={tr.id} className="flex items-center justify-between text-xs text-pcb-text-secondary py-0.5">
                        <span>{tr.tool_name}</span>
                        <span className={tr.result === 'OK' ? 'text-pcb-green' : tr.result === 'NOK' ? 'text-pcb-red' : ''}>
                          {presenceLabel(tr.result)}
                          {tr.confidence != null ? ` (${(tr.confidence * 100).toFixed(0)}%)` : ''}
                        </span>
                      </div>
                    ))}
                  </div>
                ))}
              </div>
            </Panel>
          )}
        </div>
      </div>
    </div>
  )
}
