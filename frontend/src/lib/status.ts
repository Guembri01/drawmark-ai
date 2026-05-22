/**
 * Single source of truth for status / severity / code-standard styling.
 * Replaces the duplicated maps in DashboardPage, ProjectsPage, ProjectDetailPage.
 */

export type StatusKey =
  | 'submitted'
  | 'under_review'
  | 'corrections_required'
  | 'approved'
  | 'approved_with_conditions'
  | 'denied'
  | 'expired'
  | 'pass'
  | 'fail'
  | 'needs_info'
  | 'pending'
  | 'advisory'

export type SeverityKey = 'critical' | 'major' | 'minor' | 'advisory'

export type StandardKey = 'IBC' | 'ADA' | 'NFPA' | 'ASHRAE'

interface BadgeStyle {
  bg: string
  text: string
  border: string
  hex: string
}

const STATUS_STYLES: Record<string, BadgeStyle> = {
  // project lifecycle
  submitted: { bg: 'bg-brand-50', text: 'text-brand-700', border: 'border-brand-100', hex: '#5E5BFF' },
  under_review: { bg: 'bg-amber-50', text: 'text-amber-700', border: 'border-amber-200', hex: '#F59E0B' },
  corrections_required: { bg: 'bg-orange-50', text: 'text-orange-700', border: 'border-orange-200', hex: '#F97316' },
  approved: { bg: 'bg-emerald-50', text: 'text-emerald-700', border: 'border-emerald-200', hex: '#16A34A' },
  approved_with_conditions: { bg: 'bg-emerald-50', text: 'text-emerald-700', border: 'border-emerald-200', hex: '#22C55E' },
  denied: { bg: 'bg-red-50', text: 'text-red-700', border: 'border-red-200', hex: '#DC2626' },
  expired: { bg: 'bg-paper-100', text: 'text-ink-600', border: 'border-paper-200', hex: '#6B7280' },
  // compliance item statuses
  pass: { bg: 'bg-emerald-50', text: 'text-emerald-700', border: 'border-emerald-200', hex: '#16A34A' },
  fail: { bg: 'bg-red-50', text: 'text-red-700', border: 'border-red-200', hex: '#DC2626' },
  needs_info: { bg: 'bg-amber-50', text: 'text-amber-700', border: 'border-amber-200', hex: '#F59E0B' },
  pending: { bg: 'bg-amber-50', text: 'text-amber-700', border: 'border-amber-200', hex: '#F59E0B' },
  advisory: { bg: 'bg-sky-50', text: 'text-sky-700', border: 'border-sky-200', hex: '#0EA5E9' },
}

const SEVERITY_STYLES: Record<SeverityKey, BadgeStyle> = {
  critical: { bg: 'bg-red-50', text: 'text-red-700', border: 'border-red-200', hex: '#DC2626' },
  major: { bg: 'bg-orange-50', text: 'text-orange-700', border: 'border-orange-200', hex: '#F97316' },
  minor: { bg: 'bg-yellow-50', text: 'text-yellow-700', border: 'border-yellow-200', hex: '#EAB308' },
  advisory: { bg: 'bg-blue-50', text: 'text-blue-700', border: 'border-blue-200', hex: '#3B82F6' },
}

const STANDARD_STYLES: Record<StandardKey, BadgeStyle & { dot: string }> = {
  IBC:    { bg: 'bg-slate-50', text: 'text-slate-700',   border: 'border-slate-200',   hex: '#475569', dot: '#475569' },
  ADA:    { bg: 'bg-teal-50',  text: 'text-teal-700',    border: 'border-teal-200',    hex: '#0D9488', dot: '#0D9488' },
  NFPA:   { bg: 'bg-red-50',   text: 'text-red-700',     border: 'border-red-200',     hex: '#DC2626', dot: '#DC2626' },
  ASHRAE: { bg: 'bg-green-50', text: 'text-green-700',   border: 'border-green-200',   hex: '#15803D', dot: '#15803D' },
}

const FALLBACK: BadgeStyle = { bg: 'bg-paper-100', text: 'text-ink-700', border: 'border-paper-200', hex: '#94A3B8' }

export function statusBadge(status: string | null | undefined): BadgeStyle {
  if (!status) return FALLBACK
  return STATUS_STYLES[status] ?? FALLBACK
}

export function statusColor(status: string | null | undefined): string {
  return statusBadge(status).hex
}

export function severityBadge(severity: string | null | undefined): BadgeStyle {
  if (!severity) return FALLBACK
  return SEVERITY_STYLES[severity as SeverityKey] ?? FALLBACK
}

export function standardChip(standard: string | null | undefined): BadgeStyle & { dot: string } {
  if (!standard) return { ...FALLBACK, dot: FALLBACK.hex }
  const key = standard.toUpperCase() as StandardKey
  return STANDARD_STYLES[key] ?? { ...FALLBACK, dot: FALLBACK.hex }
}

/** Brand palette for chart series in priority order. */
export const CHART_PALETTE = ['#5E5BFF', '#7C3AED', '#06B6D4', '#16A34A', '#F59E0B', '#EC4899', '#F97316']

/** Risk-score color thresholds — keep in lockstep with RiskGauge. */
export function riskColor(score: number): string {
  if (score >= 70) return '#DC2626'
  if (score >= 40) return '#F59E0B'
  return '#16A34A'
}

export function riskTextClass(score: number): string {
  if (score >= 70) return 'text-red-600'
  if (score >= 40) return 'text-amber-600'
  return 'text-emerald-600'
}
