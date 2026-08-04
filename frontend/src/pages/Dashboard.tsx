import { useQuery } from '@tanstack/react-query'
import { Activity, Camera, Radio, CheckCircle, XCircle, Clock } from 'lucide-react'
import { api } from '../services/api'
import { Panel, StatCard, StatusBadge, LoadingSpinner } from '../components/ui'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts'

export default function DashboardPage() {
  const { data: stats, isLoading } = useQuery({
    queryKey: ['dashboard'],
    queryFn: api.getDashboard,
    refetchInterval: 5000,
  })

  if (isLoading) return <LoadingSpinner />

  const chartData = [
    { name: 'OK', value: stats?.ok_count || 0, fill: '#35C76F' },
    { name: 'NOK', value: stats?.nok_count || 0, fill: '#EF4444' },
  ]

  return (
    <div className="p-6 space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Dashboard</h1>
          <p className="text-pcb-text-secondary text-sm">Visão geral do sistema de inspeção</p>
        </div>
        <div className="flex items-center gap-2">
          <span className={`w-2.5 h-2.5 rounded-full ${stats?.system_online ? 'bg-pcb-green animate-pulse' : 'bg-pcb-red'}`} />
          <span className="text-sm text-pcb-text-secondary">
            {stats?.system_online ? 'Sistema Online' : 'Sistema Offline'}
          </span>
        </div>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-4">
        <StatCard label="Inspeções Hoje" value={stats?.inspections_today || 0} />
        <StatCard label="OK" value={stats?.ok_count || 0} color="text-pcb-green" />
        <StatCard label="NOK" value={stats?.nok_count || 0} color="text-pcb-red" />
        <StatCard label="FPY" value={`${stats?.fpy || 0}%`} color="text-pcb-cyan" />
        <StatCard label="Tempo Médio" value={`${Math.round(stats?.avg_time_ms || 0)}ms`} />
        <StatCard label="Receita Ativa" value={stats?.active_recipe || '—'} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <Panel title="Status do Sistema">
          <div className="space-y-3">
            <StatusRow icon={<Camera className="w-4 h-4" />} label="Câmera"
              status={stats?.camera_connected ? 'Conectada' : 'Desconectada'}
              ok={stats?.camera_connected} />
            <StatusRow icon={<Radio className="w-4 h-4" />} label="Modbus"
              status={stats?.modbus_state || 'OFFLINE'}
              ok={stats?.modbus_state === 'READY'} />
            <StatusRow icon={<Activity className="w-4 h-4" />} label="Receita"
              status={stats?.active_recipe || 'Nenhuma'} ok={!!stats?.active_recipe} />
          </div>
        </Panel>

        <Panel title="Resultados do Dia">
          <ResponsiveContainer width="100%" height={180}>
            <BarChart data={chartData}>
              <XAxis dataKey="name" stroke="#9EABB5" fontSize={12} />
              <YAxis stroke="#9EABB5" fontSize={12} />
              <Tooltip contentStyle={{ background: '#131D25', border: '1px solid #26343E', borderRadius: 8 }} />
              <Bar dataKey="value" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </Panel>

        <Panel title="Últimas Inspeções">
          <div className="space-y-2 max-h-[200px] overflow-y-auto">
            {(stats?.recent_inspections || []).slice(0, 8).map((insp: any) => (
              <div key={insp.id} className="flex items-center justify-between py-1.5 border-b border-pcb-border/50 last:border-0">
                <div className="flex items-center gap-2">
                  {insp.overall_result === 'OK'
                    ? <CheckCircle className="w-4 h-4 text-pcb-green" />
                    : <XCircle className="w-4 h-4 text-pcb-red" />}
                  <span className="text-sm">#{insp.id}</span>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={insp.overall_result} />
                  <span className="text-xs text-pcb-text-secondary flex items-center gap-1">
                    <Clock className="w-3 h-3" />
                    {insp.total_time_ms ? `${Math.round(insp.total_time_ms)}ms` : '—'}
                  </span>
                </div>
              </div>
            ))}
            {(!stats?.recent_inspections || stats.recent_inspections.length === 0) && (
              <p className="text-sm text-pcb-text-secondary text-center py-4">Nenhuma inspeção registrada</p>
            )}
          </div>
        </Panel>
      </div>
    </div>
  )
}

function StatusRow({ icon, label, status, ok }: { icon: React.ReactNode; label: string; status: string; ok?: boolean }) {
  return (
    <div className="flex items-center justify-between">
      <div className="flex items-center gap-2 text-sm text-pcb-text-secondary">
        {icon}{label}
      </div>
      <span className={`text-sm font-medium ${ok ? 'text-pcb-green' : 'text-pcb-text-secondary'}`}>{status}</span>
    </div>
  )
}
