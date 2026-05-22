import { Sparkles } from 'lucide-react'
import clsx from 'clsx'

interface AIGeneratedProps {
  label?: string
  model?: string
  className?: string
}

/**
 * "AI Generated" chip — drop at the top of any AI-produced card so users
 * can tell at a glance which content was synthesized.
 */
export function AIGenerated({ label = 'AI Generated', model, className }: AIGeneratedProps) {
  return (
    <span
      className={clsx(
        'inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[11px] font-medium border border-brand-100 bg-brand-50 text-brand-700',
        className,
      )}
    >
      <Sparkles size={11} className="text-brand-500" />
      <span>{label}</span>
      {model && <span className="text-ink-600 font-mono">· {model}</span>}
    </span>
  )
}

export default AIGenerated
