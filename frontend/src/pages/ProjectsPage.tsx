import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { FolderOpen, Plus } from 'lucide-react'
import toast from 'react-hot-toast'
import client from '../api/client'

interface Project {
  id: number
  permit_number: string
  project_name: string
  building_type: string
  stories: number
  total_area_sqft: number
  status: string
  ai_risk_score: number
  ai_complexity: string
  submitted_at: string
  applicant_name: string
}

const STATUS_STYLES: Record<string, string> = {
  submitted: 'bg-blue-100 text-blue-700',
  under_review: 'bg-yellow-100 text-yellow-800',
  corrections_required: 'bg-orange-100 text-orange-700',
  approved: 'bg-green-100 text-green-700',
  approved_with_conditions: 'bg-emerald-100 text-emerald-700',
  denied: 'bg-red-100 text-red-700',
  expired: 'bg-gray-100 text-gray-500',
}

const riskStyle = (score: number) => {
  if (score >= 70) return 'bg-red-100 text-red-700'
  if (score >= 40) return 'bg-orange-100 text-orange-700'
  return 'bg-green-100 text-green-700'
}

function fmtLabel(value: string): string {
  if (!value) return ''
  return value.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())
}

const BUILDING_TYPES = ['commercial', 'residential', 'industrial', 'institutional', 'assembly', 'mixed_use']

interface NewProjectForm {
  project_name: string
  address: string
  city: string
  state: string
  zip_code: string
  building_type: string
  occupancy_class: string
  construction_type: string
  total_area_sqft: string
  stories: string
  occupant_load: string
  sprinklered: boolean
  applicant_name: string
  architect_of_record: string
}

const emptyForm: NewProjectForm = {
  project_name: '',
  address: '',
  city: '',
  state: '',
  zip_code: '',
  building_type: 'commercial',
  occupancy_class: 'B',
  construction_type: 'IIA',
  total_area_sqft: '',
  stories: '1',
  occupant_load: '',
  sprinklered: false,
  applicant_name: '',
  architect_of_record: '',
}

export default function ProjectsPage() {
  const [projects, setProjects] = useState<Project[]>([])
  const [loading, setLoading] = useState(true)
  const [showModal, setShowModal] = useState(false)
  const [form, setForm] = useState<NewProjectForm>(emptyForm)
  const [submitting, setSubmitting] = useState(false)
  const [filterStatus, setFilterStatus] = useState('')
  const [filterType, setFilterType] = useState('')
  const [search, setSearch] = useState('')

  const fetchProjects = async () => {
    setLoading(true)
    const params: Record<string, string> = {}
    if (filterStatus) params.status = filterStatus
    if (filterType) params.building_type = filterType
    if (search) params.search = search
    const resp = await client.get('/projects/', { params })
    setProjects(resp.data)
    setLoading(false)
  }

  useEffect(() => { fetchProjects() }, [filterStatus, filterType, search])

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault()
    setSubmitting(true)
    try {
      await client.post('/projects/', {
        ...form,
        total_area_sqft: parseFloat(form.total_area_sqft) || 0,
        stories: parseInt(form.stories) || 1,
        occupant_load: parseInt(form.occupant_load) || 0,
      })
      setShowModal(false)
      setForm(emptyForm)
      toast.success('Project created')
      fetchProjects()
    } catch {
      toast.error('Something went wrong. Please try again.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="p-6">
      {/* Header */}
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center gap-2">
          <FolderOpen size={24} className="text-blue-600" />
          <div>
            <h1 className="text-2xl font-bold text-gray-900">Projects</h1>
            <p className="text-gray-500 text-sm">Manage building permit applications</p>
          </div>
        </div>
        <button
          onClick={() => setShowModal(true)}
          aria-label="Create new project"
          className="bg-blue-700 hover:bg-blue-800 text-white px-4 py-2 rounded-lg text-sm font-medium shadow-sm transition-colors duration-150 flex items-center gap-1.5 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-1"
        >
          <Plus size={16} /> New Project
        </button>
      </div>

      {/* Filters */}
      <div className="flex gap-3 mb-5">
        <input
          type="text"
          placeholder="Search projects…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="flex-1 border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 bg-white"
        />
        <select
          value={filterStatus}
          onChange={(e) => setFilterStatus(e.target.value)}
          className="border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 bg-white"
        >
          <option value="">All Statuses</option>
          <option value="submitted">Submitted</option>
          <option value="under_review">Under Review</option>
          <option value="corrections_required">Corrections Required</option>
          <option value="approved">Approved</option>
          <option value="denied">Denied</option>
        </select>
        <select
          value={filterType}
          onChange={(e) => setFilterType(e.target.value)}
          className="border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 bg-white"
        >
          <option value="">All Types</option>
          {BUILDING_TYPES.map((t) => (
            <option key={t} value={t}>{t.charAt(0).toUpperCase() + t.slice(1).replace(/_/g, ' ')}</option>
          ))}
        </select>
      </div>

      {/* Table */}
      <div className="bg-white rounded-xl border border-gray-200 overflow-hidden shadow-sm">
        <table className="w-full text-sm">
          <thead className="bg-slate-50 border-b border-gray-200">
            <tr>
              {['Permit #', 'Project Name', 'Type', 'Stories', 'Area (sqft)', 'Status', 'Risk', 'Submitted', ''].map(h => (
                <th key={h} className="text-left px-5 py-3 text-gray-500 font-medium text-xs uppercase tracking-wide">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr><td colSpan={9} className="px-5 py-10 text-center text-gray-400 animate-pulse">Loading…</td></tr>
            ) : projects.length === 0 ? (
              <tr><td colSpan={9} className="px-5 py-10 text-center text-gray-400">No projects found.</td></tr>
            ) : projects.map((p) => (
              <tr key={p.id} className="border-t border-gray-100 hover:bg-slate-50 transition-colors">
                <td className="px-5 py-3 font-mono text-xs text-gray-500">{p.permit_number}</td>
                <td className="px-5 py-3 font-medium text-gray-800">{p.project_name}</td>
                <td className="px-5 py-3 text-gray-600">{fmtLabel(p.building_type)}</td>
                <td className="px-5 py-3 text-gray-600">{p.stories}</td>
                <td className="px-5 py-3 text-gray-600">{p.total_area_sqft.toLocaleString()}</td>
                <td className="px-5 py-3">
                  <span className={`inline-block px-2 py-0.5 rounded-full text-xs font-medium ${STATUS_STYLES[p.status] || 'bg-gray-100 text-gray-600'}`}>
                    {fmtLabel(p.status)}
                  </span>
                </td>
                <td className="px-5 py-3">
                  <span className={`inline-block px-2 py-0.5 rounded-full text-xs font-medium ${riskStyle(p.ai_risk_score)}`}>
                    {p.ai_risk_score >= 70 ? 'High' : p.ai_risk_score >= 40 ? 'Medium' : 'Low'} ({p.ai_risk_score.toFixed(1)})
                  </span>
                </td>
                <td className="px-5 py-3 text-gray-500 text-xs">
                  {new Date(p.submitted_at).toLocaleDateString()}
                </td>
                <td className="px-5 py-3">
                  <Link to={`/projects/${p.id}`} className="text-blue-600 hover:underline text-xs font-medium">
                    View →
                  </Link>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {!loading && projects.length > 0 && (
          <div className="px-5 py-3 border-t border-gray-100 bg-gray-50 text-xs text-gray-500 rounded-b-xl text-center">
            {projects.length} project{projects.length !== 1 ? 's' : ''} shown
            {(filterStatus || filterType || search) ? ' (filtered)' : ' · Adjust filters to narrow results'}
          </div>
        )}
      </div>

      {/* New Project Modal */}
      {showModal && (
        <div className="fixed inset-0 bg-black bg-opacity-60 flex items-center justify-center z-50 p-4">
          <div className="bg-white rounded-2xl shadow-2xl w-full max-w-2xl max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between px-6 py-4 border-b border-gray-100">
              <h2 className="text-lg font-bold text-gray-900">New Building Project</h2>
              <button onClick={() => setShowModal(false)} aria-label="Close dialog" className="text-gray-400 hover:text-gray-600 text-xl leading-none transition-colors duration-150 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-1 rounded">✕</button>
            </div>
            <form onSubmit={handleCreate} className="p-6 space-y-4">
              <div className="grid grid-cols-2 gap-4">
                <div className="col-span-2">
                  <label className="block text-sm font-medium text-gray-700 mb-1">Project Name *</label>
                  <input required value={form.project_name} onChange={(e) => setForm({ ...form, project_name: e.target.value })}
                    className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500" />
                </div>
                <div className="col-span-2">
                  <label className="block text-sm font-medium text-gray-700 mb-1">Address *</label>
                  <input required value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })}
                    className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500" />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">City *</label>
                  <input required value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value })}
                    className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500" />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">State *</label>
                  <input required maxLength={2} value={form.state} onChange={(e) => setForm({ ...form, state: e.target.value.toUpperCase() })}
                    className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500" placeholder="IL" />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">ZIP Code *</label>
                  <input required value={form.zip_code} onChange={(e) => setForm({ ...form, zip_code: e.target.value })}
                    className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500" />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Building Type *</label>
                  <select value={form.building_type} onChange={(e) => setForm({ ...form, building_type: e.target.value })}
                    className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500">
                    {BUILDING_TYPES.map((t) => <option key={t} value={t}>{t.charAt(0).toUpperCase() + t.slice(1).replace(/_/g, ' ')}</option>)}
                  </select>
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Occupancy Class *</label>
                  <input required value={form.occupancy_class} onChange={(e) => setForm({ ...form, occupancy_class: e.target.value })}
                    className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500" placeholder="B, A-2, R-2…" />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Construction Type *</label>
                  <select value={form.construction_type} onChange={(e) => setForm({ ...form, construction_type: e.target.value })}
                    className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500">
                    {['IA','IB','IIA','IIB','IIIA','IIIB','IV','VA','VB'].map((t) => <option key={t}>{t}</option>)}
                  </select>
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Total Area (sqft) *</label>
                  <input required type="number" min="0" value={form.total_area_sqft} onChange={(e) => setForm({ ...form, total_area_sqft: e.target.value })}
                    className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500" />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Stories *</label>
                  <input required type="number" min="1" value={form.stories} onChange={(e) => setForm({ ...form, stories: e.target.value })}
                    className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500" />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Occupant Load *</label>
                  <input required type="number" min="0" value={form.occupant_load} onChange={(e) => setForm({ ...form, occupant_load: e.target.value })}
                    className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500" />
                </div>
                <div className="col-span-2">
                  <label className="block text-sm font-medium text-gray-700 mb-1">Applicant Name *</label>
                  <input required value={form.applicant_name} onChange={(e) => setForm({ ...form, applicant_name: e.target.value })}
                    className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500" />
                </div>
                <div className="col-span-2">
                  <label className="block text-sm font-medium text-gray-700 mb-1">Architect of Record</label>
                  <input value={form.architect_of_record} onChange={(e) => setForm({ ...form, architect_of_record: e.target.value })}
                    className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500" />
                </div>
                <div className="col-span-2 flex items-center gap-2">
                  <input type="checkbox" id="sprinklered" checked={form.sprinklered} onChange={(e) => setForm({ ...form, sprinklered: e.target.checked })}
                    className="w-4 h-4 text-blue-600 focus:ring-blue-500 border-gray-300 rounded" />
                  <label htmlFor="sprinklered" className="text-sm text-gray-700">Automatic Fire Sprinkler System Provided</label>
                </div>
              </div>
              <div className="flex gap-3 pt-2">
                <button type="button" onClick={() => setShowModal(false)}
                  className="flex-1 border border-gray-300 text-gray-700 py-2 rounded-lg text-sm hover:bg-gray-50 transition-colors duration-150 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-1">
                  Cancel
                </button>
                <button type="submit" disabled={submitting}
                  className="flex-1 bg-blue-700 hover:bg-blue-800 text-white py-2 rounded-lg text-sm font-medium disabled:opacity-60 transition-colors duration-150 shadow-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-1">
                  {submitting ? 'Creating…' : 'Create Project'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
