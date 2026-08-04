import { useState, useEffect } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ChevronLeft, ChevronRight, Save, CheckCircle } from 'lucide-react'
import { api } from '../services/api'
import { Button, Panel, LoadingSpinner } from '../components/ui'
import CameraPreview from '../components/CameraPreview'
import ROIEditor, { type ROIDraft } from '../components/ROIEditor'
import FiducialEditor, { type FiducialPoint } from '../components/FiducialEditor'
import { usePermissions } from '../hooks/usePermissions'

const STEPS = ['Placa', 'Câmera', 'Pontos Ref.', 'ROIs', 'Publicar']

export default function RecipeWizardPage() {
  const { id } = useParams()
  const isEditMode = Boolean(id)
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const { isAdmin } = usePermissions()

  const [step, setStep] = useState(0)
  const [loaded, setLoaded] = useState(!isEditMode)

  const [productName, setProductName] = useState('')
  const [productCode, setProductCode] = useState('')
  const [recipeName, setRecipeName] = useState('')

  const [recipeId, setRecipeId] = useState<number | null>(id ? Number(id) : null)
  const [versionId, setVersionId] = useState<number | null>(null)
  const [refUrl, setRefUrl] = useState<string | null>(null)
  const [imgSize, setImgSize] = useState({ w: 800, h: 600 })

  const [fiducials, setFiducials] = useState<FiducialPoint[]>([])
  const [rois, setRois] = useState<ROIDraft[]>([])
  const [originalRoiIds, setOriginalRoiIds] = useState<number[]>([])
  const [selectedRoi, setSelectedRoi] = useState<number | null>(null)
  const [drawing, setDrawing] = useState(false)

  const { data: existingRecipe, isLoading: loadingRecipe } = useQuery({
    queryKey: ['recipe', id],
    queryFn: () => api.getRecipe(Number(id)),
    enabled: isEditMode && !!id,
  })

  useEffect(() => {
    if (!isAdmin) navigate('/recipes', { replace: true })
  }, [isAdmin, navigate])

  useEffect(() => {
    if (!existingRecipe || loaded) return
    const version = existingRecipe.current_version
    setRecipeId(existingRecipe.id)
    setRecipeName(existingRecipe.name)
    setProductName(existingRecipe.product_name || '')
    if (version) {
      setVersionId(version.id)
      const [w, h] = (version.expected_resolution || '800x600').split('x').map(Number)
      setImgSize({ w, h })
      if (version.reference_image_path) {
        setRefUrl(`/api/v1/recipes/${existingRecipe.id}/versions/${version.id}/reference/image?t=${Date.now()}`)
      }
      const cfg = version.alignment_config || {}
      if (cfg.fiducials?.length) {
        setFiducials(cfg.fiducials.map((f: any, i: number) => ({
          x: f.x, y: f.y, label: f.label || `P${i + 1}`,
        })))
      }
      const loadedRois: ROIDraft[] = (version.rois || []).map((roi: any) => ({
        id: roi.id,
        name: roi.name,
        designator: roi.designator || '',
        color: roi.color,
        geometry: {
          x: roi.geometry.x,
          y: roi.geometry.y,
          width: roi.geometry.width,
          height: roi.geometry.height,
        },
      }))
      setRois(loadedRois)
      setOriginalRoiIds(loadedRois.map((r) => r.id!).filter(Boolean))
      setStep(version.reference_image_path ? 2 : 1)
    } else {
      setStep(1)
    }
    setLoaded(true)
  }, [existingRecipe, loaded])

  const createRecipe = useMutation({
    mutationFn: async () => {
      const product = await api.createProduct({
        name: productName,
        code: productCode || productName.replace(/\s+/g, '-').toUpperCase(),
      })
      return api.createRecipe({ product_id: product.id, name: recipeName })
    },
    onSuccess: (data) => {
      setRecipeId(data.recipe_id)
      setVersionId(data.version_id)
      setStep(1)
    },
  })

  const captureReference = useMutation({
    mutationFn: () => api.captureReference(recipeId!, versionId!),
    onSuccess: (data) => {
      setRefUrl(data.url + '?t=' + Date.now())
      setImgSize({ w: data.width, h: data.height })
      setFiducials([])
      setStep(2)
    },
  })

  const saveFiducials = useMutation({
    mutationFn: () => api.updateAlignment(recipeId!, versionId!, {
      method: fiducials.length >= 2 ? 'fiducials' : 'template_matching',
      fiducials,
    }),
    onSuccess: () => setStep(3),
  })

  const saveRois = useMutation({
    mutationFn: async () => {
      if (isEditMode && recipeName) {
        await api.updateRecipe(recipeId!, { name: recipeName })
      }
      const currentIds: number[] = []
      for (let i = 0; i < rois.length; i++) {
        const roi = rois[i]
        const payload = {
          name: roi.name,
          designator: roi.designator,
          component_type: 'component',
          shape_type: 'rectangle',
          geometry: { shape_type: 'rectangle', ...roi.geometry, rotation: 0 },
          color: roi.color,
          sort_order: i,
        }
        if (roi.id) {
          await api.updateROI(roi.id, payload)
          currentIds.push(roi.id)
        } else {
          const saved = await api.createROI(recipeId!, versionId!, payload)
          currentIds.push(saved.id)
        }
      }
      const toDelete = originalRoiIds.filter((oid) => !currentIds.includes(oid))
      for (const roiId of toDelete) {
        await api.deleteROI(roiId)
      }
      setOriginalRoiIds(currentIds)
      return currentIds
    },
    onSuccess: () => setStep(4),
  })

  const publish = useMutation({
    mutationFn: () => api.publishRecipe(recipeId!, versionId!),
    onSuccess: async () => {
      await api.activateRecipe(recipeId!)
      queryClient.invalidateQueries({ queryKey: ['recipes'] })
      queryClient.invalidateQueries({ queryKey: ['recipe', id] })
      navigate('/inspection')
    },
  })

  if (!isAdmin) return null
  if (isEditMode && (loadingRecipe || !loaded)) return <LoadingSpinner />

  return (
    <div className="p-6 max-w-5xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold">{isEditMode ? 'Editar Receita' : 'Cadastrar Minha Placa'}</h1>
        <p className="text-pcb-text-secondary text-sm">
          Capture a referência, marque pontos para rotação, desenhe ROIs e publique
        </p>
      </div>

      <div className="flex gap-2">
        {STEPS.map((s, i) => (
          <div key={s} className={`flex-1 text-center py-2 rounded-lg text-sm font-medium ${
            i === step ? 'bg-pcb-green/20 text-pcb-green' :
            i < step ? 'bg-pcb-blue/10 text-pcb-blue' : 'bg-pcb-panel text-pcb-text-secondary'
          }`}>
            {i + 1}. {s}
          </div>
        ))}
      </div>

      {step === 0 && !isEditMode && (
        <Panel title="Dados da Placa">
          <div className="space-y-4 max-w-md">
            <div>
              <label className="text-sm text-pcb-text-secondary">Nome do Produto</label>
              <input value={productName} onChange={(e) => setProductName(e.target.value)}
                placeholder="Ex: Placa Controle v2"
                className="w-full mt-1 bg-pcb-bg border border-pcb-border rounded-lg px-3 py-2" />
            </div>
            <div>
              <label className="text-sm text-pcb-text-secondary">Código</label>
              <input value={productCode} onChange={(e) => setProductCode(e.target.value)}
                placeholder="Ex: PCB-001"
                className="w-full mt-1 bg-pcb-bg border border-pcb-border rounded-lg px-3 py-2" />
            </div>
            <div>
              <label className="text-sm text-pcb-text-secondary">Nome da Receita</label>
              <input value={recipeName} onChange={(e) => setRecipeName(e.target.value)}
                placeholder="Ex: Receita Inspeção Principal"
                className="w-full mt-1 bg-pcb-bg border border-pcb-border rounded-lg px-3 py-2" />
            </div>
            <Button variant="primary" onClick={() => createRecipe.mutate()}
              disabled={!productName || !recipeName || createRecipe.isPending}>
              Próximo →
            </Button>
          </div>
        </Panel>
      )}

      {step === 1 && (
        <Panel title={isEditMode ? 'Atualizar Imagem de Referência' : 'Capturar Imagem de Referência'}>
          {isEditMode && (
            <div className="mb-4 max-w-md">
              <label className="text-sm text-pcb-text-secondary">Nome da Receita</label>
              <input value={recipeName} onChange={(e) => setRecipeName(e.target.value)}
                className="w-full mt-1 bg-pcb-bg border border-pcb-border rounded-lg px-3 py-2" />
            </div>
          )}
          <CameraPreview />
          <div className="mt-4 flex gap-2">
            {!isEditMode && (
              <Button variant="secondary" icon={<ChevronLeft className="w-4 h-4" />} onClick={() => setStep(0)}>
                Voltar
              </Button>
            )}
            {isEditMode && refUrl && (
              <Button variant="secondary" icon={<ChevronRight className="w-4 h-4" />} onClick={() => setStep(2)}>
                Manter referência atual
              </Button>
            )}
            <Button variant="success" icon={<Save className="w-4 h-4" />}
              onClick={() => captureReference.mutate()}
              disabled={captureReference.isPending}>
              {isEditMode ? 'Capturar nova referência' : 'Salvar como Referência'}
            </Button>
          </div>
        </Panel>
      )}

      {step === 2 && refUrl && (
        <Panel title="Pontos de Referência (Rotação)">
          <p className="text-sm text-pcb-text-secondary mb-3">
            Marque cantos ou furos de referência da placa. Com 2+ pontos o sistema detecta rotação e posição na inspeção.
          </p>
          <FiducialEditor
            imageUrl={refUrl}
            imageWidth={imgSize.w}
            imageHeight={imgSize.h}
            points={fiducials}
            onChange={setFiducials}
          />
          <div className="mt-4 flex gap-2">
            <Button variant="secondary" icon={<ChevronLeft className="w-4 h-4" />} onClick={() => setStep(1)}>
              Voltar
            </Button>
            <Button variant="secondary" size="sm" onClick={() => setFiducials([])}>
              Limpar pontos
            </Button>
            <Button variant="primary" icon={<ChevronRight className="w-4 h-4" />}
              onClick={() => saveFiducials.mutate()}
              disabled={saveFiducials.isPending}>
              {fiducials.length >= 2 ? 'Salvar e continuar' : 'Pular (sem pontos)'}
            </Button>
          </div>
          {fiducials.length > 0 && fiducials.length < 2 && (
            <p className="text-xs text-pcb-yellow mt-2">Recomendado: marque pelo menos 2 pontos para detectar rotação</p>
          )}
        </Panel>
      )}

      {step === 3 && refUrl && (
        <Panel title="Marcar Regiões de Interesse">
          <div className="flex gap-2 mb-3">
            <Button variant={drawing ? 'warning' : 'secondary'} size="sm"
              onClick={() => setDrawing(!drawing)}>
              {drawing ? 'Desenhando...' : 'Desenhar ROI'}
            </Button>
            {selectedRoi !== null && (
              <Button variant="danger" size="sm" onClick={() => {
                setRois(rois.filter((_, i) => i !== selectedRoi))
                setSelectedRoi(null)
              }}>
                Remover selecionada
              </Button>
            )}
          </div>
          <ROIEditor
            imageUrl={refUrl}
            imageWidth={imgSize.w}
            imageHeight={imgSize.h}
            rois={rois}
            selectedIndex={selectedRoi}
            onSelect={setSelectedRoi}
            onChange={setRois}
            drawing={drawing}
          />
          <div className="mt-4 flex gap-2">
            <Button variant="secondary" icon={<ChevronLeft className="w-4 h-4" />} onClick={() => setStep(2)}>
              Voltar
            </Button>
            <Button variant="primary" icon={<ChevronRight className="w-4 h-4" />}
              onClick={() => saveRois.mutate()}
              disabled={rois.length === 0 || rois.some((r) => !r.name.trim()) || saveRois.isPending}>
              Salvar ROIs ({rois.length})
            </Button>
          </div>
        </Panel>
      )}

      {step === 4 && (
        <Panel title="Publicar Receita">
          <div className="text-center py-8 space-y-4">
            <CheckCircle className="w-16 h-16 text-pcb-green mx-auto" />
            <p className="text-lg">Receita pronta com {rois.length} ROIs</p>
            {fiducials.length >= 2 && (
              <p className="text-pcb-text-secondary text-sm">{fiducials.length} pontos de referência configurados</p>
            )}
            <Button variant="success" size="lg" onClick={() => publish.mutate()} disabled={publish.isPending}>
              Publicar e Ir para Inspeção
            </Button>
          </div>
        </Panel>
      )}
    </div>
  )
}
