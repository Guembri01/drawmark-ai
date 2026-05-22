import { HTMLAttributes, forwardRef } from 'react'
import clsx from 'clsx'

export type CardElevation = 'flat' | 'raised'

interface CardProps extends HTMLAttributes<HTMLDivElement> {
  elevation?: CardElevation
  /** Adds the gradient AI side stripe (.ai-stripe). */
  aiStripe?: boolean
  /** Removes the default padding so the card can frame charts / tables. */
  noPadding?: boolean
}

export const Card = forwardRef<HTMLDivElement, CardProps>(function Card(
  { elevation = 'flat', aiStripe, noPadding, className, children, ...rest },
  ref,
) {
  return (
    <div
      ref={ref}
      className={clsx(
        'bg-white rounded-xl border border-paper-200 overflow-hidden',
        elevation === 'raised' ? 'shadow-pop' : 'shadow-card',
        aiStripe && 'ai-stripe',
        !noPadding && 'p-5',
        className,
      )}
      {...rest}
    >
      {children}
    </div>
  )
})

export default Card
