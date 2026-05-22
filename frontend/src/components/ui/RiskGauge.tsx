import { useEffect, useRef, useState } from 'react'
import { riskColor } from '../../lib/status'

interface RiskGaugeProps {
  value: number
  label?: string
  width?: number
  /** Render in compact mode (smaller text, no label). */
  compact?: boolean
}

/**
 * Animated 0-100 semicircular gauge.
 * - Color stops: green → amber → red driven by `riskColor`.
 * - Animates with requestAnimationFrame, no external dep.
 */
export function RiskGauge({ value, label, width = 180, compact = false }: RiskGaugeProps) {
  const [shown, setShown] = useState(0)
  const rafRef = useRef<number | null>(null)
  const target = Math.max(0, Math.min(100, value || 0))

  useEffect(() => {
    const start = performance.now()
    const duration = 700
    const from = shown
    const delta = target - from

    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / duration)
      // ease-out cubic
      const eased = 1 - Math.pow(1 - t, 3)
      setShown(from + delta * eased)
      if (t < 1) rafRef.current = requestAnimationFrame(tick)
    }

    rafRef.current = requestAnimationFrame(tick)
    return () => {
      if (rafRef.current !== null) cancelAnimationFrame(rafRef.current)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [target])

  const height = width / 2 + 12
  const cx = width / 2
  const cy = width / 2
  const r = width / 2 - 12
  const startAngle = Math.PI // 180°
  const endAngle = 2 * Math.PI // 360° (top)
  // angle interpolation: 0% → startAngle, 100% → endAngle
  const valueAngle = startAngle + (endAngle - startAngle) * (shown / 100)
  const stroke = 12

  const arcPath = (a0: number, a1: number) => {
    const x0 = cx + r * Math.cos(a0)
    const y0 = cy + r * Math.sin(a0)
    const x1 = cx + r * Math.cos(a1)
    const y1 = cy + r * Math.sin(a1)
    const large = a1 - a0 > Math.PI ? 1 : 0
    return `M ${x0} ${y0} A ${r} ${r} 0 ${large} 1 ${x1} ${y1}`
  }

  const color = riskColor(shown)
  const valueText = shown.toFixed(compact ? 0 : 1)

  return (
    <div className="inline-flex flex-col items-center" style={{ width }}>
      <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`}>
        <defs>
          <linearGradient id="rg-track" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stopColor="#16A34A" stopOpacity="0.15" />
            <stop offset="50%" stopColor="#F59E0B" stopOpacity="0.15" />
            <stop offset="100%" stopColor="#DC2626" stopOpacity="0.15" />
          </linearGradient>
        </defs>
        {/* track */}
        <path
          d={arcPath(startAngle, endAngle)}
          stroke="url(#rg-track)"
          strokeWidth={stroke}
          fill="none"
          strokeLinecap="round"
        />
        {/* value arc */}
        {shown > 0 && (
          <path
            d={arcPath(startAngle, valueAngle)}
            stroke={color}
            strokeWidth={stroke}
            fill="none"
            strokeLinecap="round"
          />
        )}
        {/* center value */}
        <text
          x={cx}
          y={cy - 4}
          textAnchor="middle"
          className="font-display num-tabular"
          style={{ fontSize: compact ? width / 4.5 : width / 5, fontWeight: 700, fill: color }}
        >
          {valueText}
        </text>
        {!compact && (
          <text
            x={cx}
            y={cy + 14}
            textAnchor="middle"
            style={{ fontSize: 10, fill: '#6B7280' }}
          >
            / 100
          </text>
        )}
      </svg>
      {label && <div className="text-xs text-ink-600 mt-1">{label}</div>}
    </div>
  )
}

export default RiskGauge
