import { Stage, Layer, Circle, Text, Group } from 'react-konva'
import { useEffect, useRef, useState } from 'react'
import type Konva from 'konva'

export type FiducialPoint = { x: number; y: number; label: string }

type Props = {
  imageUrl: string
  imageWidth: number
  imageHeight: number
  points: FiducialPoint[]
  onChange: (points: FiducialPoint[]) => void
}

export default function FiducialEditor({ imageUrl, imageWidth, imageHeight, points, onChange }: Props) {
  const containerRef = useRef<HTMLDivElement>(null)
  const [scale, setScale] = useState(1)

  useEffect(() => {
    const update = () => {
      if (!containerRef.current || !imageWidth) return
      setScale(containerRef.current.clientWidth / imageWidth)
    }
    update()
    window.addEventListener('resize', update)
    return () => window.removeEventListener('resize', update)
  }, [imageWidth])

  const toImageCoords = (sx: number, sy: number) => ({ x: sx / scale, y: sy / scale })

  const handleClick = (e: Konva.KonvaEventObject<MouseEvent>) => {
    if (e.target !== e.target.getStage()) return
    const pos = e.target.getStage()?.getPointerPosition()
    if (!pos) return
    const img = toImageCoords(pos.x, pos.y)
    const label = `P${points.length + 1}`
    onChange([...points, { x: img.x, y: img.y, label }])
  }

  const stageW = imageWidth * scale
  const stageH = imageHeight * scale

  return (
    <div className="space-y-2">
      <div ref={containerRef} className="relative bg-black rounded-lg overflow-hidden border border-pcb-border">
        <img
          src={imageUrl}
          alt="Referência"
          className="absolute inset-0 w-full h-full object-contain pointer-events-none"
          style={{ width: stageW, height: stageH }}
        />
        <Stage width={stageW} height={stageH} onClick={handleClick} style={{ cursor: 'crosshair' }}>
          <Layer scaleX={scale} scaleY={scale}>
            {points.map((pt, i) => (
              <Group key={i}>
                <Circle
                  x={pt.x}
                  y={pt.y}
                  radius={8 / scale}
                  fill="#F5B82E"
                  stroke="#fff"
                  strokeWidth={2 / scale}
                  onClick={(e) => {
                    e.cancelBubble = true
                    if (e.evt.shiftKey) {
                      onChange(points.filter((_, idx) => idx !== i))
                    }
                  }}
                />
                <Text
                  x={pt.x + 10 / scale}
                  y={pt.y - 6 / scale}
                  text={pt.label}
                  fontSize={14 / scale}
                  fill="#F5B82E"
                  fontStyle="bold"
                />
              </Group>
            ))}
          </Layer>
        </Stage>
      </div>
      <p className="text-xs text-pcb-text-secondary">
        Clique na imagem para marcar pontos de referência (mín. 2, ideal 3+). Shift+clique remove um ponto.
      </p>
    </div>
  )
}
