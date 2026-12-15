import { useState, useEffect } from 'react'
import type { TraceEvent } from '../../core/api'

type Props = {
  onModuleSelect: (engine: string) => void
  trace?: TraceEvent[]
  phase: string
  engine: string
  filename?: string
  recorded: boolean
  failed: boolean
}

type Node = [string,number,number,number,number,string,string,string,string]

const data: Node[] = [["meter", 24, 110, 158, 65, "Industrial meters", "Electricity · gas", "meter", "Simulated electricity and gas meters publish activity readings through MQTT."], ["csv", 24, 260, 158, 65, "Evidence files", "CSV · supplier data", "file", "Evidence uploads enter the authenticated API."], ["mqtt", 210, 110, 150, 65, "MQTT broker", "Telemetry transport", "network", "Receives simulated meter messages."], ["worker", 210, 190, 150, 65, "Ingestion worker", "Validate · persist", "gear", "Validates telemetry and synchronizes storage."], ["influx", 210, 350, 150, 65, "InfluxDB", "Time-series data", "db", "Stores synchronized telemetry."], ["api", 400, 260, 170, 65, "FastAPI", "Authenticated API", "server", "Enforces authentication and routes supported requests."], ["selector", 400, 110, 170, 65, "Workflow selection", "Deterministic routing", "chip", "Selects a registered verification workflow without an LLM."], ["gate", 400, 350, 170, 65, "Authorization", "Approval · policy", "lock", "Checks scoped confirmation before execution."], ["router", 400, 440, 170, 65, "Execution router", "Authorized workflow", "network", "Dispatches the approved workflow to the selected engine."], ["ledger", 650, 72, 235, 62, "Carbon credit engine", "Fabric · chaincode 1.3", "chain", "Uses the Fabric gateway over a Unix socket. The deployed network includes Org1 and Org2 peers, carboncredit chaincode on both peers, an ordering service and three certificate authorities. Inspects lifecycle, allocation and peer consistency."], ["emissions", 650, 146, 235, 62, "Emissions engine", "Scope 1/2/3 · TensorFlow", "meter", "Deterministic Scope 1 and Scope 2 calculations, plus machine learning estimates for supported Scope 3 evidence."], ["assurance", 650, 220, 235, 62, "Audit assurance", "SHA-256 · Ed25519", "lock", "Checks evidence fingerprints and digital signatures. Cryptographic integrity does not establish independent assurance."], ["claims", 650, 294, 235, 62, "Greenwashing engine", "NLP · ML · benchmarks", "search", "Extracts sustainability claims and compares them against available evidence and reference benchmarks."], ["quality", 650, 368, 235, 62, "DevSecOps", "Recorded quality gate", "gear", "Inspects recorded testing and security evidence. Historical results do not prove current build quality."], ["compliance", 650, 442, 235, 62, "Regulatory review", "GHG · TCFD · disclosures", "file", "Assesses available disclosure evidence and readiness. Legal applicability requires human review."], ["result", 960, 72, 220, 62, "Verification result", "Verified facts · trace", "file", "Records the selected workflow outcome."], ["report", 1240, 294, 230, 70, "Intelligence report", "Findings · corrective actions", "file", "Presents verified findings, standards guidance, limitations and recommended corrective actions. Human review remains required."], ["pg", 210, 480, 150, 65, "PostgreSQL", "Evidence · audit", "db", "Separate PostgreSQL services support collection and persistent verification records."], ["standards", 960, 158, 220, 62, "Standards register", "Versioned reference catalog", "file", "Maps the selected workflow to relevant standards. Candidate guidance is not an authoritative clause-level assessment."], ["assessment", 960, 244, 220, 62, "Evidence assessment", "Controls · gaps · limitations", "gear", "Evaluates deterministic controls, identifies missing evidence and prepares grounded findings."], ["qwen", 960, 330, 220, 62, "Local Qwen 3.5 4B", "Ollama · constrained output", "chip", "Prioritizes permitted findings and guidance. Cannot change verified calculations or invent citations. Deterministic fallback is available."], ["validation", 960, 416, 220, 62, "Output validation", "Schema · result integrity", "lock", "Validates permitted model output and binds analysis to the original verification result."], ["analysis_store", 1240, 416, 230, 62, "Persistent analysis", "PostgreSQL · result digest", "db", "Stores intelligence analysis associated with the completed verification run."]]
const symbols: Record<string,string> = {meter:'M2 18V7h20v11z M6 14a6 6 0 0 1 12 0 M12 14l4-5',file:'M5 2h10l5 5v15H5z M15 2v6h5 M8 12h9 M8 16h9',network:'M3 3h6v6H3z M15 15h6v6h-6z M15 3h6v6h-6z M9 6h6 M6 9v9h9',gear:'M12 2v4 M12 18v4 M2 12h4 M18 12h4 M5 5l3 3 M16 16l3 3 M19 5l-3 3 M8 16l-3 3 M12 6a6 6 0 1 0 0 12a6 6 0 1 0 0-12',db:'M3 5a9 3 0 1 0 18 0a9 3 0 1 0-18 0 M3 5v14a9 3 0 0 0 18 0V5 M3 12a9 3 0 0 0 18 0',server:'M3 3h18v7H3z M3 14h18v7H3z M6 6h2 M6 17h2 M12 6h6 M12 17h6',chip:'M5 5h14v14H5z M9 9h6v6H9z M8 1v4 M16 1v4 M8 19v4 M16 19v4 M1 8h4 M1 16h4 M19 8h4 M19 16h4',lock:'M5 10h14v12H5z M8 10V6a4 4 0 0 1 8 0v4 M12 14v4',chain:'M2 3h8v8H2z M14 13h8v8h-8z M10 7h8v6 M6 11v6h8',search:'M10 3a7 7 0 1 0 0 14a7 7 0 1 0 0-14 M15 15l7 7'}

type Edge = [string,string,string,string?]

const edges: Edge[] = [
  ['meter','mqtt','M182 142H210'],
  ['mqtt','worker','M285 175V190'],
  ['worker','influx','M285 255V350'],
  ['worker','pg','M210 223H195V512H210','auditline'],
  ['csv','api','M182 292H400'],
  ['selector','api','M485 175V260','control'],
  ['api','gate','M485 325V350','control'],
  ['gate','router','M485 415V440','control'],
  ['pg','api','M360 512H376V310H400','auditline'],
  ['influx','emissions','M360 382H368V49H635V177H650','auditline'],

  ...data.slice(9,15).flatMap(([id,,y],i):Edge[]=>[
    ['router',id,
      `M570 ${449+i*9}H${590+i*9}V${y+31}H650`,'control'],
    [id,'result',
      `M885 ${y+31}H${900+i*8}V${84+i*8}H960`]
  ]),

  ['result','assessment','M1180 103H1200V275H1180'],
  ['standards','assessment','M1070 220V244'],
  ['assessment','qwen','M1070 306V330'],
  ['qwen','validation','M1070 392V416'],
  ['validation','report','M1180 447H1210V329H1240'],
  ['validation','analysis_store','M1180 447H1240','auditline'],
  ['result','pg','M1180 103H1220V565H285V545','auditline']
]

function NodeLabel({
  x, y, width, value, kind
}: {
  x: number
  y: number
  width: number
  value: string
  kind: 'v4-name' | 'v4-sub'
}) {
  const estimated = value.length *
    (kind === 'v4-name' ? 8.5 : 6.5)

  return <text
    x={x}
    y={y}
    className={kind}
    textLength={estimated > width ? width : undefined}
    lengthAdjust="spacingAndGlyphs"
  >{value}</text>
}

export default function ProcessingArchitecture({
  phase,engine,filename,recorded,failed,onModuleSelect,trace
}:Props){
  const [selected,setSelected] = useState<string|null>(null)
  function selectNode(id: string){
    setSelected(id)
    const modules = [
      'ledger','emissions','assurance',
      'claims','quality','compliance'
    ]
    if(modules.includes(id)){
      onModuleSelect(id==='claims'?'greenwashing':id)
    }
  }

  const detail = data.find(n=>n[0]===selected)
  const target = engine==='greenwashing'?'claims':engine

  const planning = phase==='Preparing verification'
  const waiting = phase==='Awaiting approval'
  const executing = phase==='Executing verification'
  const thinking = phase==='Thinking'
  const analyzing = phase==='Analyzing evidence'
  const completed = recorded&&!failed&&phase==='Result recorded'

  const [step,setStep] = useState(0)
  const [replayId,setReplayId] = useState(0)
  const count = trace?.length ?? 0
  const route = ['csv','api','gate','router',target,'result','pg']
  const total = count + 6

  useEffect(()=>{
    setStep(0)
    if(!completed)return
    let cursor = 0
    const timer = window.setInterval(()=>{
      cursor++
      setStep(cursor)
      if(cursor>=total)window.clearInterval(timer)
    },900)
    return ()=>window.clearInterval(timer)
  },[completed,trace,total,replayId])

  const replaying = completed && step<total
  const position = step<4 ? step :
    step<4+count ? 4 :
    step===4+count ? 5 : 6

  const active = new Set<string>(
    replaying ? [route[position]] :
    planning ? ['csv','api','selector'] :
    waiting ? ['gate'] :
    executing ? ['router',target] :
    analyzing ? ['assessment','standards','qwen','validation'] :
    thinking ? ['api'] : []
  )

  const done = new Set<string>(
    completed ? route.slice(0,replaying?position:7) : []
  )

  const event = replaying && step>=4 && step<4+count
    ? trace?.[step-4] : undefined

  const descriptions: Record<string,string> = {
    csv: 'Supporting evidence enters the verification workflow.',
    api: 'The authenticated API receives the evidence.',
    gate: 'Authorization and approval are checked.',
    router: 'The approved workflow is routed to its verification engine.',
    result: 'The verification outcome is assembled.',
    pg: 'Evidence, findings and audit history are preserved.',
    evidence_integrity: 'A SHA-256 fingerprint identifies the submitted evidence.',
    schema_validation: 'Required evidence fields and formats are checked.',
    emissions_calculation: 'Activity data is multiplied by its emissions factor.',
    claim_comparison: 'Calculated and reported emissions are compared.',
    assurance_review: 'Source authenticity and independent assurance require review.',
    ml_estimation: 'The machine learning model estimates freight emissions.',
    baseline_comparison: 'The model estimate is compared with a conventional baseline.',
    uncertainty_assessment: 'The estimated uncertainty range is recorded.',
    ledger_inspection: 'Carbon credit records are inspected through Hyperledger Fabric.',
    allocation_reconciliation: 'Issued credits are checked against approved allocation.',
    external_assurance: 'External certification requires independent confirmation.',
    evidence_retrieval: 'The stored evidence snapshot is retrieved.',
    cryptographic_verification: 'The digital signature and evidence integrity are checked.',
    independent_assurance: 'Independent auditor confirmation remains separate.',
    nlp_claim_extraction: 'The sustainability claim is extracted using NLP.',
    claim_evidence_comparison: 'The claim is compared with recorded emissions.',
    ml_inconsistency_detection: 'Machine learning screens for inconsistencies.',
    industry_benchmarking: 'Performance is compared with reference peer data.',
    human_review: 'The screening result requires human assessment.',
    quality_report_retrieval: 'The recorded security and quality report is retrieved.',
    current_build_verification: 'Fresh tests are required to verify the current build.',
    snapshot_integrity: 'The stored evidence snapshot is checked for integrity.',
    regulatory_register_review: 'Recorded regulatory references are examined.',
    disclosure_readiness: 'Available and missing disclosure evidence is assessed.',
    legal_applicability_review: 'Legal applicability requires human review.'
  }

  const tone = event?.status==='flagged'||event?.status==='failed'
    ? 'flagged'
    : event?.status==='pending'||waiting
      ? 'pending' : 'normal'

  const message = event
    ? `${event.stage.replaceAll('_',' ')} — ${event.status}`
    : replaying
      ? data.find(n=>n[0]===route[position])?.[5] ?? ''
      : phase

  const explanation = event
    ? descriptions[event.stage] ?? 'Recorded verification stage.'
    : replaying
      ? descriptions[route[position]] ?? 'Selected verification engine.'
      : completed
        ? 'Verification record available below.'
        : analyzing
          ? 'Intelligence request in progress; individual internal stages are not live telemetry.'
          : 'Select a workflow and provide supporting evidence.'

  return <section className={`v4-architecture replay-${tone}`}>
    <div className="execution-indicator" role="status">
      <small>{replaying?'RECORDED EXECUTION REPLAY':'WORKFLOW STATUS'}</small>
      <div className="replay-description">
        <strong>{message}</strong>
        <span>{explanation}</span>
      </div>
      {completed&&<button className="replay-button"
        onClick={()=>{setStep(0);setReplayId(v=>v+1)}}>
        Replay
      </button>}
    </div>
    <svg className="veridian-topology" viewBox="0 0 1495 595"
      preserveAspectRatio="xMidYMid meet"
      aria-label="Interactive system workflow">

      <defs>
        <marker id="v4-arrow" viewBox="0 0 10 10"
          refX="9" refY="5" markerWidth="5"
          markerHeight="5" orient="auto">
          <path d="M0 0L10 5L0 10Z" fill="#91ad9a"/>
        </marker>
      </defs>

      {[
        [24,'01  EVIDENCE'],
        [210,'02  DATA SERVICES'],
        [400,'03  CONTROL'],
        [650,'04  VERIFICATION'],
        [960,'05  INTELLIGENCE'],
        [1240,'06  REPORTING']
      ].map(([x,label])=>
        <text key={label} x={x} y="28"
          className="v4-stage">{label}</text>
      )}

      <rect x="387" y="88" width="196" height="430"
        rx="14" fill="#f8faf8" stroke="#d9e4dc"
        strokeDasharray="4 5"/>


      <rect x="944" y="50" width="252" height="446"
        rx="8" className="engineering-boundary"/>

      <text x="956" y="63" className="engineering-boundary-label">
        GROUNDED INTELLIGENCE
      </text>

      <rect x="1230" y="266" width="250" height="232"
        rx="8" className="engineering-boundary"/>

      <text x="1240" y="281" className="engineering-boundary-label">
        REVIEW &amp; PERSISTENCE
      </text>

      {edges.map(([a,b,d,kind],i)=>
        <path key={i} d={d}
          className={[
            'v4-edge',kind||'',
            ((active.has(a)&&active.has(b))||(done.has(a)&&active.has(b)))?'running':'',
            done.has(a)&&done.has(b)?'completed':'',
            selected===a||selected===b?'inspected':''
          ].join(' ')}/>
      )}

      <text x="430" y="581" className="v4-stage">
        PERSISTENT EVIDENCE &amp; AUDIT TRAIL
      </text>


      <g className="engineering-protocols">
        <text x="195" y="132" textAnchor="middle">MQTT</text>
        <text x="290" y="282" textAnchor="middle">REST / CSV</text>
        <text x="300" y="337">Write</text>
        <text x="310" y="560">SQL</text>
        <text x="1082" y="320">Grounded context</text>
        <text x="1082" y="406">Validated output</text>
      </g>

      {data.map(([id,x,y,w,h,name,sub,icon])=>
        <g key={id} role="button" tabIndex={0}
          aria-label={name}
          data-id={id}
          className={[
            'v4-node',
            selected===id?'selected':'',
            active.has(id)?'running':'',
            done.has(id)?'completed':'',
            waiting&&id==='gate'?'waiting':''
          ].join(' ')}
          onClick={()=>selectNode(id)}
          onKeyDown={e=>{
            if(e.key==='Enter'||e.key===' '){
              e.preventDefault()
              selectNode(id)
            }
          }}>
          <rect x={x} y={y} width={w} height={h} rx="5"/>
          <path d={symbols[icon]}
            transform={`translate(${x+12} ${y+19})`}
            className="v4-symbol"/>
          <title>{name} — {sub}</title>
          <NodeLabel x={x+43} y={y+25}
            width={w-53} value={name} kind="v4-name"/>
          <NodeLabel x={x+43} y={y+43}
            width={w-53} value={sub} kind="v4-sub"/>
        </g>
      )}
    </svg>

    <div className="engineering-legend">
      <span><i/> Data flow</span>
      <span><i className="control"/> Authorized control</span>
      <span><i className="audit"/> Persistence</span>
      <span><i className="active"/> Selected path</span>
      <small>Click any component to inspect</small>
    </div>

    {detail&&<aside className="v4-inspection">
      <button aria-label="Close details"
        onClick={()=>setSelected(null)}>×</button>
      <strong>{detail[5]}</strong>
      <p>{detail[8]}</p>

      {selected==='ledger'&&
        <div className="fabric-inspection">
          <small>DEPLOYED FABRIC NETWORK</small>
          <div>Gateway · Unix socket</div>
          <div className="fabric-organizations">
            <section>
              <b>Organization 1</b>
              <span>Peer 0</span>
              <span>Carboncredit 1.3</span>
              <span>Certificate authority</span>
            </section>
            <section>
              <b>Organization 2</b>
              <span>Peer 0</span>
              <span>Carboncredit 1.3</span>
              <span>Certificate authority</span>
            </section>
          </div>
          <div>Ordering service · Orderer CA</div>
          <small>
            Deployment topology, not live transaction telemetry.
          </small>
        </div>}

      {selected===target && trace && trace.length>0 &&
        <div className="engineering-trace">
          <small>RECORDED ENGINE EVENTS</small>
          {trace.map((event,i)=>
            <div key={i}>
              <b>{event.stage.replaceAll('_',' ')}</b>
              <span>{event.status} · {event.duration_ms} ms</span>
            </div>
          )}
        </div>}

      {selected==='csv'&&filename&&<small>{filename}</small>}
    </aside>}
  </section>
}
