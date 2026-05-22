import React, { useEffect, useState } from 'react'
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell,
  PieChart, Pie, Legend, LabelList, CartesianGrid, Label,
} from 'recharts'
import { BarChart3, PenLine, Clock, AlertCircle, CheckCircle } from 'lucide-react'
import client from '../api/client'

const BRAND_COLORS = ['#3b82f6', '#6366f1', '#8b5cf6', '#06b6d4', '#10b981', '#f59e0b', '#ef4444']

const ChartTooltip = ({ active, payload, label }: { active?: boolean; payload?: Array<{ color: string; name: string; value: number | string }>; label?: string }) => {
  if (!active || !payload?.length) return null
  return (
    <div className="bg-white border border-gray-200 rounded-lg shadow-lg p-3 text-sm">
      <p className="font-semibold text-gray-700 mb-1">{label}</p>
      {payload.map((p, i) => (
        <p key={i} style={{ color: p.color }} className="text-xs">
          {p.name}: <span className="font-medium">{typeof p.value === 'number' ? p.value.toLocaleString() : p.value}</span>
        </p>
      ))}
    </div>
  )
}

interface DashboardAnalytics {
  total_projects: number
  approved_rate: number
  avg_review_days: number
  open_deficiencies: number
  by_status: Record<string, number>
  by_building_type: Record<string, number>
  by_occupancy: Record<string, number>
  compliance_pass_rates_by_code: Record<string, number>
}

const STATUS_COLORS: Record<string, string> = {
  submitted: '#3b82f6',
  under_review: '#f59e0b',
  corrections_required: '#f97316',
  approved: '#16a34a',
  approved_with_conditions: '#22c55e',
  denied: '#dc2626',
  expired: '#9ca3af',
}

const PIE_COLORS = BRAND_COLORS

const BAR_COLORS = BRAND_COLORS

function fmtLabel(value: string): string {
  if (!value) return ''
  return value.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())
}

function KpiCard({ label, value, sub, Icon, color = 'text-gray-800', bg = 'bg-white' }: {
  label: string; value: string | number; sub?: string; Icon?: React.ElementType; color?: string; bg?: string
}) {
  return (
    <div className={`${bg} border border-gray-200 rounded-xl p-5 shadow-sm transition-all duration-200 hover:-translate-y-0.5 hover:shadow-md`}>
      <div className="flex items-center justify-between mb-2">
        <p className="text-gray-500 text-sm">{label}</p>
        {Icon && <Icon size={20} className={color} />}
      </div>
      <p className={`text-3xl font-bold ${color}`}>{value}</p>
      {sub && <p className="text-xs text-gray-500 mt-1">{sub}</p>}
    </div>
  )
}

export default function AnalyticsPage() {
  const [data, setData] = useState<DashboardAnalytics | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    client.get('/analytics/dashboard')
      .then(r => { setData(r.data); setLoading(false) })
      .catch(() => setLoading(false))
  }, [])

  if (loading) return <div className="p-8 text-gray-400 animate-pulse">Loading analytics…</div>
  if (!data) return <div className="p-8 text-red-500">Failed to load analytics</div>

  const statusData = Object.entries(data.by_status).map(([name, value]) => ({ name, value }))
  const typeData = Object.entries(data.by_building_type).map(([name, value]) => ({ name, value }))
  const occupancyData = Object.entries(data.by_occupancy).map(([name, value]) => ({ name, value }))
  const codeData = Object.entries(data.compliance_pass_rates_by_code).map(([name, value]) => ({
    name, value: Math.round(value)
  }))

  return (
    <div className="p-6 space-y-6">
      <div className="flex items-center gap-2">
        <BarChart3 size={24} className="text-purple-600" />
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Analytics</h1>
          <p className="text-gray-500 text-sm">Permit review performance overview</p>
        </div>
      </div>

      {/* KPIs */}
      <div className="grid grid-cols-4 gap-4">
        <KpiCard
          label="Total Drawings"
          value={data.total_projects}
          Icon={PenLine}
          bg="bg-blue-50"
          color="text-blue-700"
        />
        <KpiCard
          label="Pending Review"
          value={`${data.approved_rate}%`}
          Icon={Clock}
          bg="bg-green-50"
          color={data.approved_rate >= 60 ? 'text-green-700' : 'text-orange-600'}
        />
        <KpiCard
          label="Approved"
          value={data.avg_review_days}
          sub="submitted to completed"
          Icon={CheckCircle}
          bg="bg-indigo-50"
          color="text-indigo-700"
        />
        <KpiCard
          label="Issues Found"
          value={data.open_deficiencies}
          Icon={AlertCircle}
          bg="bg-red-50"
          color={data.open_deficiencies > 10 ? 'text-red-700' : 'text-gray-700'}
        />
      </div>

      {/* Charts Row 1 */}
      <div className="grid grid-cols-2 gap-5">
        {/* Status Pie */}
        <div className="bg-white border border-gray-200 rounded-xl p-5 shadow-sm">
          <h3 className="font-semibold text-gray-800 mb-1">Projects by Status</h3>
          <p className="text-xs text-gray-500 mb-4">Distribution of permit review statuses</p>
          {statusData.length === 0 ? (
            <div className="h-48 flex items-center justify-center text-gray-400 text-sm">No data yet</div>
          ) : (
            <ResponsiveContainer width="100%" height={240}>
              <PieChart>
                <Pie
                  data={statusData}
                  dataKey="value"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  outerRadius={85}
                  label={({ name, value }) => `${fmtLabel(String(name))}: ${value}`}
                  labelLine={false}
                >
                  {statusData.map((entry, i) => (
                    <Cell key={entry.name} fill={STATUS_COLORS[entry.name] || PIE_COLORS[i % PIE_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip content={<ChartTooltip />} formatter={(v, n) => [v, fmtLabel(String(n))]} />
                <Legend
                  wrapperStyle={{ fontSize: 11 }}
                  formatter={(v) => fmtLabel(String(v))}
                />
              </PieChart>
            </ResponsiveContainer>
          )}
        </div>

        {/* Building Type Bar */}
        <div className="bg-white border border-gray-200 rounded-xl p-5 shadow-sm">
          <h3 className="font-semibold text-gray-800 mb-1">Projects by Building Type</h3>
          <p className="text-xs text-gray-500 mb-4">Count of permit applications per building category</p>
          {typeData.length === 0 ? (
            <div className="h-48 flex items-center justify-center text-gray-400 text-sm">No data yet</div>
          ) : (
            <ResponsiveContainer width="100%" height={240}>
              <BarChart data={typeData} layout="vertical" barCategoryGap="20%">
                <CartesianGrid horizontal={false} stroke="#f3f4f6" />
                <XAxis type="number" tick={{ fill: '#9ca3af', fontSize: 11 }} allowDecimals={false}>
                  <Label value="Projects" offset={-4} position="insideBottom" style={{ fill: '#9ca3af', fontSize: 11 }} />
                </XAxis>
                <YAxis dataKey="name" type="category" tick={{ fill: '#6b7280', fontSize: 11 }} width={110} tickFormatter={(v) => fmtLabel(String(v))} />
                <Tooltip content={<ChartTooltip />} labelFormatter={(l) => fmtLabel(String(l))} />
                <Bar dataKey="value" name="Projects" radius={[0, 4, 4, 0]}>
                  {typeData.map((_, i) => (
                    <Cell key={i} fill={BAR_COLORS[i % BAR_COLORS.length]} />
                  ))}
                  <LabelList dataKey="value" position="right" style={{ fontSize: 11, fill: '#6b7280' }} />
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>

      {/* Compliance Pass Rates */}
      {codeData.length > 0 && (
        <div className="bg-white border border-gray-200 rounded-xl p-5 shadow-sm">
          <h3 className="font-semibold text-gray-800 mb-1">Compliance Pass Rate by Code Standard</h3>
          <p className="text-xs text-gray-500 mb-4">Percentage of items passing IBC, ADA, NFPA, and ASHRAE checks</p>
          <ResponsiveContainer width="100%" height={200}>
            <BarChart data={codeData} barCategoryGap="30%">
              <CartesianGrid vertical={false} stroke="#f3f4f6" />
              <XAxis dataKey="name" tick={{ fill: '#6b7280', fontSize: 12 }}>
                <Label value="Code Standard" offset={-4} position="insideBottom" style={{ fill: '#9ca3af', fontSize: 11 }} />
              </XAxis>
              <YAxis tick={{ fill: '#9ca3af', fontSize: 12 }} domain={[0, 100]} unit="%">
                <Label value="Pass Rate (%)" angle={-90} position="insideLeft" style={{ fill: '#9ca3af', fontSize: 11 }} />
              </YAxis>
              <Tooltip
                content={<ChartTooltip />}
                formatter={(v: number) => [`${v}%`, 'Pass Rate']}
              />
              <Bar dataKey="value" name="Pass Rate" radius={[4, 4, 0, 0]}>
                {codeData.map((entry) => (
                  <Cell
                    key={entry.name}
                    fill={entry.value >= 80 ? '#16a34a' : entry.value >= 60 ? '#f59e0b' : '#dc2626'}
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
          <div className="flex gap-4 mt-3 text-xs text-gray-500">
            <span className="flex items-center gap-1"><span className="w-3 h-3 rounded-full bg-green-600 inline-block"></span> ≥80% Good</span>
            <span className="flex items-center gap-1"><span className="w-3 h-3 rounded-full bg-yellow-500 inline-block"></span> 60–79% Fair</span>
            <span className="flex items-center gap-1"><span className="w-3 h-3 rounded-full bg-red-600 inline-block"></span> &lt;60% Poor</span>
          </div>
        </div>
      )}

      {/* Occupancy Class */}
      {occupancyData.length > 0 && (
        <div className="bg-white border border-gray-200 rounded-xl p-5 shadow-sm">
          <h3 className="font-semibold text-gray-800 mb-1">Projects by Occupancy Class</h3>
          <p className="text-xs text-gray-500 mb-4">IBC occupancy classification breakdown</p>
          <ResponsiveContainer width="100%" height={180}>
            <BarChart data={occupancyData} barCategoryGap="25%">
              <CartesianGrid vertical={false} stroke="#f3f4f6" />
              <XAxis dataKey="name" tick={{ fill: '#6b7280', fontSize: 12 }}>
                <Label value="Occupancy Class" offset={-4} position="insideBottom" style={{ fill: '#9ca3af', fontSize: 11 }} />
              </XAxis>
              <YAxis tick={{ fill: '#9ca3af', fontSize: 12 }} allowDecimals={false}>
                <Label value="Projects" angle={-90} position="insideLeft" style={{ fill: '#9ca3af', fontSize: 11 }} />
              </YAxis>
              <Tooltip content={<ChartTooltip />} />
              <Bar dataKey="value" name="Projects" fill="#8b5cf6" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  )
}
