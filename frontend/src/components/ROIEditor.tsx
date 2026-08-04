import { Stage, Layer, Rect, Transformer, Text, Group } from 'react-konva'
import { useEffect, useRef, useState } from 'react'
import type Konva from 'konva'
import { Button } from './ui'

export type ROIDraft = {
  id?: number
  name: string
  designator: string
  color: string
  geometry: { x: number; y: number; width: number; height: number }
}

type Props = {
  imageUrl: string
  imageWidth: number
  imageHeight: number
  rois: ROIDraft[]
  selectedIndex: number | null
  onSelect: (index: number | null) => void
  onChange: (rois: ROIDraft[]) => void
  drawing: boolean
}

type PendingRect = { x: number; y: number; width: number; height: number }

export default function ROIEditor({
  imageUrl, imageWidth, imageHeight, rois, selectedIndex, onSelect, onChange, drawing,
}: Props) {
  const containerRef = useRef<HTMLDivElement>(null)
  const trRef = useRef<Konva.Transformer>(null)
  const [scale, setScale] = useState(1)
  const [newRect, setNewRect] = useState<{ x: number; y: number; w: number; h: number } | null>(null)
  const [drawStart, setDrawStart] = useState<{ x: number; y: number } | null>(null)
  const [pendingRoi, setPendingRoi] = useState<PendingRect | null>(null)
  const [pendingName, setPendingName] = useState('')
  const [pendingDesignator, setPendingDesignator] = useState('')
  const nameInputRef = useRef<HTMLInputElement>(null)

  const colors = ['#2F8FFF', '#35C76F', '#F5B82E', '#EF4444', '#26C6DA']

  useEffect(() => {
    const update = () => {
      if (!containerRef.current || !imageWidth) return
      const w = containerRef.current.clientWidth
      setScale(w / imageWidth)
    }
    update()
    window.addEventListener('resize', update)
    return () => window.removeEventListener('resize', update)
  }, [imageWidth])

  useEffect(() => {
    if (trRef.current && selectedIndex !== null) {
      const stage = trRef.current.getStage()
      const node = stage?.findOne(`#roi-${selectedIndex}`)
      if (node) {
        trRef.current.nodes([node as Konva.Node])
        trRef.current.getLayer()?.batchDraw()
      }
    } else {
      trRef.current?.nodes([])
    }
  }, [selectedIndex, rois])

  useEffect(() => {
    if (pendingRoi) {
      const idx = rois.length + 1
      setPendingName(`Região ${idx}`)
      setPendingDesignator(`C${idx}`)
      setTimeout(() => nameInputRef.current?.focus(), 50)
    }
  }, [pendingRoi, rois.length])

  const toImageCoords = (sx: number, sy: number) => ({
    x: sx / scale,
    y: sy / scale,
  })

  const handleMouseDown = (e: Konva.KonvaEventObject<MouseEvent>) => {
    if (!drawing || pendingRoi) return
    if (e.target !== e.target.getStage()) return
    const pos = e.target.getStage()?.getPointerPosition()
    if (!pos) return
    const img = toImageCoords(pos.x, pos.y)
    setDrawStart(img)
    setNewRect({ x: img.x, y: img.y, w: 0, h: 0 })
    onSelect(null)
  }

  const handleMouseMove = (e: Konva.KonvaEventObject<MouseEvent>) => {
    if (!drawing || !drawStart) return
    const pos = e.target.getStage()?.getPointerPosition()
    if (!pos) return
    const img = toImageCoords(pos.x, pos.y)
    setNewRect({
      x: Math.min(drawStart.x, img.x),
      y: Math.min(drawStart.y, img.y),
      w: Math.abs(img.x - drawStart.x),
      h: Math.abs(img.y - drawStart.y),
    })
  }

  const handleMouseUp = () => {
    if (!drawing || !newRect || newRect.w < 10 || newRect.h < 10) {
      setDrawStart(null)
      setNewRect(null)
      return
    }
    setPendingRoi({
      x: newRect.x,
      y: newRect.y,
      width: newRect.w,
      height: newRect.h,
    })
    setDrawStart(null)
    setNewRect(null)
  }

  const confirmPendingRoi = () => {
    if (!pendingRoi || !pendingName.trim()) return
    const idx = rois.length + 1
    onChange([
      ...rois,
      {
        name: pendingName.trim(),
        designator: pendingDesignator.trim() || `C${idx}`,
        color: colors[idx % colors.length],
        geometry: pendingRoi,
      },
    ])
    setPendingRoi(null)
    setPendingName('')
    setPendingDesignator('')
    onSelect(rois.length)
  }

  const cancelPendingRoi = () => {
    setPendingRoi(null)
    setPendingName('')
    setPendingDesignator('')
  }

  const stageW = imageWidth * scale
  const stageH = imageHeight * scale

  return (
    <div className="space-y-3">
      <div ref={containerRef} className="relative bg-black rounded-lg overflow-hidden border border-pcb-border">
        <img
          src={imageUrl}
          alt="Referência"
          className="absolute inset-0 w-full h-full object-contain pointer-events-none"
          style={{ width: stageW, height: stageH }}
        />
        <Stage
          width={stageW}
          height={stageH}
          onMouseDown={handleMouseDown}
          onMouseMove={handleMouseMove}
          onMouseUp={handleMouseUp}
          style={{ cursor: drawing && !pendingRoi ? 'crosshair' : 'default' }}
        >
          <Layer scaleX={scale} scaleY={scale}>
            {rois.map((roi, i) => (
              <Group key={i}>
                <Rect
                  id={`roi-${i}`}
                  x={roi.geometry.x}
                  y={roi.geometry.y}
                  width={roi.geometry.width}
                  height={roi.geometry.height}
                  stroke={selectedIndex === i ? '#fff' : roi.color}
                  strokeWidth={selectedIndex === i ? 3 / scale : 2 / scale}
                  fill={`${roi.color}33`}
                  draggable={!drawing}
                  onClick={() => onSelect(i)}
                  onDragEnd={(e) => {
                    const updated = [...rois]
                    updated[i] = {
                      ...roi,
                      geometry: { ...roi.geometry, x: e.target.x(), y: e.target.y() },
                    }
                    onChange(updated)
                  }}
                  onTransformEnd={(e) => {
                    const node = e.target
                    const updated = [...rois]
                    updated[i] = {
                      ...roi,
                      geometry: {
                        x: node.x(),
                        y: node.y(),
                        width: node.width() * node.scaleX(),
                        height: node.height() * node.scaleY(),
                      },
                    }
                    node.scaleX(1)
                    node.scaleY(1)
                    onChange(updated)
                  }}
                />
                <Text
                  x={roi.geometry.x + 4}
                  y={roi.geometry.y + 4}
                  text={roi.name}
                  fontSize={14 / scale}
                  fill={roi.color}
                  fontStyle="bold"
                  listening={false}
                />
              </Group>
            ))}
            {newRect && (
              <Rect
                x={newRect.x}
                y={newRect.y}
                width={newRect.w}
                height={newRect.h}
                stroke="#fff"
                strokeWidth={2 / scale}
                dash={[4, 4]}
              />
            )}
            <Transformer ref={trRef} rotateEnabled={false} />
          </Layer>
        </Stage>
      </div>

      {pendingRoi && (
        <div className="bg-pcb-panel border border-pcb-green/50 rounded-lg p-4 space-y-3">
          <p className="text-sm font-medium text-pcb-green">Nomeie a nova região de interesse</p>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 max-w-lg">
            <div>
              <label className="text-xs text-pcb-text-secondary">Nome *</label>
              <input
                ref={nameInputRef}
                value={pendingName}
                onChange={(e) => setPendingName(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && confirmPendingRoi()}
                placeholder="Ex: Capacitor C12"
                className="w-full mt-1 bg-pcb-bg border border-pcb-border rounded-lg px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="text-xs text-pcb-text-secondary">Designador</label>
              <input
                value={pendingDesignator}
                onChange={(e) => setPendingDesignator(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && confirmPendingRoi()}
                placeholder="Ex: C12, R8, U1"
                className="w-full mt-1 bg-pcb-bg border border-pcb-border rounded-lg px-3 py-2 text-sm"
              />
            </div>
          </div>
          <div className="flex gap-2">
            <Button variant="success" size="sm" onClick={confirmPendingRoi} disabled={!pendingName.trim()}>
              Adicionar região
            </Button>
            <Button variant="secondary" size="sm" onClick={cancelPendingRoi}>
              Cancelar
            </Button>
          </div>
        </div>
      )}

      {rois.length > 0 && (
        <div className="border border-pcb-border rounded-lg overflow-hidden">
          <div className="bg-pcb-panel px-3 py-2 text-xs text-pcb-text-secondary font-medium">
            Regiões cadastradas ({rois.length})
          </div>
          <div className="divide-y divide-pcb-border max-h-48 overflow-y-auto">
            {rois.map((roi, i) => (
              <div
                key={i}
                className={`flex items-center gap-3 px-3 py-2 cursor-pointer hover:bg-pcb-panel/50 ${
                  selectedIndex === i ? 'bg-pcb-blue/10' : ''
                }`}
                onClick={() => onSelect(i)}
              >
                <div className="w-3 h-3 rounded-sm shrink-0" style={{ backgroundColor: roi.color }} />
                <input
                  value={roi.name}
                  onClick={(e) => e.stopPropagation()}
                  onChange={(e) => {
                    const updated = [...rois]
                    updated[i] = { ...roi, name: e.target.value }
                    onChange(updated)
                  }}
                  className="flex-1 bg-transparent border-b border-pcb-border px-1 py-0.5 text-sm focus:outline-none focus:border-pcb-blue"
                  placeholder="Nome da região"
                />
                <input
                  value={roi.designator}
                  onClick={(e) => e.stopPropagation()}
                  onChange={(e) => {
                    const updated = [...rois]
                    updated[i] = { ...roi, designator: e.target.value }
                    onChange(updated)
                  }}
                  className="w-20 bg-transparent border-b border-pcb-border px-1 py-0.5 text-sm text-pcb-text-secondary focus:outline-none focus:border-pcb-blue"
                  placeholder="C1"
                />
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
