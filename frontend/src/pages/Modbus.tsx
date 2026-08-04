import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '../services/api'
import { Panel, Button, LoadingSpinner } from '../components/ui'
import { Radio, Zap, CheckCircle, RotateCcw } from 'lucide-react'
import clsx from 'clsx'

export default function ModbusPage() {
  const queryClient = useQueryClient()
  const { data: status, isLoading } = useQuery({
    queryKey: ['modbus'],
    queryFn: api.getModbusStatus,
    refetchInterval: 1000,
  })

  const triggerMut = useMutation({
    mutationFn: api.modbusTrigger,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['modbus'] }),
  })
  const ackMut = useMutation({
    mutationFn: api.modbusAck,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['modbus'] }),
  })
  const resetMut = useMutation({
    mutationFn: api.modbusReset,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['modbus'] }),
  })

  if (isLoading) return <LoadingSpinner />

  const stateColors: Record<string, string> = {
    READY: 'text-pcb-green',
    OFFLINE: 'text-pcb-red',
    PROCESSING: 'text-pcb-yellow',
    WAITING_ACK: 'text-pcb-cyan',
    ERROR: 'text-pcb-red',
  }

  const coilNames: Record<number, string> = {
    0: 'Trigger', 1: 'System Ready', 2: 'System Busy', 3: 'Result Ready',
    4: 'Result OK', 5: 'Result NOK', 6: 'Error', 7: 'ACK', 8: 'Reset', 9: 'Heartbeat',
  }

  return (
    <div className="p-6 space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Modbus TCP</h1>
        <p className="text-pcb-text-secondary text-sm">Comunicação industrial e simulador</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Panel title="Estado da Máquina">
          <div className="flex items-center gap-3 mb-4">
            <Radio className="w-6 h-6 text-pcb-cyan" />
            <span className={clsx('text-2xl font-bold', stateColors[status?.state] || 'text-pcb-text')}>
              {status?.state || 'OFFLINE'}
            </span>
          </div>

          <div className="grid grid-cols-3 gap-2 mb-4">
            <Button variant="warning" size="sm" icon={<Zap className="w-4 h-4" />}
              onClick={() => triggerMut.mutate()} disabled={triggerMut.isPending}>
              Trigger
            </Button>
            <Button variant="success" size="sm" icon={<CheckCircle className="w-4 h-4" />}
              onClick={() => ackMut.mutate()} disabled={ackMut.isPending}>
              ACK
            </Button>
            <Button variant="secondary" size="sm" icon={<RotateCcw className="w-4 h-4" />}
              onClick={() => resetMut.mutate()} disabled={resetMut.isPending}>
              Reset
            </Button>
          </div>
        </Panel>

        <Panel title="Coils">
          <div className="grid grid-cols-2 gap-2">
            {Object.entries(status?.coils || {}).map(([addr, val]) => (
              <div key={addr} className="flex items-center justify-between bg-pcb-bg rounded px-3 py-2 text-sm">
                <span className="text-pcb-text-secondary">{coilNames[Number(addr)] || `Coil ${addr}`}</span>
                <span className={val ? 'text-pcb-green font-bold' : 'text-pcb-text-secondary'}>
                  {val ? 'ON' : 'OFF'}
                </span>
              </div>
            ))}
          </div>
        </Panel>

        <Panel title="Registradores" className="lg:col-span-2">
          <div className="grid grid-cols-3 gap-2">
            {Object.entries(status?.holding_registers || {}).map(([addr, val]) => (
              <div key={addr} className="flex items-center justify-between bg-pcb-bg rounded px-3 py-2 text-sm">
                <span className="text-pcb-text-secondary">HR {addr}</span>
                <span className="font-mono">{val as number}</span>
              </div>
            ))}
            {Object.keys(status?.holding_registers || {}).length === 0 && (
              <p className="text-sm text-pcb-text-secondary col-span-3">Nenhum registrador ativo</p>
            )}
          </div>
        </Panel>

        <Panel title="Logs de Comunicação" className="lg:col-span-2">
          <div className="max-h-[250px] overflow-y-auto space-y-1 font-mono text-xs">
            {(status?.logs || []).slice().reverse().map((log: any, i: number) => (
              <div key={i} className="flex gap-2 py-0.5 border-b border-pcb-border/30">
                <span className="text-pcb-text-secondary shrink-0">
                  {new Date(log.timestamp * 1000).toLocaleTimeString()}
                </span>
                <span className="text-pcb-cyan shrink-0">[{log.state}]</span>
                <span>{log.message}</span>
              </div>
            ))}
            {(!status?.logs || status.logs.length === 0) && (
              <p className="text-pcb-text-secondary">Sem logs</p>
            )}
          </div>
        </Panel>
      </div>
    </div>
  )
}
