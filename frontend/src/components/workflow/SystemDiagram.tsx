import { useState } from 'react'
import './SystemDiagram.css'

type Props = {
  workflow?: string
  running: boolean
  completed: boolean
}

const nodes = [
  { id: 'iot', x: 100, y: 100, kind: 'factory',
    name: 'Industrial IoT', tech: 'Simulated smart meters',
    description: 'Electricity and natural gas telemetry.' },
  { id: 'csv', x: 100, y: 280, kind: 'document',
    name: 'Evidence input', tech: 'CSV records',
    description: 'Uploaded emissions, claims and evidence references.' },
  { id: 'mqtt', x: 300, y: 100, kind: 'server',
    name: 'MQTT broker', tech: 'Mosquitto',
    description: 'Receives simulated meter messages.' },
  { id: 'api', x: 300, y: 280, kind: 'server',
    name: 'API gateway', tech: 'FastAPI',
    description: 'Authentication, validation and approved execution.' },
  { id: 'influx', x: 500, y: 100, kind: 'database',
    name: 'Time-series storage', tech: 'InfluxDB',
    description: 'Stores industrial telemetry.' },
  { id: 'postgres', x: 500, y: 280, kind: 'database',
    name: 'Evidence storage', tech: 'PostgreSQL',
    description: 'Stores evidence, records, sessions and audit history.' },
  { id: 'ledger', x: 730, y: 65, kind: 'ledger',
    name: 'Carbon credits', tech: 'Hyperledger Fabric',
    description: 'Credit history and allocation reconciliation.' },
  { id: 'emissions', x: 730, y: 190, kind: 'chart',
    name: 'Emissions', tech: 'Scope 1 / 2 / 3',
    description: 'Deterministic calculations and freight estimation.' },
  { id: 'greenwashing', x: 730, y: 315, kind: 'chip',
    name: 'Greenwashing', tech: 'ML / NLP',
    description: 'Compares sustainability claims with recorded evidence.' },
  { id: 'assurance', x: 730, y: 440, kind: 'shield',
    name: 'Evidence assurance', tech: 'SHA-256 / Ed25519',
    description: 'Verifies hashes and digital signatures.' },
  { id: 'compliance', x: 960, y: 190, kind: 'document',
    name: 'Regulatory readiness', tech: 'CSRD / SEC / GHG',
    description: 'Reviews disclosure evidence and identifies gaps.' },
  { id: 'quality', x: 960, y: 440, kind: 'shield',
    name: 'DevSecOps', tech: 'Pytest / Bandit / CI',
    description: 'Inspects recorded software quality reports.' },
  { id: 'output', x: 1160, y: 280, kind: 'chart',
    name: 'Verification result', tech: 'Findings / Audit',
    description: 'Displays recorded results and review requirements.' },
]

const edges = [
  ['iot', 'mqtt'],
  ['mqtt', 'influx'],
  ['mqtt', 'postgres'],
  ['csv', 'api'],
  ['api', 'postgres'],
  ['api', 'ledger'],
  ['api', 'emissions'],
  ['api', 'greenwashing'],
  ['api', 'assurance'],
  ['api', 'compliance'],
  ['api', 'quality'],
  ['postgres', 'greenwashing'],
  ['postgres', 'assurance'],
  ['postgres', 'compliance'],
  ['ledger', 'output'],
  ['emissions', 'output'],
  ['greenwashing', 'output'],
  ['assurance', 'output'],
  ['compliance', 'output'],
  ['quality', 'output'],
]

function Symbol({ kind }: { kind: string }) {
  return (
    <g fill="#131c27" stroke="currentColor"
       strokeWidth="1.5" strokeLinejoin="round">
      {kind === 'factory' ? (
        <>
          <path d="M-37 23 V-12 L-13 1 V-12 L12 1 V23 Z"/>
          <path d="M-31 -9 V-31 H-20 V-5"/>
          <path d="M-28 9 H-18 V17 H-28 Z M-8 9 H2 V17 H-8 Z"/>
          <rect x="21" y="-19" width="22" height="40" rx="3"/>
          <rect x="26" y="-13" width="12" height="10"/>
          <path d="M26 5 H38 M26 12 H38"/>
        </>
      ) : kind === 'database' ? (
        <>
          <path d="M-30 -20 V20 C-30 34 30 34 30 20 V-20"/>
          <ellipse cy="-20" rx="30" ry="10"/>
          <path d="M-30 -6 C-30 8 30 8 30 -6 M-30 7 C-30 21 30 21 30 7" fill="none"/>
        </>
      ) : kind === 'server' ? (
        <>
          {[-25, -7, 11].map(y => (
            <g key={y}>
              <rect x="-35" y={y} width="70" height="15" rx="2"/>
              <circle cx="-26" cy={y + 7.5} r="2" fill="currentColor"/>
              <path d={`M5 ${y+5} H27 M5 ${y+10} H27`}/>
            </g>
          ))}
        </>
      ) : kind === 'ledger' ? (
        <>
          {[-27, 0, 27].map((x, i) => (
            <g key={x} transform={`translate(${x} ${i === 1 ? 15 : -12})`}>
              <path d="M0 -15 L13 -7 V8 L0 16 -13 8 V-7 Z"/>
              <path d="M-13 -7 L0 1 13 -7 M0 1 V16" fill="none"/>
            </g>
          ))}
          <path d="M-14 -12 H14 M-27 4 L-13 14 M27 4 L13 14" fill="none"/>
        </>
      ) : kind === 'shield' ? (
        <>
          <path d="M0 -32 L29 -20 V4 Q29 23 0 34 Q-29 23 -29 4 V-20 Z"/>
          <path d="M-12 0 L-3 10 15 -12" fill="none" strokeWidth="3"/>
        </>
      ) : kind === 'chip' ? (
        <>
          <rect x="-27" y="-27" width="54" height="54" rx="3"/>
          <rect x="-16" y="-16" width="32" height="32"/>
          {[-18, -6, 6, 18].map(p => (
            <path key={p} d={`M${p} -37 V-27 M${p} 27 V37 M-37 ${p} H-27 M27 ${p} H37`}/>
          ))}
          <path d="M-11 5 L-5 -7 2 8 10 -8" fill="none"/>
        </>
      ) : (
        <>
          <path d="M-25 -32 H12 L26 -18 V32 H-25 Z M12 -32 V-18 H26"/>
          {kind === 'chart' ? (
            <path d="M-15 20 V5 H-7 V20 Z M-3 20 V-5 H5 V20 Z M9 20 V-14 H17 V20 Z"/>
          ) : (
            <path d="M-15 -10 H15 M-15 0 H15 M-15 10 H15 M-15 20 H6"/>
          )}
        </>
      )}
    </g>
  )
}

function engineFor(workflow?: string) {
  if (!workflow) return ''
  if (workflow.startsWith('scope')) return 'emissions'
  if (workflow.includes('carbon_credit')) return 'ledger'
  if (workflow.includes('assurance')) return 'assurance'
  if (workflow.includes('greenwashing')) return 'greenwashing'
  if (workflow.includes('regulatory')) return 'compliance'
  if (workflow.includes('quality')) return 'quality'
  return ''
}

export default function SystemDiagram({
  workflow, running, completed,
}: Props) {
  const [selected, setSelected] = useState('api')
  const activeEngine = engineFor(workflow)
  const node = nodes.find(n => n.id === selected)!

  function isActive(a: string, b: string) {
    if (!completed || !activeEngine) return false
    return (
      (a === 'csv' && b === 'api') ||
      (a === 'api' && b === activeEngine) ||
      (a === activeEngine && b === 'output')
    )
  }

  return (
    <section className="system-diagram">
      <div className="diagram-heading">
        <span>SYSTEM ARCHITECTURE</span>
        <span>{running ? 'EXECUTING' : completed ? 'RECORDED FLOW' : 'STANDBY'}</span>
      </div>

      <div className="diagram-scroll">
        <svg viewBox="0 0 1260 550" className="engineering-svg"
             aria-label="carbon-assurance system architecture">
          <defs>
            <pattern id="engineering-grid" width="24" height="24"
                     patternUnits="userSpaceOnUse">
              <path d="M24 0 H0 V24" fill="none"
                    stroke="#202833" strokeWidth=".5"/>
            </pattern>
          </defs>
          <rect width="1260" height="550" fill="url(#engineering-grid)"/>

          {edges.map(([a, b]) => {
            const from = nodes.find(n => n.id === a)!
            const to = nodes.find(n => n.id === b)!
            const mid = (from.x + to.x) / 2
            const path = `M${from.x+42} ${from.y} H${mid} V${to.y} H${to.x-42}`
            const active = isActive(a, b)

            return (
              <g key={`${a}-${b}`}>
                <path d={path} className="connection"/>
                {active && (
                  <path d={path} className="data-pulse"/>
                )}
              </g>
            )
          })}

          {nodes.map(n => (
            <g key={n.id}
               transform={`translate(${n.x} ${n.y})`}
               className={`engineering-node ${
                 completed && [activeEngine, 'csv', 'api', 'output'].includes(n.id)
                   ? 'node-active' : ''
               } ${selected === n.id ? 'node-selected' : ''}`}
               role="button"
               tabIndex={0}
               aria-label={n.name}
               onClick={() => setSelected(n.id)}
               onKeyDown={e => {
                 if (e.key === 'Enter' || e.key === ' ') {
                   e.preventDefault()
                   setSelected(n.id)
                 }
               }}>
              <rect x="-65" y="-45" width="130" height="100"
                    rx="5" className="node-background"/>
              <Symbol kind={n.kind}/>
              <text y="48" className="node-name">{n.name}</text>
              <text y="65" className="node-tech">{n.tech}</text>
            </g>
          ))}
        </svg>
      </div>

      <div className="diagram-inspector">
        <div>
          <small>{node.tech}</small>
          <strong>{node.name}</strong>
        </div>
        <p>{node.description}</p>
      </div>

      <div className="diagram-legend">
        <span>● Recorded execution route</span>
        <span>Grey — architecture reference</span>
      </div>
    </section>
  )
}
