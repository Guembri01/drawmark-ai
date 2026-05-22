import { HTMLAttributes } from 'react'
import clsx from 'clsx'

/**
 * Reusable shimmer skeleton. Pair with width/height utilities:
 *   <Skeleton className="h-4 w-24" />
 */
export function Skeleton({ className, ...rest }: HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      {...rest}
      className={clsx(
        'rounded-md bg-paper-100 animate-shimmer',
        className,
      )}
      style={{
        backgroundImage:
          'linear-gradient(90deg, #F1F5F9 0%, #E2E8F0 50%, #F1F5F9 100%)',
        backgroundSize: '1000px 100%',
        ...rest.style,
      }}
    />
  )
}

/** Stat-tile-shaped skeleton for the dashboard grid. */
export function SkeletonStatTile() {
  return (
    <div className="rounded-xl border border-paper-200 bg-white p-5 shadow-card">
      <div className="flex items-center justify-between mb-3">
        <Skeleton className="h-3 w-24" />
        <Skeleton className="h-9 w-9 rounded-lg" />
      </div>
      <Skeleton className="h-9 w-20 mb-2" />
      <Skeleton className="h-3 w-28" />
    </div>
  )
}

/** Generic skeleton row (replaces the legacy SkeletonRow). */
export function SkeletonRow() {
  return (
    <div className="flex items-center gap-4 py-3 border-b border-paper-100">
      <Skeleton className="h-4 w-1/4" />
      <Skeleton className="h-4 w-1/3" />
      <Skeleton className="h-4 w-1/5" />
      <Skeleton className="h-6 w-16 ml-auto rounded-full" />
    </div>
  )
}

export default Skeleton
