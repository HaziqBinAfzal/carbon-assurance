import {
  Leaf, Network, Blocks, Activity, ShieldCheck,
  BrainCircuit, FileCheck, Lock, LogOut,
} from 'lucide-react'
import { NavLink, Outlet } from 'react-router-dom'

const navigation = [
  { path: '/', label: 'Architecture', icon: Network },
  { path: '/credits', label: 'Carbon credits', icon: Blocks },
  { path: '/emissions', label: 'Emissions', icon: Activity },
  { path: '/audit', label: 'Audit & evidence', icon: ShieldCheck },
  { path: '/esg', label: 'ESG intelligence', icon: BrainCircuit },
  { path: '/regulatory', label: 'Regulatory', icon: FileCheck },
  { path: '/security', label: 'Security', icon: Lock },
]

export default function Layout({
  onLogout,
}: {
  onLogout: () => void
}) {
  return (
    <div className="app-layout">
      <aside className="sidebar">
        <div className="brand">
          <Leaf size={26} />
          <span>Carbon Assurance</span>
        </div>

        <div className="nav-heading">WORKSPACE</div>

        <nav>
          {navigation.map(item => (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.path === '/'}
              className={({ isActive }) =>
                `nav-link ${isActive ? 'active' : ''}`
              }
            >
              <item.icon size={19} />
              {item.label}
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <button className="nav-link" onClick={onLogout}>
            <LogOut size={19} />
            Sign out
          </button>
        </div>
      </aside>

      <main className="main-workspace">
        <header className="topbar">
          <span>Carbon Assurance / Workspace</span>
          <span className="environment">Examination environment</span>
        </header>
        <Outlet />
      </main>
    </div>
  )
}
