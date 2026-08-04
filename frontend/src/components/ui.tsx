import clsx from 'clsx'
import type { ReactNode } from 'react'

export function StatusBadge({ status }: { status: string }) {
  const config: Record<string, { bg: string; text: string; label: string }> = {
    OK: { bg: 'bg-pcb-green/20', text: 'text-pcb-green', label: 'OK' },
    Presente: { bg: 'bg-pcb-green/20', text: 'text-pcb-green', label: 'Presente' },
    NOK: { bg: 'bg-pcb-red/20', text: 'text-pcb-red', label: 'NOK' },
    Ausente: { bg: 'bg-pcb-red/20', text: 'text-pcb-red', label: 'Ausente' },
    REVIEW: { bg: 'bg-pcb-yellow/20', text: 'text-pcb-yellow', label: 'Revisão' },
    INCONCLUSIVE: { bg: 'bg-pcb-yellow/20', text: 'text-pcb-yellow', label: 'Inconclusivo' },
    ACQUISITION_ERROR: { bg: 'bg-pcb-red/20', text: 'text-pcb-red', label: 'Erro Aquisição' },
    PROCESSING_ERROR: { bg: 'bg-pcb-red/20', text: 'text-pcb-red', label: 'Erro Processamento' },
    IGNORED: { bg: 'bg-pcb-border/50', text: 'text-pcb-text-secondary', label: 'Ignorado' },
  }
  const c = config[status] || { bg: 'bg-pcb-border/50', text: 'text-pcb-text-secondary', label: status }

  return (
    <span className={clsx('inline-flex items-center px-2.5 py-0.5 rounded-md text-xs font-semibold', c.bg, c.text)}>
      {c.label}
    </span>
  )
}

export function Panel({ children, className, title }: { children: ReactNode; className?: string; title?: string }) {
  return (
    <div className={clsx('bg-pcb-panel border border-pcb-border rounded-lg shadow-sm', className)}>
      {title && (
        <div className="px-4 py-3 border-b border-pcb-border">
          <h3 className="text-sm font-semibold text-pcb-text">{title}</h3>
        </div>
      )}
      <div className="p-4">{children}</div>
    </div>
  )
}

export function StatCard({ label, value, sub, color = 'text-pcb-text' }: {
  label: string; value: string | number; sub?: string; color?: string
}) {
  return (
    <div className="bg-pcb-panel border border-pcb-border rounded-lg p-4">
      <p className="text-xs text-pcb-text-secondary uppercase tracking-wide">{label}</p>
      <p className={clsx('text-2xl font-bold mt-1', color)}>{value}</p>
      {sub && <p className="text-xs text-pcb-text-secondary mt-1">{sub}</p>}
    </div>
  )
}

export function Button({ children, variant = 'primary', size = 'md', className, disabled, onClick, icon }: {
  children: ReactNode
  variant?: 'primary' | 'danger' | 'secondary' | 'success' | 'warning'
  size?: 'sm' | 'md' | 'lg'
  className?: string
  disabled?: boolean
  onClick?: () => void
  icon?: ReactNode
}) {
  const variants = {
    primary: 'bg-pcb-blue hover:bg-pcb-blue/90 text-white',
    danger: 'bg-pcb-red hover:bg-pcb-red/90 text-white',
    secondary: 'bg-pcb-panel-secondary hover:bg-pcb-border text-pcb-text border border-pcb-border',
    success: 'bg-pcb-green hover:bg-pcb-green/90 text-white',
    warning: 'bg-pcb-yellow hover:bg-pcb-yellow/90 text-pcb-bg',
  }
  const sizes = {
    sm: 'px-3 py-1.5 text-sm',
    md: 'px-4 py-2 text-sm',
    lg: 'px-6 py-3 text-base font-semibold',
  }

  return (
    <button
      onClick={onClick}
      disabled={disabled}
      className={clsx(
        'inline-flex items-center justify-center gap-2 rounded-lg transition-colors font-medium',
        'disabled:opacity-50 disabled:cursor-not-allowed',
        variants[variant], sizes[size], className
      )}
    >
      {icon}{children}
    </button>
  )
}

export function LoadingSpinner() {
  return (
    <div className="flex items-center justify-center p-8">
      <div className="w-8 h-8 border-2 border-pcb-blue border-t-transparent rounded-full animate-spin" />
    </div>
  )
}
