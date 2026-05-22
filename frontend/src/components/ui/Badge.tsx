import { HTMLAttributes } from 'react'
import clsx from 'clsx'
import { statusBadge, severityBadge, standardChip } from '../../lib/status'

export type BadgeTone =
  | 'pass' | 'fail' | 'pending' | 'advisory'
  | 'critical' | 'major' | 'minor'
  | 'ibc' | 'ada' | 'nfpa' | 'ashrae'
  | 'submitted' | 'under_review' | 'corrections_required' | 'approved' | 'approved_with_conditions' | 'denied' | 'expired'
  | 'needs_info'

interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  tone: BadgeTone | string
  size?: 'sm' | 'md'
}

function styleFor(tone: string) {
  const upper = tone.toUpperCase()
  if (['IBC', 'ADA', 'NFPA', 'ASHRAE'].includes(upper)) {
    return standardChip(upper)
  }
  if (['critical', 'major', 'minor', 'advisory'].includes(tone)) {
    return severityBadge(tone)
  }
  return statusBadge(tone)
}

export function Badge({ tone, size = 'sm', className, children, ...rest }: BadgeProps) {
  const s = styleFor(tone)
  return (
    <span
      className={clsx(
        'inline-flex items-center font-medium rounded-full border whitespace-nowrap',
        s.bg, s.text, s.border,
        size === 'sm' ? 'text-xs px-2 py-0.5' : 'text-sm px-2.5 py-1',
        className,
      )}
      {...rest}
    >
      {children}
    </span>
  )
}

export default Badge
