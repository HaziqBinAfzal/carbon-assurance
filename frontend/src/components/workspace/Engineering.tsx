import { useState } from 'react'

type Node = [string, string, number, number]
type Edge = [number, number]
type Diagram = {
  name: string
  nodes: Node[]
  edges: Edge[]
  note: string
}

const diagrams: Diagram[] = [
  {
    name: 'System architecture',
    nodes: [
      ['User / Auditor','Browser workspace',400,20],
      ['FastAPI','Authentication & orchestration',400,115],
      ['Qwen 3.5','Local AI planner',100,115],
      ['Approval gate','Authorized execution',400,210],
      ['Carbon credits','Hyperledger Fabric',20,320],
      ['Emissions','Calculation & ML',210,320],
      ['Assurance','SHA-256 / Ed25519',400,320],
      ['Greenwashing','NLP / Random Forest',590,320],
      ['DevSecOps','Quality gate / SBOM',210,420],
      ['Compliance','Disclosure assessment',590,420],
      ['PostgreSQL','Evidence & audit records',400,530]
    ],
    edges: [
      [0,1],[1,2],[1,3],
      [3,4],[3,5],[3,6],[3,7],[3,8],[3,9],
      [4,10],[5,10],[6,10],[7,10],[8,10],[9,10]
    ],
    note: 'AI selects the workflow; authorized backend engines perform verification.'
  },
  {
    name: 'Network architecture',
    nodes: [
      ['Browser','Local user',20,30],
      ['Vite proxy','127.0.0.1:5173',210,30],
      ['Demo API','18176 → 8000',400,30],
      ['Demo PostgreSQL','Internal TCP 5432',700,30],
      ['Ollama','Local inference',400,145],
      ['SEC / EUR-Lex','Restricted HTTPS 443',700,145],
      ['Fabric gateway','Unix domain socket',400,260],
      ['Org 1 peer','TCP 7051',210,375],
      ['Org 2 peer','TCP 9051',590,375],
      ['Orderer','TCP 7050',400,490],
      ['Simulated meters','Production telemetry',20,145],
      ['MQTT broker','Internal TCP 1883',20,260],
      ['Ingestion worker','Production network',20,375],
      ['InfluxDB','Internal TCP 8086',20,490]
    ],
    edges: [
      [0,1],[1,2],[2,3],[2,4],[2,5],[2,6],
      [6,7],[6,8],[7,9],[8,9],
      [10,11],[11,12],[12,13]
    ],
    note: 'Demo database and production telemetry are separate. Fabric is accessed through its gateway.'
  },
  {
    name: 'Data flow diagram',
    nodes: [
      ['Meter readings','Simulated Scope 1 / 2',20,20],
      ['CSV evidence','User-supplied records',400,20],
      ['Supplier data','Scope 3 activity',780,20],
      ['MQTT ingestion','Telemetry validation',20,130],
      ['Schema validation','Units & required fields',400,130],
      ['InfluxDB','Time-series records',20,240],
      ['Calculation','Activity × factor',210,240],
      ['ML estimation','Freight / anomalies',590,240],
      ['Evidence records','PostgreSQL',400,350],
      ['Integrity review','Hashes & signatures',210,460],
      ['Claim comparison','NLP & benchmarks',590,460],
      ['Draft disclosure','Human review required',400,570]
    ],
    edges: [
      [0,3],[3,5],[1,4],[2,4],[4,6],[4,7],
      [6,8],[7,8],[8,9],[8,10],[9,11],[10,11]
    ],
    note: 'Calculated results and source evidence remain distinguishable.'
  },
  {
    name: 'Process workflow',
    nodes: [
      ['User command','Natural language',400,20],
      ['Evidence attached?','Route selection',400,125],
      ['Advisory response','No execution',100,230],
      ['AI planner','Select workflow',400,230],
      ['Confirmation','Review instruction & hash',400,335],
      ['Cancel / expire','No execution',100,440],
      ['Execute','Authorized engine',400,440],
      ['Execution error','Review required',700,440],
      ['Recorded result','Trace & evidence',400,545]
    ],
    edges: [[0,1],[1,2],[1,3],[3,4],[4,5],[4,6],[6,7],[6,8]],
    note: 'Approval is mandatory for evidence execution. Expired or rejected requests do not execute.'
  },
  {
    name: 'Security architecture',
    nodes: [
      ['User / Auditor','Identity boundary',400,20],
      ['Authentication','Session cookie',400,120],
      ['RBAC','Role & period permissions',400,220],
      ['Read-only access','Auditor review',100,330],
      ['Execution policy','Single-use confirmation',400,330],
      ['Outbound policy','Authorized destinations',700,330],
      ['Evidence integrity','SHA-256 / Ed25519',210,440],
      ['Fabric identities','MSP / endorsement',590,440],
      ['Audit trail','PostgreSQL records',400,550]
    ],
    edges: [[0,1],[1,2],[2,3],[2,4],[2,5],[4,6],[4,7],[3,8],[6,8],[7,8]],
    note: 'Integrity verification is not independent assurance. Local HTTP and MQTT require additional production hardening.'
  },
  {
    name: 'Deployment architecture',
    nodes: [
      ['Local — implemented','Windows / WSL',20,20],
      ['Cloud — proposed','Managed infrastructure',400,20],
      ['Hybrid — proposed','Local + cloud',780,20],
      ['Local Ollama','GPU inference',20,130],
      ['Container platform','Private application tier',400,130],
      ['Local evidence','Edge collection',780,130],
      ['Docker services','API / workers',20,240],
      ['Managed database','Encrypted storage',400,240],
      ['Secure connection','VPN / TLS',780,240],
      ['Persistent volumes','PostgreSQL / InfluxDB',20,350],
      ['Cloud controls','IAM / monitoring',400,350],
      ['Cloud reporting','Restricted synchronization',780,350],
      ['Fabric network','Local ledger runtime',20,460]
    ],
    edges: [[0,3],[0,6],[6,9],[6,12],[1,4],[4,7],[7,10],[2,5],[5,8],[8,11]],
    note: 'Only local deployment is implemented. Cloud and hybrid are proposed designs.'
  }
]

export default function Engineering() {
  const [selected,setSelected] = useState(0)
  const diagram = diagrams[selected]
  const width = 180
  const height = 64
  const bottom = Math.max(...diagram.nodes.map(n=>n[3]))+height+25

  return (
    <section className="engineering-panel">
      <small>ENGINEERING REFERENCE / 0{selected+1}</small>
      <h2>{diagram.name}</h2>

      <div className="engineering-tabs">
        {diagrams.map((d,i)=>
          <button key={d.name}
            aria-pressed={selected===i}
            onClick={()=>setSelected(i)}>
            {d.name}
          </button>
        )}
      </div>

      <div className="engineering-canvas">
        <svg viewBox={`0 0 980 ${bottom}`}
          role="img" aria-label={diagram.name}>

          <defs>
            <marker id="eng-arrow" markerWidth="7"
              markerHeight="7" refX="6" refY="3"
              orient="auto">
              <path d="M0 0 L6 3 L0 6"
                fill="#789481"/>
            </marker>
          </defs>

          {diagram.edges.map(([a,b],i)=>{
            const from=diagram.nodes[a]
            const to=diagram.nodes[b]
            const horizontal=from[3]===to[3]
            const forward=to[2]>from[2]
            const x1=horizontal
              ?from[2]+(forward?width:0)
              :from[2]+width/2
            const y1=horizontal
              ?from[3]+height/2
              :from[3]+height
            const x2=horizontal
              ?to[2]+(forward?0:width)
              :to[2]+width/2
            const y2=horizontal
              ?to[3]+height/2
              :to[3]
            const middle=(y1+y2)/2

            return <path key={i}
              d={horizontal
                ?`M${x1} ${y1} H${x2}`
                :`M${x1} ${y1} V${middle} H${x2} V${y2}`}
              stroke="#789481" strokeWidth="1.2"
              fill="none" markerEnd="url(#eng-arrow)"/>
          })}

          {diagram.nodes.map(([name,detail,x,y],i)=>
            <g key={i}>
              <rect x={x} y={y} width={width}
                height={height} rx="5"
                fill="#ffffff" stroke="#aabeb0"/>
              <text x={x+width/2} y={y+26}
                textAnchor="middle" fontSize="12"
                fontWeight="600" fill="#20352b">
                {name}
              </text>
              <text x={x+width/2} y={y+44}
                textAnchor="middle" fontSize="10"
                fill="#687b70">
                {detail}
              </text>
            </g>
          )}
        </svg>
      </div>

      <p>{diagram.note}</p>
      <small>Engineering reference · Not live telemetry</small>
    </section>
  )
}
