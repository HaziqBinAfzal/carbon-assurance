import { Link } from 'react-router-dom'
import {
  Activity,
  FileCheck,
  BrainCircuit,
  Blocks,
  ShieldCheck,
  FileText,
  ArrowUpRight,
} from 'lucide-react'
import NeuralCore from '../components/NeuralCore'
import { useLive, display } from '../components/UI'
import type { Obj } from '../lib/workflow'
import { useProfile } from '../lib/session'
const nodes = [
  {
    name: 'IoT telemetry',
    sub: 'MQTT · InfluxDB',
    path: '/emissions',
    icon: Activity,
  },
  {
    name: 'Evidence',
    sub: 'Source integrity',
    path: '/evidence',
    icon: FileCheck,
  },
  {
    name: 'TensorFlow',
    sub: 'Emissions estimation',
    path: '/emissions',
    icon: BrainCircuit,
  },
  {
    name: 'Fabric ledger',
    sub: 'Carbon credit lifecycle',
    path: '/credits',
    icon: Blocks,
  },
  {
    name: 'Compliance',
    sub: 'SEC · CSRD',
    path: '/regulatory',
    icon: ShieldCheck,
  },
  { name: 'Reporting', sub: 'GHG · TCFD', path: '/reports', icon: FileText },
]
export default function Home() {
  const profile = useProfile()
  const admin = profile?.role === 'administrator'
  const ready = useLive<Obj>('/ready', 15000)
  const model = useLive<Obj>('/api/intelligence/health', 30000, admin)
  const runtime = useLive<Obj>('/api/architecture/runtime', 30000, admin)
  return (
    <main className="ca-home">
      <div className="home-heading">
        <h1>Environmental intelligence, in motion.</h1>
        <p>Connected evidence. Continuous verification.</p>
      </div>
      <div className="neural-stage">
        <svg
          className="data-paths"
          viewBox="0 0 1000 520"
          preserveAspectRatio="none"
          aria-hidden="true"
        >
          {[
            [170, 95],
            [150, 260],
            [170, 425],
            [830, 95],
            [850, 260],
            [830, 425],
          ].map(([x, y], i) => (
            <g key={i}>
              <path
                d={
                  'M' +
                  x +
                  ' ' +
                  y +
                  ' Q' +
                  (x < 500 ? 320 : 680) +
                  ' ' +
                  y +
                  ' 500 260'
                }
                className="data-line"
              />
              <path
                d={
                  'M' +
                  x +
                  ' ' +
                  y +
                  ' Q' +
                  (x < 500 ? 320 : 680) +
                  ' ' +
                  y +
                  ' 500 260'
                }
                className="data-motion"
                style={{ animationDelay: i * 0.4 + 's' }}
              />
            </g>
          ))}
        </svg>
        <div className="home-nodes left">
          {nodes.slice(0, 3).map((n) => (
            <Link to={n.path} key={n.name} className="home-node">
              <span className="node-icon">
                <n.icon size={22} />
              </span>
              <strong>{n.name}</strong>
              <small>{n.sub}</small>
              <ArrowUpRight size={13} className="node-arrow" />
            </Link>
          ))}
        </div>
        <Link className="home-core" to="/esg">
          <NeuralCore />
          <strong>QWEN INTELLIGENCE</strong>
          <span>
            Open evidence-backed analysis <ArrowUpRight size={14} />
          </span>
        </Link>
        <div className="home-nodes right">
          {nodes.slice(3).map((n) => (
            <Link to={n.path} key={n.name} className="home-node">
              <span className="node-icon">
                <n.icon size={22} />
              </span>
              <strong>{n.name}</strong>
              <small>{n.sub}</small>
              <ArrowUpRight size={13} className="node-arrow" />
            </Link>
          ))}
        </div>
      </div>
      <div className="home-footer">
        <span>
          <i
            className={
              'status-dot ' + (ready.data?.status === 'ready' ? 'ok' : '')
            }
          />{' '}
          Backend: {ready.isError ? 'Unavailable' : display(ready.data?.status)}
        </span>
        <span>
          <i
            className={
              'status-dot ' +
              (model.data?.model_integrity_verified === true ? 'ok' : '')
            }
          />{' '}
          TensorFlow integrity:{' '}
          {admin
            ? model.isError
              ? 'Unavailable'
              : model.data?.model_integrity_verified === true
                ? 'Verified'
                : 'Not confirmed'
            : 'Restricted'}
        </span>
        <span>
          Runtime records:{' '}
          {runtime.data ? 'Available' : admin ? 'Not confirmed' : 'Restricted'}
        </span>
        <Link to="/architecture">Inspect architecture →</Link>
      </div>
      <p className="ca-small home-caption">
        Animated connections depict the conceptual system, not live transaction
        traces. Statuses are retrieved from the backend.
      </p>
    </main>
  )
}
