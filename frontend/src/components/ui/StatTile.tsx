import { ReactNode } from 'react'
import clsx from 'clsx'
import { TrendingUp, TrendingDown } from 'lucide-react'

export type StatAccent = 'brand' | 'pass' | 'fail' | 'pending' | 'ai' | 'neutral'

interface StatTileProps {
  label: string
  value: string | number
  delta?: { value: number; label?: string }
  icon?: ReactNode
  accent?: StatAccent
  sub?: string
}

const ACCENT_CARD: Record<StatAccent, string> = {
  brand: 'border-brand-100 bg-gradient-to-br from-brand-50 to-white',
  pass: 'border-emerald-100 bg-gradient-to-br from-emerald-50 to-white',
  fail: 'border-red-100 bg-gradient-to-br from-red-50 to-white',
  pending: 'border-amber-100 bg-gradient-to-br from-amber-50 to-white',
  ai: 'border-brand-100 bg-gradient-to-br from-brand-50 via-white to-cyan-50',
  neutral: 'border-paper-200 bg-white',
}

const ACCENT_ICON: Record<StatAccent, string> = {
  brand: 'text-brand-600 bg-brand-50',
  pass: 'text-emerald-600 bg-emerald-50',
  fail: 'text-red-600 bg-red-50',
  pending: 'text-amber-600 bg-amber-50',
  ai: 'text-white bg-ai-gradient shadow-ai',
  neutral: 'text-ink-700 bg-paper-100',
}

export function StatTile({ label, value, delta, icon, accent = 'neutral', sub }: StatTileProps) {
  const isAI = accent === 'ai'
  return (
    <div
      className={clsx(
        'rounded-xl border p-5 shadow-card transition-all duration-200 hover:-translate-y-0.5 hover:shadow-pop',
        ACCENT_CARD[accent],
      )}
    >
      <div className="flex items-center justify-between mb-3">
        <span className="text-xs font-medium uppercase tracking-wide text-ink-600">{label}</span>
        {icon && (
          <div
            className={clsx(
              'w-9 h-9 rounded-lg flex items-center justify-center',
              ACCENT_ICON[accent],
            )}
          >
            {icon}
          </div>
        )}
      </div>
      <div
        className={clsx(
          'text-4xl font-display font-bold num-tabular leading-tight',
          isAI && 'bg-ai-gradient bg-clip-text text-transparent',
          !isAI && 'text-ink-900',
        )}
      >
        {value}
      </div>
      <div className="flex items-center gap-2 mt-2">
        {delta && (
          <span
            className={clsx(
              'inline-flex items-center gap-0.5 text-xs font-medium',
              delta.value >= 0 ? 'text-emerald-600' : 'text-red-600',
            )}
          >
            {delta.value >= 0 ? <TrendingUp size={12} /> : <TrendingDown size={12} />}
            {Math.abs(delta.value).toFixed(1)}%
            {delta.label && <span className="text-ink-600 ml-1 font-normal">{delta.label}</span>}
          </span>
        )}
        {sub && <span className="text-xs text-ink-600">{sub}</span>}
      </div>
    </div>
  )
}

export default StatTile
