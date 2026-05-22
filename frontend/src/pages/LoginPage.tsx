import { useState } from 'react'
import { useNavigate, Link } from 'react-router-dom'
import { AlertCircle, FileSearch, Mic, Sparkles } from 'lucide-react'
import { useAuthStore } from '../store/authStore'
import { Button, Card, Spinner } from '../components/ui'

export default function LoginPage() {
  const { login } = useAuthStore()
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const submit = async (e: React.FormEvent, demoEmail?: string, demoPassword?: string) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      await login(demoEmail ?? email, demoPassword ?? password)
      navigate('/')
    } catch {
      setError('Invalid email or password')
    } finally {
      setLoading(false)
    }
  }

  const tryDemo = async (e: React.MouseEvent) => {
    const demoEmail = 'admin@drawmark.test'
    const demoPassword = 'password123'
    setEmail(demoEmail)
    setPassword(demoPassword)
    await submit(e as unknown as React.FormEvent, demoEmail, demoPassword)
  }

  return (
    <div className="min-h-screen flex bg-paper-50">
      {/* LEFT pane — desktop only */}
      <aside className="hidden lg:flex lg:flex-1 relative overflow-hidden bg-ink-gradient text-white">
        <div className="absolute -top-20 -left-20 w-96 h-96 rounded-full bg-ai-gradient blur-3xl opacity-30 animate-floatY" />
        <div
          className="absolute bottom-10 right-10 w-80 h-80 rounded-full bg-ai-gradient blur-3xl opacity-25 animate-floatY"
          style={{ animationDelay: '2s' }}
        />
        <div
          className="absolute top-1/3 left-1/2 w-64 h-64 rounded-full bg-brand-500 blur-3xl opacity-20 animate-floatY"
          style={{ animationDelay: '4s' }}
        />

        <div className="relative z-10 flex flex-col justify-center px-14 max-w-2xl">
          <div className="flex items-center gap-2 mb-10">
            <span className="font-display font-bold text-2xl tracking-tight">DrawMark</span>
            <span className="bg-ai-gradient text-white px-2 py-0.5 rounded-md text-xs font-semibold">
              AI
            </span>
          </div>

          <h1 className="font-display text-4xl font-bold leading-tight">
            Permit reviews,<br />
            <span className="bg-gradient-to-r from-brand-400 to-cyan-300 bg-clip-text text-transparent">
              10x faster.
            </span>
          </h1>
          <p className="text-white/70 mt-4 text-base max-w-md leading-relaxed">
            AI-assisted IBC, ADA, NFPA, and ASHRAE compliance review with voice annotations.
          </p>

          <ul className="mt-10 space-y-4">
            {[
              { Icon: FileSearch, label: 'Automated code-section cross-reference' },
              { Icon: Mic, label: 'Whisper voice annotations from site walks' },
              { Icon: Sparkles, label: 'AI-generated compliance summaries & permit conditions' },
            ].map(({ Icon, label }) => (
              <li key={label} className="flex items-center gap-3 text-white/80">
                <span className="w-8 h-8 rounded-lg bg-white/10 backdrop-blur flex items-center justify-center text-brand-400">
                  <Icon size={16} />
                </span>
                <span className="text-sm">{label}</span>
              </li>
            ))}
          </ul>

          <div className="mt-14 text-xs text-white/40 border-t border-white/10 pt-4">
            Built on IBC 2021 · ADA 2010 · NFPA · ASHRAE 90.1
          </div>
        </div>
      </aside>

      {/* RIGHT pane — login form */}
      <main className="flex-1 lg:flex-none lg:w-[480px] flex items-center justify-center p-6">
        <div className="w-full max-w-md">
          <div className="lg:hidden flex items-center gap-2 mb-6 justify-center">
            <span className="font-display font-bold text-xl text-ink-900">DrawMark</span>
            <span className="bg-ai-gradient text-white px-2 py-0.5 rounded-md text-xs font-semibold">
              AI
            </span>
          </div>

          <Card elevation="raised" className="p-8">
            <div className="mb-6">
              <h2 className="font-display text-2xl font-bold text-ink-900">Welcome back</h2>
              <p className="text-sm text-ink-600 mt-1">Sign in to continue your reviews</p>
            </div>

            <form onSubmit={(e) => submit(e)} className="space-y-4">
              <div>
                <label className="block text-xs font-medium text-ink-700 mb-1.5">Email</label>
                <input
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                  autoComplete="email"
                  placeholder="you@company.com"
                  className="w-full h-10 px-3 rounded-lg border border-paper-200 bg-white text-sm text-ink-900 placeholder:text-ink-600/60 focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-transparent"
                />
              </div>

              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <label className="text-xs font-medium text-ink-700">Password</label>
                  <Link
                    to="/forgot-password"
                    className="text-xs text-brand-600 hover:text-brand-700 font-medium"
                  >
                    Forgot password?
                  </Link>
                </div>
                <input
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                  autoComplete="current-password"
                  placeholder="••••••••"
                  className="w-full h-10 px-3 rounded-lg border border-paper-200 bg-white text-sm text-ink-900 placeholder:text-ink-600/60 focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-transparent"
                />
              </div>

              {error && (
                <div
                  role="alert"
                  aria-live="polite"
                  className="flex items-center gap-2 text-sm text-red-700 bg-red-50 border border-red-200 rounded-lg px-3 py-2"
                >
                  <AlertCircle size={14} aria-hidden="true" />
                  {error}
                </div>
              )}

              <Button type="submit" variant="primary" size="lg" loading={loading} className="w-full mt-2">
                {loading ? (
                  <>
                    <Spinner size={14} className="text-white" />
                    Signing in…
                  </>
                ) : (
                  'Sign In'
                )}
              </Button>

              <Button
                type="button"
                variant="ai"
                size="md"
                onClick={tryDemo}
                disabled={loading}
                className="w-full"
                leftIcon={<Sparkles size={14} />}
              >
                Try the demo
              </Button>
            </form>

            <p className="text-center text-sm text-ink-600 mt-6">
              Don't have an account?{' '}
              <Link to="/register" className="text-brand-600 hover:text-brand-700 font-medium">
                Create one
              </Link>
            </p>
          </Card>

          <p className="text-center text-xs text-ink-600 mt-6">© 2026 DrawMark AI · v1.0</p>
        </div>
      </main>
    </div>
  )
}
