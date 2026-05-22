import { Component, ErrorInfo, ReactNode } from 'react'
import { AlertTriangle, RotateCw } from 'lucide-react'

interface Props {
  children: ReactNode
  fallback?: ReactNode
}

interface State {
  error: Error | null
}

export class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null }

  static getDerivedStateFromError(error: Error): State {
    return { error }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    if (import.meta.env.DEV) {
      // eslint-disable-next-line no-console
      console.warn('[ErrorBoundary]', error, info)
    }
  }

  handleReload = () => {
    this.setState({ error: null })
    // Full reload to recover from any global state corruption.
    window.location.reload()
  }

  render() {
    if (this.state.error) {
      if (this.props.fallback) return this.props.fallback
      return (
        <div className="min-h-[60vh] flex items-center justify-center p-6">
          <div className="bg-white border border-paper-200 rounded-xl shadow-pop p-8 max-w-md w-full text-center">
            <div className="mx-auto w-12 h-12 rounded-xl bg-red-50 text-red-600 flex items-center justify-center mb-3">
              <AlertTriangle size={22} />
            </div>
            <h2 className="text-lg font-display font-bold text-ink-900">Something went wrong</h2>
            <p className="text-sm text-ink-600 mt-1 mb-5">
              An unexpected error stopped this view from rendering. Reload to try again.
            </p>
            <button
              onClick={this.handleReload}
              className="inline-flex items-center gap-2 px-4 h-9 rounded-lg bg-brand-600 hover:bg-brand-700 text-white text-sm font-medium shadow-sm"
            >
              <RotateCw size={14} /> Reload
            </button>
          </div>
        </div>
      )
    }
    return this.props.children
  }
}

export default ErrorBoundary
