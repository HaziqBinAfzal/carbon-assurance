import {
  Leaf,
  Home,
  BrainCircuit,
  Activity,
  Blocks,
  FileCheck,
  ShieldCheck,
  FileText,
  Network,
  LogOut,
  Upload,
} from 'lucide-react'
import { NavLink, Outlet, Link } from 'react-router-dom'
import { useProfile } from '../lib/session'
const nav = [
  {
    path: '/',
    label: 'Home',
    icon: Home,
    roles: ['administrator', 'auditor', 'operator'],
  },
  { path: '/esg', label: 'Qwen intelligence', icon: BrainCircuit },
  { path: '/emissions', label: 'Emissions', icon: Activity },
  {
    path: '/credits',
    label: 'Carbon registry',
    icon: Blocks,
    roles: ['administrator', 'operator'],
  },
  {
    path: '/evidence',
    label: 'Evidence & audit',
    icon: FileCheck,
    roles: ['administrator', 'auditor'],
  },
  { path: '/regulatory', label: 'Compliance', icon: ShieldCheck },
  { path: '/reports', label: 'Reporting studio', icon: FileText },
  { path: '/architecture', label: 'Architecture', icon: Network },
]
export default function Layout({ onLogout }: { onLogout: () => void }) {
  const p = useProfile()
  return (
    <div className="ca-shell">
      <aside className="ca-sidebar">
        <Link to="/" className="ca-brand">
          <Leaf size={28} />
          <span>
            Carbon
            <br />
            Assurance
          </span>
        </Link>
        <nav>
          {nav
            .filter((n) =>
              (n.roles ?? ['administrator']).includes(p?.role ?? ''),
            )
            .map((n) => (
              <NavLink
                key={n.path}
                to={n.path}
                end={n.path === '/'}
                title={n.label}
              >
                <n.icon size={19} />
                <span>{n.label}</span>
              </NavLink>
            ))}
        </nav>
        <div className="ca-sidebottom">
          <button onClick={onLogout}>
            <LogOut size={18} /> <span>Sign out</span>
          </button>
        </div>
      </aside>
      <div className="ca-main">
        <header className="ca-topbar">
          <div>
            <strong>Carbon Assurance</strong>
            <span className="ca-small"> / Assurance workspace</span>
          </div>
          <div className="ca-actions">
            {p?.role === 'administrator' && (
              <Link to="/evidence?upload=1" className="ca-button ca-primary">
                <Upload size={15} /> Upload evidence
              </Link>
            )}
            <div className="ca-user">
              <strong>{p?.full_name ?? p?.email}</strong>
              <small>{p?.role}</small>
            </div>
          </div>
        </header>
        <Outlet />
      </div>
    </div>
  )
}
