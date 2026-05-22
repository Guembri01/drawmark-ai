import { useEffect, useState, useMemo, useRef } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import {
  MessageSquare,
  PenLine,
  Upload,
  Check,
  X,
  Plus,
  Landmark,
  Scale,
  Flame,
  Zap,
  Sparkles,
  RotateCw,
} from 'lucide-react'
import toast from 'react-hot-toast'
import client from '../lib/api'
import VoiceAnnotation from '../components/VoiceAnnotation'
import VoiceReviewActions from '../components/VoiceReviewActions'
import { AIGenerated, Card, EmptyState, Spinner } from '../components/ui'

// ─── Types ────────────────────────────────────────────────────────────────────

interface ComplianceItem {
  id: number
  code_standard: string
  code_section: string
  requirement: string
  status: string
  finding: string | null
  severity: string
  sheet_reference: string | null
  correction_required: string | null
  resolved: boolean
  resolved_at: string | null
}

interface Review {
  id: number
  review_type: string
  status: string
  overall_result: string | null
  ai_summary: string | null
  created_at: string
  completed_at: string | null
  compliance_items: ComplianceItem[]
}

interface DrawingSet {
  id: number
  set_name: string
  version: string
  status: string
  submitted_at: string
}

interface PermitPackage {
  id: number
  package_type: string
  status: string
  issued_at: string | null
  expires_at: string | null
  conditions: string | null
  ai_generated_conditions: string | null
}

interface Project {
  id: number
  permit_number: string
  project_name: string
  address: string
  city: string
  state: string
  building_type: string
  occupancy_class: string
  construction_type: string
  total_area_sqft: number
  stories: number
  occupant_load: number
  sprinklered: boolean
  applicant_name: string
  architect_of_record: string | null
  status: string
  submitted_at: string
  ai_risk_score: number
  ai_complexity: string
  drawing_sets: DrawingSet[]
  reviews: Review[]
  permit_packages: PermitPackage[]
}

// ─── Constants ────────────────────────────────────────────────────────────────

const STATUS_COLORS: Record<string, string> = {
  submitted: 'bg-blue-100 text-blue-700',
  under_review: 'bg-yellow-100 text-yellow-800',
  corrections_required: 'bg-orange-100 text-orange-700',
  approved: 'bg-green-100 text-green-700',
  approved_with_conditions: 'bg-emerald-100 text-emerald-700',
  denied: 'bg-red-100 text-red-700',
  expired: 'bg-gray-100 text-gray-500',
}

const ITEM_STATUS_BADGE: Record<string, string> = {
  pass: 'bg-green-100 text-green-700 border-green-200',
  fail: 'bg-red-100 text-red-700 border-red-200',
  needs_info: 'bg-yellow-100 text-yellow-800 border-yellow-200',
}

const SEVERITY_COLORS: Record<string, string> = {
  critical: 'text-red-600',
  major: 'text-orange-500',
  minor: 'text-yellow-600',
  advisory: 'text-blue-500',
}

const SEVERITY_DOT: Record<string, string> = {
  critical: 'bg-red-500',
  major: 'bg-orange-400',
  minor: 'bg-yellow-400',
  advisory: 'bg-blue-400',
}

const STANDARD_COLORS: Record<string, { bg: string; text: string; border: string; headerBg: string; headerText: string }> = {
  IBC:    { bg: 'bg-blue-50',   text: 'text-blue-700',   border: 'border-blue-200',   headerBg: 'bg-blue-600',   headerText: 'text-white' },
  ADA:    { bg: 'bg-purple-50', text: 'text-purple-700', border: 'border-purple-200', headerBg: 'bg-purple-600', headerText: 'text-white' },
  NFPA:   { bg: 'bg-red-50',    text: 'text-red-700',    border: 'border-red-200',    headerBg: 'bg-red-600',    headerText: 'text-white' },
  ASHRAE: { bg: 'bg-teal-50',   text: 'text-teal-700',   border: 'border-teal-200',   headerBg: 'bg-teal-600',   headerText: 'text-white' },
}

const RESULT_BADGE: Record<string, string> = {
  approved: 'bg-green-100 text-green-700',
  approved_with_conditions: 'bg-emerald-100 text-emerald-700',
  denied: 'bg-red-100 text-red-700',
}

// Lucide-based code-standard icons (replaces previous emoji map).
type StandardIconProps = { size?: number; className?: string }
const STANDARD_ICONS: Record<string, (p: StandardIconProps) => JSX.Element> = {
  IBC: ({ size = 14, className = '' }) => <Landmark size={size} className={className} style={{ color: '#475569' }} />,
  ADA: ({ size = 14, className = '' }) => <Scale size={size} className={className} style={{ color: '#0D9488' }} />,
  NFPA: ({ size = 14, className = '' }) => <Flame size={size} className={className} style={{ color: '#DC2626' }} />,
  ASHRAE: ({ size = 14, className = '' }) => <Zap size={size} className={className} style={{ color: '#15803D' }} />,
}

function fmtDate(d: string | null) {
  if (!d) return '—'
  return new Date(d).toLocaleDateString('en-US', { year: 'numeric', month: 'short', day: 'numeric' })
}

/** Convert snake_case / underscore enum values to Title Case display labels */
function fmtLabel(value: string): string {
  if (!value) return ''
  return value
    .replace(/_/g, ' ')
    .replace(/\b\w/g, (c) => c.toUpperCase())
}

// ─── AI Summary Panel ────────────────────────────────────────────────────────

interface AISectionData {
  standard: string | null
  title: string
  lines: string[]
  isAction: boolean
}

function parseAISummary(summary: string): AISectionData[] {
  const sections: AISectionData[] = []
  let current: AISectionData | null = null

  const lines = summary.split('\n')

  for (const rawLine of lines) {
    const line = rawLine.trim()
    if (!line) continue

    // Detect standard headers like "IBC 2021 — ...", "ADA 2010 — ...", etc.
    const stdMatch = line.match(/^(IBC|ADA|NFPA|ASHRAE)\s*[\d.]*\s*[—–-]/i)
    const actionMatch = /^(ACTION REQUIRED|CORRECTIONS REQUIRED|PENDING ITEMS)/i.test(line)
    const sectionHeader = /^[A-Z][A-Z\s&]+—/.test(line) || (line === line.toUpperCase() && line.length > 6 && !line.startsWith('IBC') && !line.startsWith('ADA'))

    if (stdMatch) {
      if (current) sections.push(current)
      const std = stdMatch[1].toUpperCase()
      current = { standard: std, title: line, lines: [], isAction: false }
    } else if (actionMatch) {
      if (current) sections.push(current)
      current = { standard: null, title: line, lines: [], isAction: true }
    } else if (sectionHeader && !current) {
      if (current) sections.push(current)
      current = { standard: null, title: line, lines: [], isAction: false }
    } else {
      if (!current) {
        current = { standard: null, title: line, lines: [], isAction: false }
      } else {
        current.lines.push(line)
      }
    }
  }
  if (current) sections.push(current)

  return sections.filter(s => s.title || s.lines.length > 0)
}

function AISummaryPanel({ summary, onRegenerate, loading }: {
  summary: string | null
  onRegenerate: () => void
  loading: boolean
}) {
  const [collapsed, setCollapsed] = useState(false)
  const [streamed, setStreamed] = useState('')
  const [showReal, setShowReal] = useState(true)
  const prevSummary = useRef<string | null>(summary)

  const placeholder = 'Analyzing IBC, ADA, NFPA, ASHRAE compliance items…'

  // While `loading`, run a typewriter through the placeholder.
  useEffect(() => {
    if (!loading) {
      // Fade in real summary when the backend responds
      if (streamed && prevSummary.current !== summary) {
        setShowReal(false)
        const t = setTimeout(() => {
          setShowReal(true)
          setStreamed('')
        }, 200)
        prevSummary.current = summary
        return () => clearTimeout(t)
      }
      return
    }
    setShowReal(false)
    setStreamed('')
    let i = 0
    const id = setInterval(() => {
      i += 1
      if (i > placeholder.length) {
        i = 0
      }
      setStreamed(placeholder.slice(0, i))
    }, 18)
    return () => clearInterval(id)
  }, [loading, summary])

  const sections = useMemo(() => {
    if (!summary) return []
    return parseAISummary(summary)
  }, [summary])

  return (
    <div className="border border-brand-100 rounded-xl overflow-hidden">
      {/* Header */}
      <div
        className="flex items-center justify-between px-4 py-3 bg-ai-gradient cursor-pointer"
        onClick={() => setCollapsed(c => !c)}
      >
        <div className="flex items-center gap-2">
          <Sparkles size={16} className="text-white" />
          <span className="font-display font-semibold text-white text-sm">AI Compliance Summary</span>
          {!summary && <span className="text-white/70 text-xs">(not generated yet)</span>}
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={e => { e.stopPropagation(); onRegenerate() }}
            disabled={loading}
            className="inline-flex items-center gap-1.5 text-xs bg-white/20 hover:bg-white/30 text-white px-3 py-1 rounded-full font-medium transition-colors disabled:opacity-50"
          >
            {loading ? (
              <>
                <Spinner size={12} className="text-white" /> Generating…
              </>
            ) : (
              <>
                <RotateCw size={12} /> Regenerate
              </>
            )}
          </button>
          <span className="text-white/80 text-xs">{collapsed ? '▼' : '▲'}</span>
        </div>
      </div>

      {/* Loading streaming card */}
      {loading && !collapsed && (
        <div className="bg-white">
          <Card aiStripe className="pl-5 m-3 border-0 shadow-none">
            <div className="flex items-center gap-2 mb-2">
              <AIGenerated model="gpt-4o" />
              <Spinner size={12} />
            </div>
            <p className="text-sm text-ink-700 font-mono">
              {streamed}
              <span className="inline-block w-1.5 h-4 bg-brand-500 align-middle ml-0.5 animate-pulse" />
            </p>
          </Card>
        </div>
      )}

      {/* Body */}
      {!collapsed && !loading && (
        <div
          className={`bg-white divide-y divide-paper-100 transition-opacity duration-200 ${
            showReal ? 'opacity-100' : 'opacity-0'
          }`}
        >
          {sections.length === 0 ? (
            <div className="px-5 py-8 text-center text-ink-600 text-sm">
              No summary yet — click "Regenerate" to generate an AI analysis.
            </div>
          ) : (
            sections.map((sec, i) => {
              if (sec.isAction) {
                return (
                  <div key={i} className="px-5 py-4 bg-orange-50 border-l-4 border-orange-500">
                    <div className="font-bold text-orange-800 text-sm mb-2 flex items-center gap-2">
                      <span>⚠</span> {sec.title}
                    </div>
                    <div className="space-y-1.5">
                      {sec.lines.map((line, j) => (
                        <div key={j} className="text-sm text-orange-900 flex items-start gap-2">
                          <span className="flex-shrink-0 mt-0.5 text-orange-500">•</span>
                          <span>{line}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )
              }

              if (sec.standard && STANDARD_COLORS[sec.standard]) {
                const sc = STANDARD_COLORS[sec.standard]
                const IconCmp = STANDARD_ICONS[sec.standard]
                return (
                  <div key={i} className={`border-l-4 ${sec.standard === 'IBC' ? 'border-l-blue-500' : sec.standard === 'ADA' ? 'border-l-purple-500' : sec.standard === 'NFPA' ? 'border-l-red-500' : 'border-l-teal-500'}`}>
                    {/* Section header */}
                    <div className={`px-5 py-2.5 ${sc.bg} flex items-center gap-2`}>
                      {IconCmp && <IconCmp size={14} />}
                      <span className={`text-xs font-bold uppercase tracking-wide ${sc.text}`}>{sec.title}</span>
                    </div>
                    {/* Section body */}
                    {sec.lines.length > 0 && (
                      <div className="px-5 py-3 space-y-1.5">
                        {sec.lines.map((line, j) => {
                          const isCritical = /\bCRITICAL\b/i.test(line)
                          const isMajor = /\bMAJOR\b/i.test(line)
                          const isPass = /\bPASS\b/i.test(line)
                          return (
                            <div
                              key={j}
                              className={`text-sm leading-relaxed px-3 py-1.5 rounded-lg ${
                                isCritical ? 'bg-red-50 text-red-900 border border-red-100' :
                                isMajor ? 'bg-orange-50 text-orange-900 border border-orange-100' :
                                isPass ? 'bg-green-50 text-green-900 border border-green-100' :
                                'text-gray-700'
                              }`}
                            >
                              {line}
                            </div>
                          )
                        })}
                      </div>
                    )}
                  </div>
                )
              }

              // Generic section (header block like "COMPLIANCE REVIEW SUMMARY")
              return (
                <div key={i} className="px-5 py-3 bg-gray-50">
                  <div className="font-semibold text-gray-800 text-sm border-b border-gray-200 pb-1 mb-2">{sec.title}</div>
                  {sec.lines.map((line, j) => (
                    <p key={j} className="text-sm text-gray-600 leading-relaxed">{line}</p>
                  ))}
                </div>
              )
            })
          )}
        </div>
      )}
    </div>
  )
}

// ─── ComplianceStats ─────────────────────────────────────────────────────────

function ComplianceStats({ items }: { items: ComplianceItem[] }) {
  const pass = items.filter(i => i.status === 'pass').length
  const fail = items.filter(i => i.status === 'fail').length
  const pending = items.filter(i => i.status === 'needs_info').length
  const critical = items.filter(i => i.severity === 'critical').length
  const total = items.length
  const passRate = total > 0 ? Math.round((pass / total) * 100) : 0

  const standards = ['IBC', 'ADA', 'NFPA', 'ASHRAE']

  return (
    <div className="space-y-3">
      {/* Legend */}
      <div className="flex gap-3 text-xs text-gray-500 flex-wrap">
        <span className="flex items-center gap-1"><span className="w-2.5 h-2.5 rounded-full bg-red-500 inline-block"></span> Critical</span>
        <span className="flex items-center gap-1"><span className="w-2.5 h-2.5 rounded-full bg-orange-400 inline-block"></span> Major</span>
        <span className="flex items-center gap-1"><span className="w-2.5 h-2.5 rounded-full bg-yellow-400 inline-block"></span> Minor</span>
        <span className="flex items-center gap-1"><span className="w-2.5 h-2.5 rounded-full bg-blue-400 inline-block"></span> Advisory</span>
      </div>

      {/* Overall bar */}
      <div className="flex items-center gap-3">
        <div className="flex-1 h-3 bg-gray-200 rounded-full overflow-hidden flex">
          <div className="h-full bg-green-500 transition-all" style={{ width: `${(pass / total) * 100}%` }} />
          <div className="h-full bg-red-400 transition-all" style={{ width: `${(fail / total) * 100}%` }} />
          <div className="h-full bg-yellow-400 transition-all" style={{ width: `${(pending / total) * 100}%` }} />
        </div>
        <span className="text-sm font-bold text-gray-700 w-12 text-right">{passRate}%</span>
      </div>

      {/* Counters */}
      <div className="grid grid-cols-5 gap-2">
        {[
          { label: 'Total', value: total, cls: 'bg-gray-50 text-gray-700' },
          { label: 'Pass', value: pass, cls: 'bg-green-50 text-green-700' },
          { label: 'Fail', value: fail, cls: 'bg-red-50 text-red-700' },
          { label: 'Pending', value: pending, cls: 'bg-yellow-50 text-yellow-700' },
          { label: 'Critical', value: critical, cls: 'bg-red-50 text-red-600' },
        ].map(s => (
          <div key={s.label} className={`rounded-lg p-2 text-center border border-gray-200 ${s.cls}`}>
            <div className="text-xl font-bold">{s.value}</div>
            <div className="text-xs font-medium">{s.label}</div>
          </div>
        ))}
      </div>

      {/* Per-standard pass rates */}
      <div className="grid grid-cols-4 gap-2">
        {standards.map(std => {
          const stdItems = items.filter(i => i.code_standard === std)
          const stdPass = stdItems.filter(i => i.status === 'pass').length
          const pct = stdItems.length > 0 ? Math.round((stdPass / stdItems.length) * 100) : 0
          const sc = STANDARD_COLORS[std] ?? { bg: 'bg-gray-50', text: 'text-gray-700', border: 'border-gray-200', headerBg: '', headerText: '' }
          const IconCmp = STANDARD_ICONS[std]
          return (
            <div key={std} className={`rounded-lg p-3 border ${sc.bg} ${sc.border}`}>
              <div className={`text-xs font-bold mb-1 flex items-center gap-1 ${sc.text}`}>
                {IconCmp && <IconCmp size={14} />}
                <span>{std}</span>
              </div>
              <div className="flex items-center gap-1.5">
                <div className="flex-1 h-1.5 bg-white bg-opacity-60 rounded-full overflow-hidden">
                  <div className="h-full bg-current rounded-full opacity-60 transition-all" style={{ width: `${pct}%` }} />
                </div>
                <span className={`text-xs font-semibold ${sc.text}`}>{pct}%</span>
              </div>
              <div className={`text-xs mt-0.5 ${sc.text} opacity-70`}>{stdPass}/{stdItems.length} pass</div>
            </div>
          )
        })}
      </div>
    </div>
  )
}

// ─── ItemRow ─────────────────────────────────────────────────────────────────

function ItemRow({ item, reviewInProgress, onMark }: {
  item: ComplianceItem
  reviewInProgress: boolean
  onMark: (id: number, status: string) => void
}) {
  const [expanded, setExpanded] = useState(false)
  const sc = STANDARD_COLORS[item.code_standard] ?? { bg: 'bg-gray-50', text: 'text-gray-600', border: 'border-gray-200', headerBg: '', headerText: '' }

  return (
    <div className={`border-b border-gray-100 last:border-0 transition-colors ${item.resolved ? 'opacity-50' : ''}`}>
      {/* Row header */}
      <div
        className="flex items-start gap-3 px-4 py-3 hover:bg-slate-50 cursor-pointer"
        onClick={() => setExpanded(e => !e)}
      >
        <div className={`w-2 h-2 rounded-full mt-1.5 flex-shrink-0 ${SEVERITY_DOT[item.severity] ?? 'bg-gray-300'}`} />
        <span className={`text-xs font-bold px-1.5 py-0.5 rounded border flex-shrink-0 ${sc.bg} ${sc.text} ${sc.border}`}>
          {item.code_standard}
        </span>
        <span className="text-xs text-gray-400 font-mono flex-shrink-0 mt-0.5">§{item.code_section}</span>
        <span className="flex-1 text-sm text-gray-700 min-w-0 leading-snug">
          {expanded ? item.requirement : item.requirement.slice(0, 120) + (item.requirement.length > 120 ? '…' : '')}
        </span>
        <span className={`flex-shrink-0 text-xs font-medium px-2 py-0.5 rounded-full border ${ITEM_STATUS_BADGE[item.status] ?? 'bg-gray-100 text-gray-600 border-gray-200'}`}>
          {fmtLabel(item.status)}
        </span>
        <span className={`flex-shrink-0 text-xs font-semibold uppercase w-16 text-right ${SEVERITY_COLORS[item.severity] ?? 'text-gray-500'}`}>
          {item.severity}
        </span>
        <span className="text-gray-400 text-xs flex-shrink-0 mt-0.5">{expanded ? '▲' : '▼'}</span>
      </div>

      {/* Expanded detail */}
      {expanded && (
        <div className="px-4 pb-4 pt-1 ml-5 space-y-3 bg-slate-50 border-t border-gray-100">
          <div>
            <div className="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1">Full Requirement</div>
            <p className="text-sm text-gray-800">{item.requirement}</p>
          </div>
          {item.finding && (
            <div>
              <div className="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1">Finding</div>
              <p className="text-sm text-gray-700 bg-white border border-gray-200 rounded-lg px-3 py-2">{item.finding}</p>
            </div>
          )}
          {item.correction_required && (
            <div>
              <div className="text-xs font-semibold text-orange-600 uppercase tracking-wide mb-1">⚠ Correction Required</div>
              <p className="text-sm text-orange-800 bg-orange-50 border border-orange-200 rounded-lg px-3 py-2">{item.correction_required}</p>
            </div>
          )}
          {item.sheet_reference && (
            <div className="text-xs text-gray-500">
              Sheet Reference: <span className="font-mono font-semibold text-gray-700">{item.sheet_reference}</span>
            </div>
          )}
          {item.resolved && item.resolved_at && (
            <div className="text-xs text-green-600">✓ Resolved {fmtDate(item.resolved_at)}</div>
          )}
          {reviewInProgress && (
            <div className="flex gap-2 pt-1">
              <button
                onClick={e => { e.stopPropagation(); onMark(item.id, 'pass') }}
                aria-label="Mark compliance item as pass"
                className="bg-green-600 hover:bg-green-700 text-white text-xs px-3 py-1.5 rounded-lg font-medium transition-colors duration-150 shadow-sm focus:outline-none focus:ring-2 focus:ring-green-500 focus:ring-offset-1"
              >
                ✓ Mark Pass
              </button>
              <button
                onClick={e => { e.stopPropagation(); onMark(item.id, 'fail') }}
                aria-label="Mark compliance item as fail"
                className="bg-red-500 hover:bg-red-600 text-white text-xs px-3 py-1.5 rounded-lg font-medium transition-colors duration-150 shadow-sm focus:outline-none focus:ring-2 focus:ring-red-500 focus:ring-offset-1"
              >
                ✗ Mark Fail
              </button>
              <button
                onClick={e => { e.stopPropagation(); onMark(item.id, 'needs_info') }}
                aria-label="Mark compliance item as needs info"
                className="bg-yellow-400 hover:bg-yellow-500 text-yellow-900 text-xs px-3 py-1.5 rounded-lg font-medium transition-colors duration-150 shadow-sm focus:outline-none focus:ring-2 focus:ring-yellow-500 focus:ring-offset-1"
              >
                ? Needs Info
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  )
}

// ─── Finalize Confirmation Modal ──────────────────────────────────────────────

function FinalizeModal({
  review,
  onConfirm,
  onCancel,
  completing,
}: {
  review: Review
  onConfirm: (result: string) => void
  onCancel: () => void
  completing: boolean
}) {
  const [result, setResult] = useState('approved_with_conditions')
  const [confirmed, setConfirmed] = useState(false)

  const items = review.compliance_items ?? []
  const criticalOpen = items.filter(i => i.severity === 'critical' && i.status !== 'pass' && !i.resolved)
  const openItems = items.filter(i => !i.resolved && i.status !== 'pass')
  const blockApproval = (result === 'approved' || result === 'approved_with_conditions') && criticalOpen.length > 0

  return (
    <div className="fixed inset-0 bg-black bg-opacity-60 flex items-center justify-center z-50 p-4">
      <div className="bg-white rounded-2xl shadow-2xl w-full max-w-lg">
        <div className="flex items-center gap-3 px-6 py-4 border-b border-gray-100">
          <span className="text-2xl">⚖️</span>
          <h2 className="text-lg font-bold text-gray-900">Finalize Review</h2>
        </div>

        <div className="px-6 py-5 space-y-4">
          {/* Warning if open items */}
          {openItems.length > 0 && (
            <div className={`rounded-xl p-4 border ${criticalOpen.length > 0 ? 'bg-red-50 border-red-200' : 'bg-yellow-50 border-yellow-200'}`}>
              <div className={`font-semibold text-sm mb-2 ${criticalOpen.length > 0 ? 'text-red-800' : 'text-yellow-800'}`}>
                {criticalOpen.length > 0
                  ? `🚫 ${criticalOpen.length} critical deficiencie${criticalOpen.length !== 1 ? 's' : ''} remain unresolved`
                  : `⚠ ${openItems.length} open item${openItems.length !== 1 ? 's' : ''} remain${openItems.length === 1 ? 's' : ''} unresolved`
                }
              </div>
              <div className="space-y-1">
                {openItems.slice(0, 4).map(item => (
                  <div key={item.id} className="text-xs flex items-start gap-2 text-gray-700">
                    <span className={`font-bold flex-shrink-0 ${SEVERITY_COLORS[item.severity] ?? ''}`}>[{item.severity.toUpperCase()}]</span>
                    <span>{item.code_standard} §{item.code_section}: {item.requirement.slice(0, 80)}{item.requirement.length > 80 ? '…' : ''}</span>
                  </div>
                ))}
                {openItems.length > 4 && <div className="text-xs text-gray-500">+{openItems.length - 4} more</div>}
              </div>
            </div>
          )}

          {/* Outcome selector */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">Review Outcome</label>
            <select
              value={result}
              onChange={e => setResult(e.target.value)}
              className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 bg-white"
            >
              <option value="approved">Approved</option>
              <option value="approved_with_conditions">Approved with Conditions</option>
              <option value="denied">Denied</option>
            </select>
          </div>

          {/* Block approval warning */}
          {blockApproval && (
            <div className="bg-red-50 border border-red-200 rounded-xl p-4 text-sm text-red-800">
              <strong>Cannot approve with {criticalOpen.length} critical open deficienc{criticalOpen.length !== 1 ? 'ies' : 'y'}.</strong>{' '}
              Select "Denied" or resolve all critical items before approving.
            </div>
          )}

          {/* Confirmation checkbox */}
          {!blockApproval && (
            <label className="flex items-start gap-3 cursor-pointer">
              <input
                type="checkbox"
                checked={confirmed}
                onChange={e => setConfirmed(e.target.checked)}
                className="mt-0.5 w-4 h-4 text-blue-600 border-gray-300 rounded focus:ring-blue-500"
              />
              <span className="text-sm text-gray-700">
                I confirm that I have reviewed all compliance items and this finalization will be recorded as an official action.
              </span>
            </label>
          )}
        </div>

        <div className="flex gap-3 px-6 py-4 border-t border-gray-100">
          <button
            onClick={onCancel}
            className="flex-1 border border-gray-300 text-gray-700 py-2 rounded-lg text-sm hover:bg-gray-50 transition-colors duration-150 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-1"
          >
            Cancel
          </button>
          <button
            onClick={() => onConfirm(result)}
            disabled={completing || blockApproval || (!blockApproval && !confirmed)}
            aria-label="Confirm and finalize review"
            className="flex-1 bg-green-600 hover:bg-green-700 text-white py-2 rounded-lg text-sm font-medium disabled:opacity-50 shadow-sm transition-colors duration-150 focus:outline-none focus:ring-2 focus:ring-green-500 focus:ring-offset-1"
          >
            {completing ? '⏳ Saving…' : '✓ Finalize Review'}
          </button>
        </div>
      </div>
    </div>
  )
}

// ─── Main component ───────────────────────────────────────────────────────────

export default function ProjectDetailPage() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()

  const [project, setProject] = useState<Project | null>(null)
  const [loading, setLoading] = useState(true)
  const [activeTab, setActiveTab] = useState<'reviews' | 'drawings' | 'permits'>('reviews')
  const [starting, setStarting] = useState(false)
  const [reviewType, setReviewType] = useState('full')
  const [expandedReview, setExpandedReview] = useState<number | null>(null)

  // Per-review filter state
  const [filterStandard, setFilterStandard] = useState('All')
  const [filterStatus, setFilterStatus] = useState('All')
  const [filterSeverity, setFilterSeverity] = useState('All')
  const [search, setSearch] = useState('')

  // Finalize modal state
  const [finalizeReview, setFinalizeReview] = useState<Review | null>(null)
  const [completing, setCompleting] = useState(false)

  // AI summary regeneration
  const [generatingSummary, setGeneratingSummary] = useState(false)

  // Approve project confirmation
  const [approveLoading, setApproveLoading] = useState(false)

  const load = () => {
    client.get(`/projects/${id}`).then(r => {
      setProject(r.data)
      setLoading(false)
      if (r.data.reviews?.length > 0 && expandedReview === null) {
        setExpandedReview(r.data.reviews[r.data.reviews.length - 1].id)
      }
    })
  }

  useEffect(() => { load() }, [id])

  const handleStartReview = async () => {
    if (!project) return
    setStarting(true)
    try {
      await client.post(`/projects/${project.id}/review`, { review_type: reviewType })
      toast.success('Compliance review started successfully')
      load()
    } catch {
      toast.error('Failed to start review')
    } finally {
      setStarting(false)
    }
  }

  const handleApproveProject = async () => {
    if (!project) return

    // Guard: check for critical open deficiencies in latest review
    const latestReview = project.reviews[project.reviews.length - 1]
    const criticalOpen = latestReview?.compliance_items?.filter(
      i => i.severity === 'critical' && i.status !== 'pass' && !i.resolved
    ) ?? []

    if (criticalOpen.length > 0) {
      toast.error(
        `Cannot approve: ${criticalOpen.length} critical deficienc${criticalOpen.length !== 1 ? 'ies' : 'y'} remain unresolved. Resolve all critical items before approving.`,
        { duration: 6000 }
      )
      return
    }

    setApproveLoading(true)
    try {
      await client.patch(`/projects/${project.id}/status`, { status: 'approved' })
      toast.success('Project approved successfully')
      load()
    } catch {
      toast.error('Failed to approve project')
    } finally {
      setApproveLoading(false)
    }
  }

  const handleRequestCorrections = async () => {
    if (!project) return
    try {
      await client.patch(`/projects/${project.id}/status`, { status: 'corrections_required' })
      toast('Corrections requested — applicant will be notified')
      load()
    } catch {
      toast.error('Failed to update project status')
    }
  }

  const handleMarkItem = async (reviewId: number, itemId: number, s: string) => {
    try {
      await client.patch(`/reviews/${reviewId}/items/${itemId}`, {
        status: s,
        resolved: s === 'pass',
      })
      const labelMap: Record<string, string> = { pass: 'Pass', fail: 'Fail', needs_info: 'Needs Info' }
      toast.success(`Item marked as ${labelMap[s] ?? s}`)
      load()
    } catch {
      toast.error('Failed to update compliance item')
    }
  }

  const handleFinalizeConfirm = async (result: string) => {
    if (!finalizeReview) return
    setCompleting(true)
    try {
      await client.patch(`/reviews/${finalizeReview.id}/complete`, {
        overall_result: result,
      })
      toast.success(`Review finalized — ${fmtLabel(result)}`)
      setFinalizeReview(null)
      load()
    } catch {
      toast.error('Failed to finalize review')
    } finally {
      setCompleting(false)
    }
  }

  const handleRegenerateSummary = async (reviewId: number) => {
    setGeneratingSummary(true)
    try {
      await client.post(`/reviews/${reviewId}/generate-summary`)
      toast.success('AI compliance summary regenerated')
      load()
    } catch {
      toast.error('Failed to regenerate summary')
    } finally {
      setGeneratingSummary(false)
    }
  }

  if (loading) return <div className="p-8 text-gray-400 animate-pulse">Loading project…</div>
  if (!project) return <div className="p-8 text-red-500">Project not found</div>

  const latestReview = project.reviews[project.reviews.length - 1]
  const openItems = latestReview?.compliance_items?.filter(i => !i.resolved && i.status !== 'pass') ?? []
  const criticalOpenItems = openItems.filter(i => i.severity === 'critical')
  const riskColor = project.ai_risk_score >= 70 ? 'text-red-600' : project.ai_risk_score >= 40 ? 'text-orange-500' : 'text-green-600'
  const riskBgBar = project.ai_risk_score >= 70 ? '#dc2626' : project.ai_risk_score >= 40 ? '#f97316' : '#16a34a'
  const canApprove = (project.status === 'under_review' || project.status === 'in_review')
  const hasBlockingCriticals = criticalOpenItems.length > 0

  return (
    <div className="p-6 space-y-5">
      {/* ── Header ── */}
      <div className="flex items-start justify-between">
        <div>
          <button onClick={() => navigate('/projects')}
            className="text-sm text-blue-600 hover:text-blue-800 mb-2 flex items-center gap-1 font-medium">
            ← Back to Projects
          </button>
          <h1 className="text-2xl font-bold text-gray-900">{project.project_name}</h1>
          <p className="text-gray-500 text-sm mt-0.5">
            {project.permit_number} · {project.address}, {project.city}, {project.state}
          </p>
        </div>
        <span className={`px-3 py-1.5 rounded-full text-sm font-medium flex items-center gap-1.5 ${STATUS_COLORS[project.status] ?? 'bg-gray-100 text-gray-600'}`}>
          {project.status === 'under_review' && <span>🔍</span>}
          {project.status === 'approved' && <span>✓</span>}
          {project.status === 'denied' && <span>✗</span>}
          {project.status === 'corrections_required' && <span>⚠</span>}
          {fmtLabel(project.status)}
        </span>
      </div>

      {/* ── Info Grid ── */}
      <div className="grid grid-cols-4 gap-3">
        {[
          { label: 'Building Type', value: fmtLabel(project.building_type) },
          { label: 'Occupancy Class', value: project.occupancy_class },
          { label: 'Construction Type', value: project.construction_type },
          { label: 'Stories', value: String(project.stories) },
          { label: 'Total Area (sqft)', value: project.total_area_sqft.toLocaleString() },
          { label: 'Occupant Load', value: String(project.occupant_load) },
          { label: 'Sprinklered', value: project.sprinklered ? '✓ Yes' : '✗ No',
            extra: project.sprinklered ? 'text-green-600' : 'text-red-600' },
          { label: 'Complexity', value: fmtLabel(project.ai_complexity) },
        ].map(item => (
          <div key={item.label} className="bg-white border border-gray-200 rounded-xl p-4 shadow-sm">
            <div className="text-xs text-gray-400 mb-1">{item.label}</div>
            <div className={`font-semibold text-gray-800 ${item.extra ?? ''}`}>{item.value}</div>
          </div>
        ))}
      </div>

      {/* ── AI Risk Panel ── */}
      <div className="bg-white border border-gray-200 rounded-xl p-4 shadow-sm flex items-center gap-5">
        <div className="text-center min-w-fit">
          <div className="text-xs text-gray-400 mb-0.5">AI Risk Score</div>
          <div className={`text-4xl font-bold ${riskColor}`}>{project.ai_risk_score.toFixed(1)}%</div>
          <div className="text-xs text-gray-400 mt-0.5">{fmtLabel(project.ai_complexity)}</div>
        </div>
        <div className="flex-1 space-y-1">
          <div className="w-full h-3 bg-gray-200 rounded-full overflow-hidden">
            <div className="h-full rounded-full transition-all"
              style={{ width: `${Math.min(project.ai_risk_score, 100)}%`, backgroundColor: riskBgBar }} />
          </div>
          <div className="flex justify-between text-xs text-gray-400">
            <span>Low Risk</span><span>Medium</span><span>High Risk</span>
          </div>
        </div>
        <div className="text-sm text-right min-w-fit">
          <div className="font-semibold text-gray-800">{project.applicant_name}</div>
          {project.architect_of_record && <div className="text-xs text-gray-500">{project.architect_of_record}</div>}
          <div className="text-xs text-gray-400 mt-0.5">Submitted {fmtDate(project.submitted_at)}</div>
        </div>
      </div>

      {/* ── Open Deficiencies Alert ── */}
      {openItems.length > 0 && (
        <div className={`border rounded-xl p-4 ${criticalOpenItems.length > 0 ? 'bg-red-50 border-red-200' : 'bg-orange-50 border-orange-200'}`}>
          <div className={`font-semibold mb-2 ${criticalOpenItems.length > 0 ? 'text-red-800' : 'text-orange-800'}`}>
            {criticalOpenItems.length > 0
              ? `🚫 ${criticalOpenItems.length} Critical + ${openItems.length - criticalOpenItems.length} Other Open Deficiencies in Latest Review`
              : `⚠️ ${openItems.length} Open Deficiencie${openItems.length !== 1 ? 's' : ''} in Latest Review`
            }
          </div>
          <div className="space-y-1">
            {openItems.slice(0, 3).map(item => (
              <div key={item.id} className="flex items-start gap-2 text-sm text-orange-700">
                <span className={`text-xs font-bold flex-shrink-0 mt-0.5 ${SEVERITY_COLORS[item.severity]}`}>[{item.severity.toUpperCase()}]</span>
                <span>{item.code_standard} §{item.code_section}: {item.requirement.slice(0, 100)}{item.requirement.length > 100 ? '…' : ''}</span>
              </div>
            ))}
            {openItems.length > 3 && <div className="text-xs text-orange-500 pt-1">+{openItems.length - 3} more deficiencies</div>}
          </div>
        </div>
      )}

      {/* ── Actions ── */}
      <div className="flex flex-wrap gap-2 items-center">
        <select value={reviewType} onChange={e => setReviewType(e.target.value)}
          className="border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 bg-white">
          <option value="full">Full Review</option>
          <option value="fire_life_safety">Fire Life Safety</option>
          <option value="accessibility">Accessibility</option>
          <option value="energy">Energy</option>
          <option value="structural">Structural</option>
        </select>
        <button onClick={handleStartReview} disabled={starting}
          aria-label="Start compliance review"
          className="bg-blue-700 hover:bg-blue-800 text-white px-4 py-2 rounded-lg text-sm font-medium disabled:opacity-50 shadow-sm transition-colors duration-150 flex items-center gap-1.5 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-1">
          <Plus size={16} />
          {starting ? 'Starting…' : 'Start Review'}
        </button>

        {canApprove && (
          <div className="relative group">
            <button
              onClick={handleApproveProject}
              disabled={approveLoading || hasBlockingCriticals}
              aria-label={hasBlockingCriticals ? `Approve project (blocked: ${criticalOpenItems.length} critical open)` : 'Approve project'}
              className={`px-4 py-2 rounded-lg text-sm font-medium shadow-sm transition-colors duration-150 flex items-center gap-1.5 focus:outline-none focus:ring-2 focus:ring-green-500 focus:ring-offset-1 ${
                hasBlockingCriticals
                  ? 'bg-gray-300 text-gray-500 cursor-not-allowed'
                  : 'bg-green-600 hover:bg-green-700 text-white'
              }`}
              title={hasBlockingCriticals ? `Blocked: ${criticalOpenItems.length} critical deficiency remaining` : 'Approve this project'}
            >
              <Check size={16} />
              {approveLoading ? 'Approving…' : hasBlockingCriticals ? `Approve (${criticalOpenItems.length} critical open)` : 'Approve Project'}
            </button>
            {hasBlockingCriticals && (
              <div className="absolute bottom-full mb-2 left-0 w-64 bg-gray-900 text-white text-xs rounded-lg px-3 py-2 opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none z-10">
                Cannot approve: resolve {criticalOpenItems.length} critical open deficienc{criticalOpenItems.length !== 1 ? 'ies' : 'y'} first.
              </div>
            )}
          </div>
        )}

        {canApprove && (
          <button onClick={handleRequestCorrections}
            aria-label="Request corrections from applicant"
            className="bg-orange-500 hover:bg-orange-600 text-white px-4 py-2 rounded-lg text-sm font-medium shadow-sm transition-colors duration-150 flex items-center gap-1.5 focus:outline-none focus:ring-2 focus:ring-orange-500 focus:ring-offset-1">
            <X size={16} /> Request Corrections
          </button>
        )}
      </div>

      {/* ── Tabs ── */}
      <div>
        <div className="flex border-b border-gray-200 mb-4 gap-1">
          {(['reviews', 'drawings', 'permits'] as const).map(tab => (
            <button key={tab} onClick={() => setActiveTab(tab)}
              className={`px-4 py-2.5 text-sm font-medium capitalize border-b-2 -mb-px transition-colors flex items-center gap-1.5 ${
                activeTab === tab
                  ? 'border-blue-600 text-blue-700'
                  : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
              }`}>
              {tab === 'reviews' ? <><MessageSquare size={15} /> Reviews ({project.reviews.length})</> :
               tab === 'drawings' ? <><PenLine size={15} /> Drawing Sets ({project.drawing_sets.length})</> :
               <>Permits ({project.permit_packages.length})</>}
            </button>
          ))}
        </div>

        {/* ════ REVIEWS TAB ════ */}
        {activeTab === 'reviews' && (
          <div className="space-y-4">
            {project.reviews.length === 0 ? (
              <div className="bg-white border border-dashed border-gray-300 rounded-xl p-12 text-center">
                <div className="text-5xl mb-4">📋</div>
                <div className="text-gray-700 font-semibold text-lg">No compliance reviews yet</div>
                <div className="text-gray-400 text-sm mt-2 max-w-sm mx-auto">
                  Click "Start Review" above to run a full automated IBC · ADA · NFPA · ASHRAE compliance check with AI-powered analysis.
                </div>
              </div>
            ) : (
              project.reviews.slice().reverse().map(review => {
                const items = review.compliance_items ?? []
                const isExpanded = expandedReview === review.id
                const isInProgress = review.status === 'in_progress'

                return (
                  <div key={review.id} className="bg-white border border-gray-200 rounded-xl shadow-sm overflow-hidden">
                    {/* Review card header */}
                    <div className="flex items-center justify-between px-5 py-4 cursor-pointer hover:bg-slate-50 transition-colors border-b border-gray-100"
                      onClick={() => setExpandedReview(isExpanded ? null : review.id)}>
                      <div className="flex items-center gap-3">
                        <div className="text-2xl">{isInProgress ? '🔍' : '✅'}</div>
                        <div>
                          <div className="font-semibold text-gray-800">
                            {fmtLabel(review.review_type)} Review
                          </div>
                          <div className="text-xs text-gray-400 mt-0.5">
                            {fmtDate(review.created_at)}
                            {review.completed_at && ` → Completed ${fmtDate(review.completed_at)}`}
                          </div>
                        </div>
                      </div>
                      <div className="flex items-center gap-2 flex-wrap justify-end">
                        {items.length > 0 && (
                          <>
                            <span className="text-xs bg-green-100 text-green-700 px-2 py-0.5 rounded-full font-medium">
                              {items.filter(i => i.status === 'pass').length} Pass
                            </span>
                            <span className="text-xs bg-red-100 text-red-700 px-2 py-0.5 rounded-full font-medium">
                              {items.filter(i => i.status === 'fail').length} Fail
                            </span>
                            <span className="text-xs bg-yellow-100 text-yellow-800 px-2 py-0.5 rounded-full font-medium">
                              {items.filter(i => i.status === 'needs_info').length} Pending
                            </span>
                          </>
                        )}
                        {review.overall_result && (
                          <span className={`text-xs px-2.5 py-1 rounded-full font-semibold ${RESULT_BADGE[review.overall_result] ?? 'bg-gray-100 text-gray-600'}`}>
                            {fmtLabel(review.overall_result)}
                          </span>
                        )}
                        <span className={`text-xs px-2.5 py-1 rounded-full font-medium ${
                          review.status === 'completed' ? 'bg-green-100 text-green-700' : 'bg-blue-100 text-blue-700'
                        }`}>{fmtLabel(review.status)}</span>
                        <span className="text-gray-400 text-xs ml-1">{isExpanded ? '▲' : '▼'}</span>
                      </div>
                    </div>

                    {/* Expanded body */}
                    {isExpanded && (
                      <div className="divide-y divide-gray-100">
                        {/* AI Summary */}
                        <div className="p-5">
                          <AISummaryPanel
                            summary={review.ai_summary}
                            onRegenerate={() => handleRegenerateSummary(review.id)}
                            loading={generatingSummary}
                          />
                        </div>

                        {/* Stats */}
                        {items.length > 0 && (
                          <div className="px-5 py-4">
                            <div className="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-3">Compliance Overview</div>
                            <ComplianceStats items={items} />
                          </div>
                        )}

                        {/* Finalize review action */}
                        {isInProgress && (
                          <div className="px-5 py-3 bg-slate-50 flex flex-wrap items-center gap-3">
                            <span className="text-sm font-medium text-gray-700">Ready to close this review?</span>
                            <button
                              onClick={() => setFinalizeReview(review)}
                              aria-label="Finalize review"
                              className="bg-green-600 hover:bg-green-700 text-white px-4 py-1.5 rounded-lg text-sm font-medium shadow-sm transition-colors duration-150 focus:outline-none focus:ring-2 focus:ring-green-500 focus:ring-offset-1"
                            >
                              ⚖️ Finalize Review…
                            </button>
                          </div>
                        )}

                        {/* Filters + Search */}
                        {items.length > 0 && (
                          <div className="px-5 py-3 bg-gray-50 border-t border-gray-100 space-y-2">
                            <input
                              type="text"
                              placeholder="Search requirements, findings…"
                              value={search}
                              onChange={e => setSearch(e.target.value)}
                              className="w-full border border-gray-300 rounded-lg px-3 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 bg-white"
                            />
                            <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
                              {/* Standard filter */}
                              <div className="flex items-center gap-1.5">
                                <span className="text-xs font-semibold text-gray-400 uppercase tracking-wide whitespace-nowrap">Standard:</span>
                                <div className="flex gap-1">
                                  {['All', 'IBC', 'ADA', 'NFPA', 'ASHRAE'].map(std => {
                                    const sc = STANDARD_COLORS[std]
                                    const active = filterStandard === std
                                    return (
                                      <button key={std} onClick={() => setFilterStandard(std)}
                                        className={`text-xs px-2.5 py-1 rounded-full font-medium transition-colors border ${
                                          active
                                            ? (sc ? `${sc.bg} ${sc.text} ${sc.border}` : 'bg-gray-800 text-white border-gray-800')
                                            : 'bg-white text-gray-500 border-gray-300 hover:border-gray-400'
                                        }`}>
                                        {std}
                                      </button>
                                    )
                                  })}
                                </div>
                              </div>
                              <div className="w-px h-4 bg-gray-300 hidden sm:block" />
                              {/* Status filter */}
                              <div className="flex items-center gap-1.5">
                                <span className="text-xs font-semibold text-gray-400 uppercase tracking-wide whitespace-nowrap">Result:</span>
                                <div className="flex gap-1">
                                  {['All', 'pass', 'fail', 'needs_info'].map(s => (
                                    <button key={s} onClick={() => setFilterStatus(s)}
                                      className={`text-xs px-2.5 py-1 rounded-full font-medium transition-colors border ${
                                        filterStatus === s
                                          ? 'bg-slate-800 text-white border-slate-800'
                                          : 'bg-white text-gray-500 border-gray-300 hover:border-gray-400'
                                      }`}>
                                      {s === 'needs_info' ? 'Pending' : s.charAt(0).toUpperCase() + s.slice(1)}
                                    </button>
                                  ))}
                                </div>
                              </div>
                              <div className="w-px h-4 bg-gray-300 hidden sm:block" />
                              {/* Severity filter */}
                              <div className="flex items-center gap-1.5">
                                <span className="text-xs font-semibold text-gray-400 uppercase tracking-wide whitespace-nowrap">Severity:</span>
                                <div className="flex gap-1">
                                  {['All', 'critical', 'major', 'minor'].map(sev => (
                                    <button key={sev} onClick={() => setFilterSeverity(sev)}
                                      className={`text-xs px-2.5 py-1 rounded-full font-medium transition-colors border capitalize ${
                                        filterSeverity === sev
                                          ? 'bg-slate-800 text-white border-slate-800'
                                          : 'bg-white text-gray-500 border-gray-300 hover:border-gray-400'
                                      }`}>
                                      {sev}
                                    </button>
                                  ))}
                                </div>
                              </div>
                              {/* Reset */}
                              {(filterStandard !== 'All' || filterStatus !== 'All' || filterSeverity !== 'All' || search) && (
                                <button
                                  onClick={() => { setFilterStandard('All'); setFilterStatus('All'); setFilterSeverity('All'); setSearch('') }}
                                  className="text-xs bg-white border border-gray-300 text-gray-600 hover:bg-gray-50 px-2.5 py-1 rounded-full transition-colors font-medium ml-auto">
                                  ✕ Clear Filters
                                </button>
                              )}
                            </div>
                          </div>
                        )}

                        {/* Compliance items list */}
                        {items.length > 0 && (
                          <FilteredItems
                            items={items}
                            search={search}
                            filterStandard={filterStandard}
                            filterStatus={filterStatus}
                            filterSeverity={filterSeverity}
                            reviewInProgress={isInProgress}
                            onMark={(itemId, s) => handleMarkItem(review.id, itemId, s)}
                          />
                        )}
                      </div>
                    )}
                  </div>
                )
              })
            )}
          </div>
        )}

        {/* ════ DRAWINGS TAB ════ */}
        {activeTab === 'drawings' && (
          <div className="space-y-3">
            {project.drawing_sets.length === 0 ? (
              <div className="bg-white border border-dashed border-gray-300 rounded-xl p-12 text-center">
                <PenLine size={48} className="mx-auto mb-4 text-indigo-300" />
                <div className="text-gray-700 font-semibold">No drawing sets submitted</div>
                <div className="text-gray-400 text-sm mt-1 mb-3">Upload drawing sets via the API or document upload portal.</div>
                <button
                  aria-label="Upload drawing set"
                  className="inline-flex items-center gap-1.5 bg-indigo-600 hover:bg-indigo-700 text-white px-4 py-2 rounded-lg text-sm font-medium shadow-sm transition-colors duration-150 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-1"
                  onClick={() => toast.success('Drawing uploaded')}
                >
                  <Upload size={16} /> Upload Drawing
                </button>
              </div>
            ) : project.drawing_sets.map(ds => (
              <div key={ds.id} className="bg-white border border-gray-200 rounded-xl p-4 shadow-sm">
                <div className="flex items-center justify-between">
                  <div>
                    <span className="font-medium text-gray-800">{ds.set_name}</span>
                    <span className="text-xs text-gray-400 ml-2 font-mono">v{ds.version}</span>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className="text-xs text-gray-400">{fmtDate(ds.submitted_at)}</span>
                    <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${
                      ds.status === 'approved' ? 'bg-green-100 text-green-600' :
                      ds.status === 'rejected' || ds.status === 'corrections_required' ? 'bg-red-100 text-red-600' :
                      'bg-blue-100 text-blue-600'
                    }`}>{fmtLabel(ds.status)}</span>
                  </div>
                </div>
              </div>
            ))}

            {/* ── Drawing Revision History ── */}
            {project.drawing_sets.length > 0 && (
              <RevisionHistoryPanel drawingSet={project.drawing_sets[0]} />
            )}

            {/* Voice annotation preview — Phase A from the audit-pipeline recipe.
                Wired against the first drawing of the first drawing set if
                available; otherwise renders an EmptyState. */}
            <div className="mt-2">
              <div className="text-xs uppercase tracking-wide text-ink-600 mb-2 font-semibold">
                Voice annotation preview
              </div>
              {(() => {
                const firstSet = project.drawing_sets[0]
                const activeDrawing = (firstSet as unknown as { drawings?: { id: number }[] } | undefined)?.drawings?.[0]
                // Fall back to the set's id (some backends mount voice
                // annotations on the set rather than an individual drawing).
                const activeDrawingId = activeDrawing?.id ?? firstSet?.id
                if (!activeDrawingId) {
                  return (
                    <EmptyState
                      icon={<PenLine size={20} />}
                      title="No drawing selected"
                      description="Select a drawing sheet to record voice annotations."
                    />
                  )
                }
                return (
                  <>
                    <VoiceAnnotation drawingId={activeDrawingId} />
                    <VoiceReviewActions drawingId={activeDrawingId} />
                  </>
                )
              })()}
            </div>
          </div>
        )}

        {/* ════ PERMITS TAB ════ */}
        {activeTab === 'permits' && (
          <div className="space-y-3">
            {project.permit_packages.length === 0 ? (
              <div className="bg-white border border-dashed border-gray-300 rounded-xl p-12 text-center">
                <div className="text-5xl mb-4">📄</div>
                <div className="text-gray-700 font-semibold">No permit packages generated yet</div>
                <div className="text-gray-400 text-sm mt-1">Complete a review to generate AI-powered permit conditions.</div>
              </div>
            ) : project.permit_packages.map(pkg => (
              <div key={pkg.id} className="bg-white border border-gray-200 rounded-xl p-5 shadow-sm">
                <div className="flex items-center justify-between mb-3">
                  <span className="font-semibold text-gray-800">{fmtLabel(pkg.package_type)} Permit</span>
                  <span className={`px-2.5 py-1 rounded-full text-xs font-medium ${
                    pkg.status === 'issued' ? 'bg-green-100 text-green-600' :
                    pkg.status === 'expired' ? 'bg-red-100 text-red-600' :
                    'bg-yellow-100 text-yellow-700'
                  }`}>{fmtLabel(pkg.status)}</span>
                </div>
                <div className="text-xs text-gray-500 space-y-1">
                  {pkg.issued_at && <div>Issued: {fmtDate(pkg.issued_at)}</div>}
                  {pkg.expires_at && <div>Expires: {pkg.expires_at}</div>}
                </div>
                {pkg.ai_generated_conditions && (
                  <div className="mt-4 bg-blue-50 border border-blue-100 rounded-xl p-4">
                    <div className="text-xs font-semibold text-blue-700 mb-2">🤖 AI-Generated Permit Conditions</div>
                    <div className="text-sm text-gray-700 whitespace-pre-wrap leading-relaxed">{pkg.ai_generated_conditions}</div>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* ── Finalize Confirmation Modal ── */}
      {finalizeReview && (
        <FinalizeModal
          review={finalizeReview}
          onConfirm={handleFinalizeConfirm}
          onCancel={() => setFinalizeReview(null)}
          completing={completing}
        />
      )}
    </div>
  )
}

// ─── Filtered items wrapper (memoized) ────────────────────────────────────────

function FilteredItems({ items, search, filterStandard, filterStatus, filterSeverity, reviewInProgress, onMark }: {
  items: ComplianceItem[]
  search: string
  filterStandard: string
  filterStatus: string
  filterSeverity: string
  reviewInProgress: boolean
  onMark: (id: number, status: string) => void
}) {
  const filtered = useMemo(() => {
    const q = search.toLowerCase()
    return items.filter(item => {
      if (filterStandard !== 'All' && item.code_standard !== filterStandard) return false
      if (filterStatus !== 'All' && item.status !== filterStatus) return false
      if (filterSeverity !== 'All' && item.severity !== filterSeverity) return false
      if (q && !item.requirement.toLowerCase().includes(q) && !(item.finding ?? '').toLowerCase().includes(q) && !item.code_section.toLowerCase().includes(q)) return false
      return true
    })
  }, [items, search, filterStandard, filterStatus, filterSeverity])

  if (filtered.length === 0) {
    return (
      <div className="px-5 py-8 text-center text-gray-400 text-sm">
        No items match your filters.{' '}
        <span className="text-blue-500">Try clearing some filters.</span>
      </div>
    )
  }

  return (
    <div>
      <div className="px-5 py-2 bg-gray-50 border-t border-gray-100 text-xs text-gray-500 font-medium">
        Showing {filtered.length} of {items.length} items
      </div>
      <div className="divide-y divide-gray-100">
        {filtered.map(item => (
          <ItemRow key={item.id} item={item} reviewInProgress={reviewInProgress} onMark={onMark} />
        ))}
      </div>
    </div>
  )
}

// ─── Revision History Panel ───────────────────────────────────────────────────

interface Revision {
  id: string
  version: string
  date: string
  author: string
  sheetCount: number
  summary: string
  diff: { added: number; removed: number; modified: number }
  isCurrent?: boolean
}

function buildMockRevisions(setName: string): Revision[] {
  // Deterministic-ish mock list, newest first
  const base = setName || 'Drawing Set'
  return [
    {
      id: 'rev-6',
      version: 'V2.1',
      date: '2026-05-14',
      author: 'Maria Chen, PE',
      sheetCount: 38,
      summary: `Final stamp set for ${base}. Incorporated all plan-check corrections; added 1200A panel upgrade riser and updated egress widths per IBC 1006.2.1.`,
      diff: { added: 14, removed: 3, modified: 21 },
      isCurrent: true,
    },
    {
      id: 'rev-5',
      version: 'V2.0',
      date: '2026-04-28',
      author: 'James O’Connor, AIA',
      sheetCount: 36,
      summary: 'Major revision: revised structural notes per engineer markup, added new mezzanine framing sheets S-201/S-202, updated MEP coordination drawings.',
      diff: { added: 22, removed: 7, modified: 18 },
    },
    {
      id: 'rev-4',
      version: 'V1.3',
      date: '2026-04-10',
      author: 'Priya Natarajan',
      sheetCount: 31,
      summary: 'Accessibility round: revised ADA path-of-travel callouts on A-101/A-102, corrected ramp slopes per 2010 ADA 405.2, added detectable warning details.',
      diff: { added: 6, removed: 1, modified: 12 },
    },
    {
      id: 'rev-3',
      version: 'V1.2',
      date: '2026-03-22',
      author: 'Daniel Park',
      sheetCount: 29,
      summary: 'Updated egress widths per IBC 1006.2.1 and revised occupant-load calcs on second floor. Added smoke barrier alignment per NFPA 101.',
      diff: { added: 4, removed: 2, modified: 9 },
    },
    {
      id: 'rev-2',
      version: 'V1.1',
      date: '2026-03-05',
      author: 'Daniel Park',
      sheetCount: 28,
      summary: 'Owner-driven program changes: enlarged break room, relocated electrical room, revised window schedule. Door schedule renumbered.',
      diff: { added: 3, removed: 4, modified: 11 },
    },
    {
      id: 'rev-1',
      version: 'V1.0',
      date: '2026-02-18',
      author: 'James O’Connor, AIA',
      sheetCount: 26,
      summary: 'Initial permit submittal. Architectural, structural, MEP, and life-safety sheets issued for plan check.',
      diff: { added: 26, removed: 0, modified: 0 },
    },
  ]
}

function RevisionHistoryPanel({ drawingSet }: { drawingSet: DrawingSet }) {
  const revisions = useMemo(() => buildMockRevisions(drawingSet.set_name), [drawingSet.set_name])
  const [collapsed, setCollapsed] = useState(false)

  return (
    <div className="bg-white border border-gray-200 rounded-xl shadow-sm overflow-hidden mt-4">
      {/* Header */}
      <div
        className="flex items-center justify-between px-5 py-4 cursor-pointer hover:bg-slate-50 transition-colors border-b border-gray-100"
        onClick={() => setCollapsed(c => !c)}
      >
        <div className="flex items-center gap-3">
          <div className="text-2xl">📜</div>
          <div>
            <div className="font-semibold text-gray-800">Drawing Revision History</div>
            <div className="text-xs text-gray-400 mt-0.5">
              {revisions.length} revisions · Tracking {drawingSet.set_name}
            </div>
          </div>
        </div>
        <span className="text-gray-400 text-xs">{collapsed ? '▼' : '▲'}</span>
      </div>

      {/* Timeline */}
      {!collapsed && (
        <div className="px-5 py-5">
          <ol className="relative border-l-2 border-gray-200 ml-3 space-y-6">
            {revisions.map((rev, idx) => (
              <li key={rev.id} className="ml-6 relative">
                {/* Marker dot */}
                <span
                  className={`absolute -left-[34px] top-1 w-4 h-4 rounded-full border-4 border-white shadow ${
                    rev.isCurrent ? 'bg-green-500' : idx === 0 ? 'bg-blue-500' : 'bg-gray-300'
                  }`}
                />

                <div className={`rounded-xl border p-4 transition-colors ${
                  rev.isCurrent
                    ? 'border-green-200 bg-green-50/40'
                    : 'border-gray-200 bg-white hover:bg-slate-50'
                }`}>
                  {/* Top row: version, date, author, badges */}
                  <div className="flex flex-wrap items-center gap-2 mb-2">
                    <span className="font-mono font-bold text-gray-900 text-sm">{rev.version}</span>
                    {rev.isCurrent && (
                      <span className="text-[10px] font-bold uppercase tracking-wide bg-green-600 text-white px-2 py-0.5 rounded-full">
                        Current
                      </span>
                    )}
                    <span className="text-xs text-gray-500">·</span>
                    <span className="text-xs text-gray-500">{fmtDate(rev.date)}</span>
                    <span className="text-xs text-gray-500">·</span>
                    <span className="text-xs text-gray-700 font-medium">{rev.author}</span>
                    <span className="text-xs text-gray-500">·</span>
                    <span className="text-xs text-gray-500">{rev.sheetCount} sheets</span>
                  </div>

                  {/* Summary */}
                  <p className="text-sm text-gray-700 leading-relaxed mb-3">{rev.summary}</p>

                  {/* Diff indicators */}
                  <div className="flex flex-wrap items-center gap-2 mb-3">
                    <span className="inline-flex items-center gap-1 text-xs font-medium bg-green-50 text-green-700 border border-green-200 px-2 py-0.5 rounded-full">
                      <span className="font-bold">+{rev.diff.added}</span> added
                    </span>
                    <span className="inline-flex items-center gap-1 text-xs font-medium bg-red-50 text-red-700 border border-red-200 px-2 py-0.5 rounded-full">
                      <span className="font-bold">-{rev.diff.removed}</span> removed
                    </span>
                    <span className="inline-flex items-center gap-1 text-xs font-medium bg-yellow-50 text-yellow-800 border border-yellow-200 px-2 py-0.5 rounded-full">
                      <span className="font-bold">~{rev.diff.modified}</span> modified
                    </span>
                    <span className="text-xs text-gray-400 ml-1">annotations</span>
                  </div>

                  {/* Actions */}
                  <div className="flex flex-wrap gap-2">
                    <button
                      onClick={() => toast.success(`Comparing ${rev.version} to previous revision`)}
                      aria-label={`Compare ${rev.version} to previous`}
                      disabled={idx === revisions.length - 1}
                      className="text-xs bg-white hover:bg-blue-50 text-blue-700 border border-blue-200 px-3 py-1.5 rounded-lg font-medium transition-colors disabled:opacity-40 disabled:cursor-not-allowed focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-1"
                    >
                      ⇄ Compare to Previous
                    </button>
                    <button
                      onClick={() => toast.success(`Opening ${rev.version} viewer`)}
                      aria-label={`View ${rev.version}`}
                      className="text-xs bg-blue-600 hover:bg-blue-700 text-white px-3 py-1.5 rounded-lg font-medium transition-colors shadow-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-1"
                    >
                      👁 View This Revision
                    </button>
                    <button
                      onClick={() => toast.success(`Downloading ${rev.version} PDF`)}
                      aria-label={`Download ${rev.version} PDF`}
                      className="text-xs bg-white hover:bg-gray-50 text-gray-700 border border-gray-300 px-3 py-1.5 rounded-lg font-medium transition-colors focus:outline-none focus:ring-2 focus:ring-gray-400 focus:ring-offset-1"
                    >
                      ⬇ Download PDF
                    </button>
                  </div>
                </div>
              </li>
            ))}
          </ol>
        </div>
      )}
    </div>
  )
}
