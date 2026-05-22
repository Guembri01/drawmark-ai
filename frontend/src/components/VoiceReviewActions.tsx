import { useState } from 'react'
import { Mic, FileDown, Sparkles } from 'lucide-react'
import client, { getErrorMessage } from '../lib/api'

interface Props {
  drawingId: number | string
}

interface CrossValidateResponse {
  status: 'completed' | 'no_annotation' | 'error'
  detail?: string
  code_domains?: Record<string, unknown>
  voice_severity?: string | number
  voice_only_findings?: unknown[]
  talking_points?: unknown[]
}

/**
 * Phase D — voice ↔ compliance review cross-validation + review-brief PDF download.
 * Sits beneath the existing VoiceAnnotation capture preview.
 */
export default function VoiceReviewActions({ drawingId }: Props) {
  const [running, setRunning] = useState(false)
  const [downloading, setDownloading] = useState(false)
  const [result, setResult] = useState<CrossValidateResponse | null>(null)

  const runCrossValidate = async () => {
    setRunning(true)
    setResult(null)
    try {
      const r = await client.post<CrossValidateResponse>(
        `/drawings/${drawingId}/voice-cross-validate`,
      )
      setResult(r.data)
    } catch (err: unknown) {
      setResult({
        status: 'error',
        detail: getErrorMessage(err, 'Cross-validation failed'),
      })
    } finally {
      setRunning(false)
    }
  }

  const downloadReviewBrief = async () => {
    setDownloading(true)
    try {
      const r = await client.get(`/drawings/${drawingId}/review-brief.pdf`, { responseType: 'blob' })
      const blob = new Blob([r.data], { type: 'application/pdf' })
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      const disp = (r.headers?.['content-disposition'] as string | undefined) || ''
      const m = disp.match(/filename="?([^";]+)"?/)
      link.download = m?.[1] ?? `drawmark-review-${drawingId}.pdf`
      document.body.appendChild(link)
      link.click()
      link.remove()
      URL.revokeObjectURL(url)
    } finally {
      setDownloading(false)
    }
  }

  return (
    <div className="mt-3 bg-white border border-paper-200 rounded-xl p-4">
      <div className="flex items-start justify-between gap-3 flex-wrap mb-2">
        <div>
          <div className="text-sm font-display font-semibold text-ink-900 flex items-center gap-2">
            <Mic size={14} className="text-brand-600" />
            Voice ↔ Compliance Review
          </div>
          <p className="text-xs text-ink-600 mt-0.5">
            Cross-validates the recorded annotation against IBC / ADA / NFPA / ASHRAE / OSHA compliance items.
          </p>
        </div>
        <div className="flex gap-2 flex-wrap">
          <button
            onClick={runCrossValidate}
            disabled={running}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-ai-gradient text-white text-xs font-medium rounded-lg shadow-sm disabled:opacity-60 hover:opacity-90 transition-opacity"
          >
            <Sparkles size={12} />
            {running ? 'Cross-validating…' : 'Cross-Validate'}
          </button>
          <button
            onClick={downloadReviewBrief}
            disabled={downloading}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-emerald-600 hover:bg-emerald-700 disabled:bg-paper-200 text-white text-xs font-medium rounded-lg shadow-sm"
          >
            <FileDown size={12} />
            {downloading ? 'Exporting…' : 'Review Brief PDF'}
          </button>
        </div>
      </div>
      {result?.status === 'error' && (
        <p className="text-xs text-red-600 mt-2">{result.detail}</p>
      )}
      {result?.status === 'no_annotation' && (
        <p className="text-xs text-ink-600 mt-2">No voice annotation on file for this drawing.</p>
      )}
      {result?.status === 'completed' && (
        <div className="mt-2 grid grid-cols-2 md:grid-cols-4 gap-2">
          <Stat label="Code domains" value={Object.keys(result.code_domains ?? {}).length} color="violet" />
          <Stat label="Voice severity" value={result.voice_severity ?? '—'} color="rose" />
          <Stat label="Voice-only findings" value={result.voice_only_findings?.length ?? 0} color="amber" />
          <Stat label="Talking points" value={result.talking_points?.length ?? 0} color="emerald" />
        </div>
      )}
    </div>
  )
}

function Stat({ label, value, color }: { label: string; value: string | number; color: string }) {
  const palette: Record<string, string> = {
    violet: 'bg-brand-50 border-brand-100 text-brand-700',
    rose: 'bg-rose-50 border-rose-200 text-rose-900',
    amber: 'bg-amber-50 border-amber-200 text-amber-900',
    emerald: 'bg-emerald-50 border-emerald-200 text-emerald-900',
  }
  return (
    <div className={`border rounded p-2 text-center ${palette[color] ?? 'bg-paper-50 border-paper-200 text-ink-800'}`}>
      <div className="font-bold text-sm">{value}</div>
      <div className="text-[10px] uppercase opacity-70">{label}</div>
    </div>
  )
}
