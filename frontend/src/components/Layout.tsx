import { useEffect, useRef, useState } from 'react'
import { Outlet, NavLink, useNavigate } from 'react-router-dom'
import { useAuthStore } from '../store/authStore'
import {
  LayoutDashboard,
  FolderOpen,
  BarChart3,
  PenLine,
  Settings,
  Search,
  ChevronDown,
  LogOut,
} from 'lucide-react'

const navItems = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/projects', label: 'Projects', icon: FolderOpen },
  { to: '/analytics', label: 'Analytics', icon: BarChart3 },
  { to: '/drawings', label: 'Drawings', icon: PenLine },
  { to: '/settings', label: 'Settings', icon: Settings },
]

export default function Layout() {
  const { user, logout } = useAuthStore()
  const navigate = useNavigate()
  const [menuOpen, setMenuOpen] = useState(false)
  const menuRef = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    function onDocClick(e: MouseEvent) {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) setMenuOpen(false)
    }
    document.addEventListener('mousedown', onDocClick)
    return () => document.removeEventListener('mousedown', onDocClick)
  }, [])

  const handleLogout = () => {
    logout()
    navigate('/login')
  }

  const initials = (user?.full_name || user?.email || 'DM')
    .split(' ')
    .map((s) => s[0])
    .join('')
    .slice(0, 2)
    .toUpperCase()

  return (
    <div className="flex h-screen bg-paper-50">
      {/* Sidebar */}
      <aside className="hidden lg:flex w-60 bg-ink-950 text-white flex-col">
        <div className="px-5 h-14 flex items-center border-b border-white/5">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 rounded-lg bg-ai-gradient flex items-center justify-center font-bold text-sm">
              DM
            </div>
            <div>
              <div className="font-display font-bold text-sm leading-tight">DrawMark</div>
              <div className="text-[10px] text-white/50">AI Permit Review</div>
            </div>
          </div>
        </div>

        <nav className="flex-1 px-3 py-4 space-y-0.5">
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
                  isActive
                    ? 'bg-white/10 text-white shadow-inner'
                    : 'text-white/60 hover:bg-white/5 hover:text-white'
                }`
              }
            >
              <item.icon size={16} />
              {item.label}
            </NavLink>
          ))}
        </nav>

        <div className="px-4 py-3 border-t border-white/5 text-[11px] text-white/40">
          v1.0 · IBC · ADA · NFPA · ASHRAE
        </div>
      </aside>

      {/* Collapsed sidebar (mobile/tablet) */}
      <aside className="flex lg:hidden w-16 bg-ink-950 text-white flex-col items-center py-3 gap-2">
        <div className="w-9 h-9 rounded-lg bg-ai-gradient flex items-center justify-center font-bold text-sm">
          DM
        </div>
        <nav className="flex-1 mt-4 flex flex-col items-center gap-1">
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              title={item.label}
              className={({ isActive }) =>
                `w-10 h-10 flex items-center justify-center rounded-lg transition-colors ${
                  isActive ? 'bg-white/10 text-white' : 'text-white/60 hover:bg-white/5 hover:text-white'
                }`
              }
            >
              <item.icon size={18} />
            </NavLink>
          ))}
        </nav>
      </aside>

      {/* Main column */}
      <div className="flex-1 flex flex-col overflow-hidden">
        {/* Top app bar */}
        <header className="h-14 bg-white border-b border-paper-200 flex items-center px-4 lg:px-6 gap-4 shadow-card relative z-10">
          <div className="lg:hidden font-display font-bold text-ink-900">DrawMark <span className="text-brand-600">AI</span></div>

          <div className="hidden md:flex flex-1 max-w-xl mx-auto items-center gap-2 h-9 px-3 rounded-lg bg-paper-50 border border-paper-200 text-sm text-ink-600">
            <Search size={14} className="text-ink-600" />
            <input
              type="text"
              placeholder="Search projects, permits, code sections…"
              className="flex-1 bg-transparent outline-none placeholder:text-ink-600/60 text-ink-900"
            />
            <kbd className="text-[10px] font-mono text-ink-600 bg-white border border-paper-200 rounded px-1.5 py-0.5">
              ⌘ K
            </kbd>
          </div>

          <div ref={menuRef} className="relative ml-auto">
            <button
              onClick={() => setMenuOpen((v) => !v)}
              className="flex items-center gap-2 h-9 pl-1 pr-2 rounded-lg hover:bg-paper-50 transition-colors"
            >
              <span className="w-7 h-7 rounded-full bg-ai-gradient text-white flex items-center justify-center text-xs font-semibold">
                {initials}
              </span>
              <div className="hidden sm:block text-left leading-tight">
                <div className="text-xs font-semibold text-ink-900">{user?.full_name || 'Plan Examiner'}</div>
                <div className="text-[10px] text-ink-600 truncate max-w-[140px]">{user?.email}</div>
              </div>
              <ChevronDown size={14} className="text-ink-600" />
            </button>

            {menuOpen && (
              <div className="absolute right-0 mt-2 w-56 bg-white border border-paper-200 rounded-xl shadow-pop p-1.5 z-50">
                <div className="px-3 py-2 border-b border-paper-100">
                  <div className="text-sm font-semibold text-ink-900 truncate">{user?.full_name}</div>
                  <div className="text-xs text-ink-600 truncate">{user?.email}</div>
                  {user?.role && (
                    <span className="inline-block mt-1.5 text-[10px] px-1.5 py-0.5 rounded bg-brand-50 text-brand-700 font-medium capitalize">
                      {user.role}
                    </span>
                  )}
                </div>
                <button
                  onClick={handleLogout}
                  className="w-full mt-1 flex items-center gap-2 px-3 py-2 text-sm text-ink-700 hover:bg-paper-50 rounded-lg"
                >
                  <LogOut size={14} /> Sign Out
                </button>
              </div>
            )}
          </div>
        </header>

        {/* Content area */}
        <main className="flex-1 overflow-auto scrollbar-thin">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
