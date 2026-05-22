import { ReactNode } from 'react'
import clsx from 'clsx'

interface EmptyStateProps {
  icon?: ReactNode
  title: string
  description?: string
  cta?: ReactNode
  className?: string
}

export function EmptyState({ icon, title, description, cta, className }: EmptyStateProps) {
  return (
    <div
      className={clsx(
        'bg-white border border-dashed border-paper-200 rounded-xl p-10 text-center',
        className,
      )}
    >
      {icon && (
        <div className="mx-auto w-12 h-12 rounded-xl bg-brand-50 text-brand-600 flex items-center justify-center mb-3">
          {icon}
        </div>
      )}
      <div className="text-ink-900 font-semibold">{title}</div>
      {description && (
        <p className="text-ink-600 text-sm mt-1 max-w-sm mx-auto">{description}</p>
      )}
      {cta && <div className="mt-4 flex items-center justify-center">{cta}</div>}
    </div>
  )
}

export default EmptyState
