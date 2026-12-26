import { NavLink, Link, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import { useState, useEffect } from 'react'
import {
  LayoutDashboard,
  FolderOpen,
  ClipboardCheck,
  BarChart3,
  Settings2,
  ChevronRight,
  ShieldCheck,
  PanelLeft,
  Search,
  PlusCircle,
  Workflow,
  Activity,
  X,
} from 'lucide-react'
import { PortfolioBar } from './portfolio/PortfolioBar'
import { useStaff, SignOut } from './components/Session'
import Dashboard from './pages/Dashboard'
import Queue from './pages/Queue'
import CaseDetail from './pages/CaseDetail'
import Submit from './pages/Submit'
import { Analytics, Settings } from './pages/Analytics'
import type { Metrics, Info } from './types'
import { useData } from './api/client'
import { Toaster } from 'sonner'

const links = [
  { name: 'Dashboard', to: '/', icon: LayoutDashboard },
  { name: 'Case queue', to: '/cases', icon: FolderOpen },
  { name: 'Human review', to: '/review', icon: ClipboardCheck },
  { name: 'New investigation', to: '/new', icon: PlusCircle },
  { name: 'Evaluation', to: '/analytics', icon: BarChart3 },
  { name: 'Settings', to: '/settings', icon: Settings2 },
]
export default function App() {
  const [toggle, change] = useState(false)
  const [q, search] = useState('')
  const actor = useStaff()!
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const metrics = useData<Metrics>('/metrics', 15000)
  const info = useData<Info>('/model/info', 30000)
  const current = links.find((l) => pathname === l.to) || links[1]
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
        e.preventDefault()
        document.querySelector<HTMLInputElement>('#global')?.focus()
      }
      if (e.key === 'Escape') change(false)
    }
    window.addEventListener('keydown', key)
    return () => window.removeEventListener('keydown', key)
  }, [])
  useEffect(() => {
    change(false)
    window.scrollTo(0, 0)
  }, [pathname])
  return (
    <div className={toggle ? 'shell toggle' : 'shell'}>
      <Toaster richColors />
      <button
        aria-label="Close navigation drawer"
        className="scrim"
        onClick={() => change(false)}
      />
      <aside>
        <Link to="/" className="brand">
          <span>
            <ShieldCheck size={25} strokeWidth={2.1} />
          </span>
          FraudLens
        </Link>
        <div className="caption">Workspace</div>
        <nav>
          {links
            .filter((l) => l.to != '/new' || actor.role === 'analyst')
            .map(({ name, to, icon: Icon }, i) => (
              <div key={to}>
                {i === 4 && <div className="caption">System</div>}
                <NavLink to={to}>
                  <Icon />
                  {name}
                  {i === 2 && !!metrics.data?.pending && <span>{metrics.data.pending}</span>}
                </NavLink>
              </div>
            ))}
        </nav>
        <div className="grow" />
        <div className="mode">
          <Workflow size={19} />
          <div>
            {info.data?.provider === 'fake'
              ? 'Offline agent'
              : info.data
                ? 'Gemini agent'
                : 'Agent'}
            <small>Synthetic data</small>
          </div>
        </div>
        <div className="user">
          <span>{actor.username.slice(0, 2).toUpperCase()}</span>
          <div>
            {actor.username}
            <small>{actor.role === 'analyst' ? 'Analyst' : 'Reviewer'}</small>
          </div>
          {import.meta.env.MODE !== 'portfolio' && <SignOut />}
        </div>
      </aside>
      <div className="workspace">
        <header>
          <button className="plain" aria-label="Toggle navigation" onClick={() => change(!toggle)}>
            {toggle ? <X /> : <PanelLeft />}
          </button>
          <span className="divider" />
          <span className="crumb">
            Workspace <ChevronRight size={15} />
          </span>
          <b>{current.name}</b>
          <form
            className="searchbox ml-auto"
            onSubmit={(e) => {
              e.preventDefault()
              navigate('/cases?q=' + encodeURIComponent(q))
              search('')
            }}
          >
            <Search />
            <input
              aria-label="Search case or transaction"
              id="global"
              placeholder="Search cases…"
              value={q}
              maxLength={64}
              onChange={(e) => search(e.target.value)}
            />
            <kbd>Ctrl K</kbd>
          </form>
          <Link className="online" to="/settings">
            <Activity size={16} />
            {info.isError
              ? 'Unavailable'
              : info.data?.provider === 'fake'
                ? 'Demo mode'
                : info.data
                  ? 'Gemini live'
                  : 'Connecting'}
          </Link>
        </header>
        <main>
          {import.meta.env.MODE === 'portfolio' && <PortfolioBar />}
          <Routes>
            <Route index element={<Dashboard />} />
            <Route path="cases" element={<Queue />} />
            <Route path="review" element={<Queue review />} />
            <Route
              path="new"
              element={
                actor.role === 'analyst' ? (
                  <Submit />
                ) : (
                  <Link to="/review">Reviewer access · Open review queue</Link>
                )
              }
            />
            <Route path="cases/:id" element={<CaseDetail />} />
            <Route path="analytics" element={<Analytics />} />
            <Route path="settings" element={<Settings />} />
            <Route path="*" element={<Link to="/">Return to dashboard</Link>} />
          </Routes>
        </main>
      </div>
    </div>
  )
}
