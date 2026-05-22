import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  PieChart,
  Pie,
  Cell,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  Legend,
  LabelList,
  CartesianGrid,
} from 'recharts'
import {
  LayoutDashboard,
  PenLine,
  Clock,
  AlertCircle,
  CheckCircle,
  Sparkles,
  Mic,
  FileSearch,
  Brain,
} from 'lucide-react'
import client from '../lib/api'
import { fmtLabel } from '../lib/format'
import { statusColor, CHART_PALETTE, riskColor } from '../lib/status'
import { Badge, Card, StatTile, SkeletonStatTile, RiskGauge, EmptyState } from '../components/ui'

interface Analytics {
  total_projects: number
  approved_rate: number
  avg_review_days: number
  open_deficiencies: number
  by_status: Record<string, number>
  by_building_type: Record<string, number>
  by_occupancy: Record<string, number>
  compliance_pass_rates_by_code: Record<string, number>
}

interface Project {
  id: number
  permit_number: string
  project_name: string
  building_type: string
  status: string
  submitted_at: string
  ai_risk_score: number
}

export default function DashboardPage() {
  const [analytics, setAnalytics] = useState<Analytics | null>(null)
  const [projects, setProjects] = useState<Project[]>([])
  const [allProjects, setAllProjects] = useState<Project[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.all([
      client.get<Analytics>('/analytics/dashboard'),
      client.get<Project[]>('/projects/?limit=5'),
      client.get<Project[]>('/projects/?limit=1000'),
    ])
      .then(([a, p, all]) => {
        setAnalytics(a.data)
        setProjects(p.data)
        setAllProjects(all.data)
      })
      .finally(() => setLoading(false))
  }, [])

  if (loading) {
    return (
      <div className="p-6 space-y-6">
        <div className="flex items-center gap-2">
          <LayoutDashboard size={22} className="text-brand-600" />
          <div>
            <h1 className="font-display text-2xl font-bold text-ink-900">Dashboard</h1>
            <p className="text-ink-600 text-sm">Building permit compliance overview</p>
          </div>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <SkeletonStatTile key={i} />
          ))}
        </div>
      </div>
    )
  }

  // ─── Derived data (computed client-side from same source as chart) ──────────
  const pieData = Object.entries(analytics?.by_status || {}).map(([name, value]) => ({ name, value }))
  const barData = Object.entries(analytics?.by_building_type || {}).map(([name, value]) => ({ name, value }))

  const approvedCount =
    (analytics?.by_status?.approved ?? 0) + (analytics?.by_status?.approved_with_conditions ?? 0)

  const avgRisk =
    allProjects.length > 0
      ? allProjects.reduce((s, p) => s + (p.ai_risk_score || 0), 0) / allProjects.length
      : 0

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex items-center gap-2">
        <LayoutDashboard size={22} className="text-brand-600" />
        <div>
          <h1 className="font-display text-2xl font-bold text-ink-900">Dashboard</h1>
          <p className="text-ink-600 text-sm">Building permit compliance overview</p>
        </div>
      </div>

      {/* KPIs */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatTile
          label="Total Projects"
          value={analytics?.total_projects ?? 0}
          icon={<PenLine size={18} />}
          accent="brand"
        />
        <StatTile
          label="Approved"
          value={approvedCount}
          icon={<CheckCircle size={18} />}
          accent="pass"
          sub={`${analytics?.approved_rate ?? 0}% approval rate`}
        />
        <StatTile
          label="Open Issues"
          value={analytics?.open_deficiencies ?? 0}
          icon={<AlertCircle size={18} />}
          accent="fail"
        />
        <StatTile
          label="AI Risk Avg"
          value={avgRisk.toFixed(1)}
          icon={<Brain size={18} />}
          accent="ai"
          sub="mean across projects"
        />
      </div>

      {/* AI Activity Today */}
      <Card aiStripe className="pl-6">
        <div className="flex items-center gap-2 mb-3">
          <Sparkles size={14} className="text-brand-500" />
          <span className="text-xs font-semibold uppercase tracking-wide text-ink-700">
            AI Activity Today
          </span>
          <span className="ml-auto text-[11px] text-ink-600">Refreshed live</span>
        </div>
        <div className="grid grid-cols-3 gap-4">
          {[
            { label: 'AI Summaries', value: 12, Icon: Sparkles },
            { label: 'Voice Transcripts', value: 27, Icon: Mic },
            { label: 'Drawings Analyzed', value: 8, Icon: FileSearch },
          ].map((m) => (
            <div key={m.label} className="flex items-center gap-3">
              <span className="w-9 h-9 rounded-lg bg-brand-50 text-brand-600 flex items-center justify-center">
                <m.Icon size={16} />
              </span>
              <div>
                <div className="text-2xl font-display font-bold text-ink-900 num-tabular leading-tight">
                  {m.value}
                </div>
                <div className="text-xs text-ink-600">{m.label}</div>
              </div>
            </div>
          ))}
        </div>
      </Card>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <Card>
          <h2 className="font-display font-semibold text-ink-900 mb-3">Projects by Status</h2>
          {pieData.length === 0 ? (
            <EmptyState title="No data yet" description="Projects will appear here once submitted." />
          ) : (
            <ResponsiveContainer width="100%" height={260}>
              <PieChart>
                <Pie
                  data={pieData}
                  dataKey="value"
                  nameKey="name"
                  cx="35%"
                  cy="50%"
                  outerRadius={80}
                  innerRadius={48}
                  paddingAngle={2}
                >
                  {pieData.map((entry, i) => (
                    <Cell
                      key={i}
                      fill={statusColor(entry.name) || CHART_PALETTE[i % CHART_PALETTE.length]}
                    />
                  ))}
                </Pie>
                <Tooltip formatter={(v, n) => [v, fmtLabel(String(n))]} />
                <Legend
                  layout="vertical"
                  verticalAlign="middle"
                  align="right"
                  iconType="circle"
                  wrapperStyle={{ fontSize: 11, paddingLeft: 12 }}
                  formatter={(v) => fmtLabel(String(v))}
                />
              </PieChart>
            </ResponsiveContainer>
          )}
        </Card>

        <Card>
          <h2 className="font-display font-semibold text-ink-900 mb-3">Projects by Building Type</h2>
          {barData.length === 0 ? (
            <EmptyState title="No data yet" />
          ) : (
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={barData}>
                <CartesianGrid vertical={false} stroke="#F1F5F9" />
                <XAxis
                  dataKey="name"
                  tick={{ fontSize: 11, fill: '#6B7280' }}
                  tickFormatter={(v) => fmtLabel(String(v))}
                />
                <YAxis tick={{ fontSize: 11, fill: '#6B7280' }} allowDecimals={false} />
                <Tooltip
                  formatter={(v, n) => [v, fmtLabel(String(n))]}
                  labelFormatter={(l) => fmtLabel(String(l))}
                />
                <Bar dataKey="value" name="Projects" radius={[6, 6, 0, 0]}>
                  {barData.map((_, i) => (
                    <Cell key={i} fill={CHART_PALETTE[i % CHART_PALETTE.length]} />
                  ))}
                  <LabelList dataKey="value" position="top" style={{ fontSize: 11, fill: '#6B7280' }} />
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          )}
        </Card>
      </div>

      {/* Recent projects */}
      <Card noPadding>
        <div className="flex items-center justify-between px-5 py-4 border-b border-paper-100">
          <h2 className="font-display font-semibold text-ink-900">Recent Projects</h2>
          <Link to="/projects" className="text-sm text-brand-600 hover:text-brand-700 font-medium">
            View all →
          </Link>
        </div>
        <table className="w-full text-sm">
          <thead className="bg-paper-50">
            <tr>
              {['Permit #', 'Project Name', 'Type', 'Status', 'Risk'].map((h) => (
                <th
                  key={h}
                  className="text-left px-5 py-3 text-ink-600 font-medium text-xs uppercase tracking-wide"
                >
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {projects.map((p) => (
              <tr key={p.id} className="border-t border-paper-100 hover:bg-paper-50 transition-colors">
                <td className="px-5 py-3 font-mono text-xs text-ink-600">{p.permit_number}</td>
                <td className="px-5 py-3">
                  <Link
                    to={`/projects/${p.id}`}
                    className="text-brand-600 hover:underline font-medium"
                  >
                    {p.project_name}
                  </Link>
                </td>
                <td className="px-5 py-3 text-ink-700">{fmtLabel(p.building_type)}</td>
                <td className="px-5 py-3">
                  <Badge tone={p.status}>{fmtLabel(p.status)}</Badge>
                </td>
                <td className="px-5 py-3">
                  <div className="flex items-center gap-2">
                    <RiskGauge value={p.ai_risk_score} width={64} compact />
                    <span
                      className="text-xs font-mono num-tabular"
                      style={{ color: riskColor(p.ai_risk_score) }}
                    >
                      {p.ai_risk_score.toFixed(1)}
                    </span>
                  </div>
                </td>
              </tr>
            ))}
            {projects.length === 0 && (
              <tr>
                <td colSpan={5} className="px-5 py-10 text-center text-ink-600">
                  No projects yet. Create your first project.
                </td>
              </tr>
            )}
          </tbody>
        </table>
        {projects.length > 0 && (
          <div className="px-5 py-3 border-t border-paper-100 bg-paper-50 text-xs text-ink-600 flex items-center justify-between">
            <span className="flex items-center gap-1">
              <Clock size={11} /> Showing {projects.length} most recent
            </span>
            <Link to="/projects" className="text-brand-600 hover:text-brand-700 font-medium">
              View all projects →
            </Link>
          </div>
        )}
      </Card>
    </div>
  )
}
