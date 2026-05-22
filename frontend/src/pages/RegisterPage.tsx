import { useState } from 'react'
import { useNavigate, Link } from 'react-router-dom'
import { AlertCircle, PenLine } from 'lucide-react'
import { useAuthStore } from '../store/authStore'
import client from '../api/client'

export default function RegisterPage() {
  const { login } = useAuthStore()
  const navigate = useNavigate()
  const [form, setForm] = useState({
    full_name: '',
    email: '',
    password: '',
    confirm_password: '',
    organization: '',
    role: 'plan_examiner',
  })
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    if (form.password !== form.confirm_password) {
      setError('Passwords do not match')
      return
    }
    if (form.password.length < 8) {
      setError('Password must be at least 8 characters')
      return
    }
    setLoading(true)
    try {
      await client.post('/auth/register', {
        full_name: form.full_name,
        email: form.email,
        password: form.password,
        organization: form.organization || undefined,
        role: form.role,
      })
      await login(form.email, form.password)
      navigate('/')
    } catch (err: unknown) {
      const axiosErr = err as { response?: { data?: { detail?: string } } }
      setError(axiosErr?.response?.data?.detail ?? 'Registration failed. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  const inputClass = "w-full px-4 py-2.5 bg-white/10 border border-white/20 rounded-xl text-white placeholder-white/30 text-sm focus:outline-none focus:ring-2 focus:ring-blue-400 focus:border-transparent transition-all"
  const labelClass = "block text-xs font-medium text-white/70 mb-1.5 uppercase tracking-wide"

  return (
    <div
      className="min-h-screen flex items-center justify-center relative overflow-hidden py-8"
      style={{ background: 'linear-gradient(135deg, #0f172a 0%, #1e1b4b 50%, #0c1a2e 100%)' }}
    >
      <div className="absolute top-16 left-16 w-80 h-80 bg-blue-600/20 rounded-full blur-3xl animate-pulse pointer-events-none" />
      <div className="absolute bottom-16 right-16 w-96 h-96 bg-violet-600/15 rounded-full blur-3xl animate-pulse pointer-events-none" style={{ animationDelay: '1.5s' }} />
      <div className="absolute top-1/2 left-1/3 w-64 h-64 bg-cyan-500/10 rounded-full blur-3xl animate-pulse pointer-events-none" style={{ animationDelay: '3s' }} />

      <div className="relative z-10 w-full max-w-md mx-4">
        <div className="bg-white/10 backdrop-blur-md border border-white/20 rounded-2xl p-8 shadow-2xl">
          <div className="flex flex-col items-center mb-8">
            <div className="w-14 h-14 rounded-2xl bg-blue-500/30 border border-blue-400/40 flex items-center justify-center mb-4 shadow-lg">
              <PenLine size={28} className="text-blue-300" />
            </div>
            <h1 className="text-2xl font-bold text-white tracking-tight">Create Account</h1>
            <p className="text-sm text-white/60 mt-1">DrawMark AI — Permit Compliance Platform</p>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className={labelClass}>
                Full Name <span className="text-red-400">*</span>
              </label>
              <input
                type="text"
                value={form.full_name}
                onChange={e => setForm({ ...form, full_name: e.target.value })}
                required
                autoFocus
                className={inputClass}
                placeholder="Jane Smith"
              />
            </div>

            <div>
              <label className={labelClass}>
                Email <span className="text-red-400">*</span>
              </label>
              <input
                type="email"
                value={form.email}
                onChange={e => setForm({ ...form, email: e.target.value })}
                required
                className={inputClass}
                placeholder="you@organization.com"
              />
            </div>

            <div>
              <label className={labelClass}>Organization</label>
              <input
                type="text"
                value={form.organization}
                onChange={e => setForm({ ...form, organization: e.target.value })}
                className={inputClass}
                placeholder="City Planning Department"
              />
            </div>

            <div>
              <label className={labelClass}>Role</label>
              <select
                value={form.role}
                onChange={e => setForm({ ...form, role: e.target.value })}
                className="w-full px-4 py-2.5 bg-white/10 border border-white/20 rounded-xl text-white text-sm focus:outline-none focus:ring-2 focus:ring-blue-400 focus:border-transparent transition-all"
              >
                <option value="plan_examiner" className="text-gray-900">Plan Examiner</option>
                <option value="architect" className="text-gray-900">Architect</option>
                <option value="engineer" className="text-gray-900">Engineer</option>
                <option value="admin" className="text-gray-900">Administrator</option>
              </select>
            </div>

            <div>
              <label className={labelClass}>
                Password <span className="text-red-400">*</span>
              </label>
              <input
                type="password"
                value={form.password}
                onChange={e => setForm({ ...form, password: e.target.value })}
                required
                className={inputClass}
                placeholder="Min. 8 characters"
              />
            </div>

            <div>
              <label className={labelClass}>
                Confirm Password <span className="text-red-400">*</span>
              </label>
              <input
                type="password"
                value={form.confirm_password}
                onChange={e => setForm({ ...form, confirm_password: e.target.value })}
                required
                className={inputClass}
                placeholder="••••••••"
              />
            </div>

            {error && (
              <div role="alert" aria-live="polite" className="flex items-center gap-2 text-red-300 text-sm bg-red-500/10 border border-red-500/20 rounded-lg px-3 py-2">
                <AlertCircle size={14} aria-hidden="true" />
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 bg-blue-500 hover:bg-blue-400 disabled:opacity-50 text-white font-semibold rounded-xl transition-all duration-200 shadow-lg shadow-blue-500/25 focus:outline-none focus:ring-2 focus:ring-blue-400 focus:ring-offset-2 focus:ring-offset-transparent mt-2"
            >
              {loading ? 'Creating account…' : 'Create Account'}
            </button>
          </form>

          <p className="text-center text-sm text-white/50 mt-5">
            Already have an account?{' '}
            <Link to="/login" className="text-blue-300 hover:text-blue-200 font-medium focus:outline-none focus:ring-2 focus:ring-blue-400 rounded">
              Sign in
            </Link>
          </p>

          <p className="text-center text-xs text-white/30 mt-4">
            DrawMark AI — IBC · ADA · NFPA · ASHRAE
          </p>
        </div>
      </div>
    </div>
  )
}
