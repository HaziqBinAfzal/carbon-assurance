import { services, probe, fields, scalar } from './topologyProbes'
import { examDomains } from '../../core/examDomains'
import type { Reading } from './topologyProbes'
import './TopologyRefinement.css'
import { useState, useEffect } from 'react'
import type { IntelligenceAnalysis, TraceEvent } from '../../core/api'

type Props = {
  onModuleSelect: (engine: string) => void
  trace?: TraceEvent[]
  analysis?: IntelligenceAnalysis | null
  onOpenStandards?: () => void
  phase: string
  engine: string
  filename?: string
  recorded: boolean
  failed: boolean
}

type Node = [string,number,number,number,number,string,string,string,string]

const data: Node[] = [
  ["meter", 24, 110, 158, 65, "Simulated meters", "Electricity · gas", "meter", "Simulated electricity and gas meters publish activity readings through MQTT."],
  ["csv", 24, 260, 158, 65, "Evidence upload", "CSV · workflow input", "file", "Evidence uploads enter the authenticated API."],
  ["mqtt", 210, 110, 150, 65, "MQTT broker", "Telemetry transport", "network", "Receives simulated meter messages."],
  ["worker", 210, 190, 150, 65, "Ingestion worker", "Validate · persist", "gear", "Validates telemetry and synchronizes storage."],
  ["influx", 210, 380, 150, 65, "InfluxDB", "Telemetry time series", "db", "Receives telemetry points from the ingestion pipeline. The collection database records delivery flags; those are not a direct availability check of InfluxDB."],
  ["api", 400, 110, 170, 65, "FastAPI", "REST · authenticated", "server", "Enforces authentication and routes supported requests."],
  ["selector", 400, 200, 170, 65, "Workflow selection", "Deterministic plan", "chip", "Selects a registered verification workflow without an LLM."],
  ["gate", 400, 290, 170, 65, "Authorization", "Confirmation · RBAC", "lock", "Checks scoped confirmation before execution."],
  ["router", 400, 380, 170, 65, "Execution router", "Approved execution", "network", "Dispatches the approved workflow to the selected engine."],
  ["ledger", 650, 72, 235, 62, "Carbon credit verification", "Hyperledger Fabric · 1.3", "chain", "Uses the Fabric gateway over a Unix socket. The deployed network includes Org1 and Org2 peers, carboncredit chaincode on both peers, an ordering service and three certificate authorities. Inspects lifecycle, allocation and peer consistency."],
  ["emissions", 650, 146, 235, 62, "Emissions verification", "Scope 1/2 · TensorFlow S3", "meter", "Deterministic Scope 1 and Scope 2 calculations, plus machine learning estimates for supported Scope 3 evidence."],
  ["assurance", 650, 220, 235, 62, "Evidence & audit", "SHA-256 · Ed25519", "lock", "Checks evidence fingerprints and digital signatures. Cryptographic integrity does not establish independent assurance."],
  ["claims", 650, 294, 235, 62, "Greenwashing engine", "NLP · ML · benchmarks", "search", "Extracts sustainability claims and compares them against available evidence and reference benchmarks."],
  ["quality", 650, 368, 235, 62, "DevSecOps", "CI/CD · quality evidence", "gear", "Inspects recorded testing and security evidence. Historical results do not prove current build quality."],
  ["compliance", 650, 442, 235, 62, "Regulatory readiness", "Disclosure · applicability", "file", "Assesses available disclosure evidence and readiness. Legal applicability requires human review."],
  ["result", 960, 72, 220, 62, "Verification result", "Recorded outcome · trace", "file", "Records the selected workflow outcome."],
  ["report", 1240, 240, 230, 62, "Verification report", "Findings · actions · review", "file", "Presents verified findings, standards guidance, limitations and recommended corrective actions. Human review remains required."],
  ["pg", 1240, 416, 230, 62, "Verification DB", "PostgreSQL · audit", "db", "Persistent verification database for authorized workflow runs and their analyses. The readiness endpoint checks database connectivity; it is not proof of individual record persistence."],
  ["standards", 960, 152, 220, 90, "Standards references", "GHG · TCFD · SEC · CSRD", "file", "The backend selects candidate guidance and source metadata for the workflow. References may support a technical control or disclosure-readiness comparison; they do not establish mandatory applicability or formal conformance."],
  ["assessment", 960, 258, 220, 62, "Evidence assessment", "Controls · mapping · comparison", "gear", "Deterministic controls, candidate requirement mapping and evidence comparisons are generated from the recorded result. Standards context supports the assessment; recorded findings are not a formal compliance determination."],
  ["qwen", 960, 336, 220, 62, "Advisory synthesis", "Qwen 3.5 4B / fallback", "chip", "Configured local model assistance may prioritize allowed findings and guidance. A deterministic fallback is available. The actual recorded analysis status determines whether model assistance was used."],
  ["validation", 960, 414, 220, 62, "Integrity & validation", "Result binding · output checks", "lock", "Validates permitted model output and binds analysis to the original verification result."],
  ["collection_pg", 210, 285, 150, 62, "Collection DB", "PostgreSQL · events", "db", "Separate collection database holding simulated meter events and delivery flags. The authenticated collection overview reads this database; it does not prove broker or time-series database health."],
  ["collection_analytics", 210, 455, 150, 54, "Analytics workers", "Anomaly · ESG", "gear", "Separate collection workers read persisted activity evidence for anomaly assessment and ESG aggregation. These are not the same as the selected verification engine."],
  ["audit_workspace", 1240, 330, 230, 62, "Audit workspace", "Evidence · reviewer decisions", "lock", "The integrated audit workspace reads authorized reporting-period evidence and supports permitted independent reviewer decisions. Access to evidence does not grant independent assurance."]
]
const symbols: Record<string,string> = {meter:'M2 18V7h20v11z M6 14a6 6 0 0 1 12 0 M12 14l4-5',file:'M5 2h10l5 5v15H5z M15 2v6h5 M8 12h9 M8 16h9',network:'M3 3h6v6H3z M15 15h6v6h-6z M15 3h6v6h-6z M9 6h6 M6 9v9h9',gear:'M12 2v4 M12 18v4 M2 12h4 M18 12h4 M5 5l3 3 M16 16l3 3 M19 5l-3 3 M8 16l-3 3 M12 6a6 6 0 1 0 0 12a6 6 0 1 0 0-12',db:'M3 5a9 3 0 1 0 18 0a9 3 0 1 0-18 0 M3 5v14a9 3 0 0 0 18 0V5 M3 12a9 3 0 0 0 18 0',server:'M3 3h18v7H3z M3 14h18v7H3z M6 6h2 M6 17h2 M12 6h6 M12 17h6',chip:'M5 5h14v14H5z M9 9h6v6H9z M8 1v4 M16 1v4 M8 19v4 M16 19v4 M1 8h4 M1 16h4 M19 8h4 M19 16h4',lock:'M5 10h14v12H5z M8 10V6a4 4 0 0 1 8 0v4 M12 14v4',chain:'M2 3h8v8H2z M14 13h8v8h-8z M10 7h8v6 M6 11v6h8',search:'M10 3a7 7 0 1 0 0 14a7 7 0 1 0 0-14 M15 15l7 7'}

type Edge = [string,string,string,string?]

const engineIds = ['ledger','emissions','assurance','claims','quality','compliance']
const edges: Edge[] = [
  ['meter','mqtt','M182 142H210'],
  ['mqtt','worker','M285 175V190'],
  ['worker','collection_pg','M285 255V285','auditline'],
  ['worker','influx','M360 223H367V412H360','auditline'],
  ['collection_pg','collection_analytics','M210 316H199V482H210','auditline'],
  ['collection_pg','api','M360 316H377V155H400','auditline'],
  ['csv','api','M182 292H190V267H382V142H400'],
  ['api','selector','M485 175V200','control'],
  ['selector','gate','M485 265V290','control'],
  ['gate','router','M485 355V380','control'],
  ...data.filter(([id])=>engineIds.includes(id)).flatMap(([id,,y],i):Edge[]=>[
    ['router',id,`
      M570 ${389+i*9}H${590+i*9}V${y+31}H650`,'control'],
    [id,'result',`M885 ${y+31}H${900+i*8}V${84+i*8}H960`]
  ]),
  ['result','assessment','M1180 103H1205V289H1180'],
  ['standards','assessment','M1070 242V258'],
  ['assessment','qwen','M1070 320V336'],
  ['qwen','validation','M1070 398V414'],
  ['validation','report','M1180 445H1210V271H1240'],
  ['pg','audit_workspace','M1355 416V392','auditline'],
  ['validation','pg','M1180 445H1240','auditline'],
  ['result','pg','M1180 103H1220V457H1240','auditline']
]

const frameworks = [
  {key:'ghg',name:'GHG Protocol',ids:['GHG-CORPORATE','GHG-SCOPE2','GHG-SCOPE3'],
    description:'Accounting for direct, purchased-energy and value-chain emissions. carbon-assurance recalculates supported activities and compares the result with reported emissions or a labeled estimation baseline.'},
  {key:'tcfd',name:'TCFD',ids:['TCFD'],
    description:'Disclosure guidance organized around governance, strategy, risk management, and metrics and targets. carbon-assurance reviews the available disclosure evidence and identifies gaps.'},
  {key:'sec',name:'SEC climate',ids:['SEC-CLIMATE'],
    description:'Regulatory monitoring and historical climate-disclosure readiness. carbon-assurance records source status and checks available evidence; current obligations and applicability require review.'},
  {key:'csrd',name:'EU CSRD',ids:['EU-CSRD'],
    description:'Sustainability reporting and applicability monitoring. carbon-assurance screens available disclosures and evidence, without determining legal obligations or granting assurance.'},
] as const

type FrameworkKey = typeof frameworks[number]['key']
type View = 'overview' | 'system' | 'execution' | 'deployment'

function readable(value: string) {
  return value.replaceAll('_',' ')
}

function StandardsInspector({analysis,framework,setFramework}: {
  analysis?: IntelligenceAnalysis | null
  framework: FrameworkKey
  setFramework: (key: FrameworkKey)=>void
}) {
  const selectedFramework = frameworks.find(item=>item.key===framework)!
  const matches = (source: string) =>
    selectedFramework.ids.some(id=>id===source)
  const mapping = analysis?.assessment.requirement_mapping
  const rows = (mapping?.mappings ?? []).filter(row=>
    row.references.some(ref=>matches(ref.source_id)))
  const citations = (analysis?.intelligence.standards_interpretation?.citations ?? [])
    .filter(ref=>matches(ref.source_id))
  return <div className="topology-standard-inspector">
    <div className="topology-tabs" aria-label="Standards framework">
      {frameworks.map(item=><button type="button" key={item.key}
        aria-pressed={framework===item.key} onClick={()=>setFramework(item.key)}>
        {item.name}
      </button>)}
    </div>
    <p>{selectedFramework.description}</p>
    {!analysis ? <p>Run a verification to inspect its actual candidate references and technical findings.</p> : <>
      <p><b>{readable(analysis.workflow)}</b> · {rows.length} controls with candidate references for this framework.</p>
      {rows.map(row=><details key={row.control_id} className="topology-reference">
        <summary>{row.control_name} — {readable(row.technical_status)}</summary>
        <p>{row.technical_finding}</p>
        {row.corrective_action && <p><b>Next step:</b> {row.corrective_action}</p>}
        {row.references.filter(ref=>matches(ref.source_id)).map(ref=>
          <div className="topology-reference-item" key={ref.passage_id}>
            <b>{ref.document_version} · {ref.section}</b>
            <span>{ref.passage_id} · passage review: {readable(ref.passage_review_status)}</span>
            <span>Relationship review: {readable(ref.relationship_review_status)} · clause assessment: {readable(ref.clause_assessment)}</span>
            {ref.source_url.startsWith('https://') && <a href={ref.source_url}
              target="_blank" rel="noreferrer">Source publication</a>}
          </div>)}
      </details>)}
      {!rows.length && <p>No explicit candidate control mapping for this framework in the recorded result. This does not mean it is inapplicable.</p>}
      {citations.length>0 && <details className="topology-reference">
        <summary>{citations.length} recorded guidance citations</summary>
        {citations.map(ref=><div className="topology-reference-item" key={ref.passage_id}>
          <b>{ref.document_version} · {ref.section}</b>
          <span>{ref.passage_id} · {readable(ref.review_status)}</span>
        </div>)}
      </details>}
      <p>Legal compliance: {readable(analysis.legal_compliance)} · Independent assurance: {readable(analysis.independent_assurance)}.</p>
    </>}
  </div>
}

function recordedComparisonCount(analysis?: IntelligenceAnalysis | null) {
  const value = (analysis?.assessment as {evidence_comparison?: unknown} | undefined)?.evidence_comparison
  if (!value || typeof value!=='object') return null
  const rows = (value as {comparisons?: unknown}).comparisons
  return Array.isArray(rows) ? rows.length : null
}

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
  phase,engine,filename,recorded,failed,onModuleSelect,trace,analysis,onOpenStandards
}:Props){
  const [selected,setSelected] = useState<string|null>(null)
  const [view,setView] = useState<View>('overview')
  const [framework,setFramework] = useState<FrameworkKey>('ghg')
  const [step,setStep] = useState(0)
  const count = trace?.length ?? 0
  useEffect(()=>setStep(0),[trace])
  useEffect(()=>{
    if(selected)document.querySelector('.v4-inspection')?.scrollIntoView({block:'nearest',behavior:'instant'})
  },[selected])

  const [health,setHealth] =
    useState<Record<string,Reading>>({})

  const [refresh,setRefresh] = useState(0)
  const [checking,setChecking] = useState(false)

  useEffect(()=>{
    const controller = new AbortController()
    let timer: ReturnType<typeof setTimeout>

    async function update(){
      setChecking(true)

      const values = await Promise.all(
        services.map(async service =>
          [service.id, await probe(
            service,controller.signal
          )] as const
        )
      )

      if(controller.signal.aborted)return

      setHealth(Object.fromEntries(values))
      setChecking(false)

      timer = setTimeout(update,15000)
    }

    void update()

    return ()=>{
      controller.abort()
      clearTimeout(timer)
    }
  },[refresh])

  const bindings: Record<string,string> = {
    api:'api',
    pg:'database',
    collection_pg:'collection',
    ledger:'fabric',
    standards:'standards'
  }

  const current = selected
    ? health[bindings[selected] ?? '']
    : undefined

  const colors: Record<string,string> = {
    online:'#398562',
    degraded:'#c28a42',
    unavailable:'#bd5048',
    unknown:'#a4b0a8'
  }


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

  const index = Math.min(step,Math.max(0,count-1))
  const event = view==='execution' && recorded ? trace?.[index] : undefined
  // Highlight only the client-reported phase or selected engine. No synthetic replay.
  const active = new Set<string>(
    view==='deployment' ? [] :
    event ? [target] :
    planning ? ['api','selector'] :
    waiting ? ['gate'] :
    executing ? ['router',target] :
    analyzing ? ['assessment'] :
    thinking ? ['api'] : []
  )
  const done = new Set<string>(completed && view!=='deployment' ? [target,'result'] : [])
  const comparisonCount = recordedComparisonCount(analysis)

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
    ? `${readable(event.stage)} — ${readable(event.status)}`
    : phase
  const explanation = event
    ? descriptions[event.stage] ?? 'Recorded verification stage.'
    : completed
      ? 'A verification outcome is available. Select Execution flow to inspect its stored stages.'
      : analyzing
        ? 'Analysis request in progress. Internal stages are not streamed.'
        : 'Choose a component to inspect its purpose and available backend evidence.'

  return <section className={`v4-architecture topology-verified replay-${tone}`}>
    <div className="topology-tabs topology-view-tabs" aria-label="Architecture perspective">
      {([
        ['overview','Overview'],
        ['system','Detailed architecture'],
        ['execution','Execution flow'],
        ['deployment','Deployment & security']
      ] as const).map(([id,label])=><button type="button" key={id}
        aria-pressed={view===id} onClick={()=>{setView(id);setSelected(null)}}>
        {label}
      </button>)}
    </div>
    <div className="execution-indicator" role="status">
      <small>{event?'RECORDED ENGINE EVENT':'WORKFLOW STATUS'}</small>
      <div className="replay-description">
        <strong>{message}</strong>
        <span>{explanation}</span>
      </div>
      {view==='execution' && count>0 && <div className="topology-event-navigation">
        <button type="button" disabled={index===0} onClick={()=>setStep(index-1)}>Previous</button>
        <span>{index+1}/{count} · {trace?.[index]?.duration_ms} ms recorded</span>
        <button type="button" disabled={index>=count-1} onClick={()=>setStep(index+1)}>Next</button>
      </div>}
      {view==='execution' && !count && <small>No stored execution events for this view.</small>}
    </div>

    <div className="topology-live-strip">
      <span>
        <i className="topology-live-dot"/>
        {services.filter(item =>
          health[item.id]?.state==='online'
        ).length}/{services.length} endpoint checks passed
      </span>
      <small>Endpoint probes · 15s refresh</small>
      <button disabled={checking}
        onClick={()=>setRefresh(v=>v+1)}>
        {checking?'Checking…':'Refresh'}
      </button>
    </div>

    {view==='overview' ? <div className="topology-overview" aria-label="Simplified system architecture">
      <section className="topology-overview-stage">
        <h3>Evidence collection</h3>
        {['csv','meter','mqtt','influx','api','gate'].map(id=>{
          const node=data.find(n=>n[0]===id)!
          return <button key={id} type="button" aria-pressed={selected===id}
            onClick={()=>selectNode(id)} data-active={active.has(id)||done.has(id)}>
            <strong>{node[5]}</strong><span>{node[6]}</span>
          </button>
        })}
      </section>
      <span className="topology-overview-arrow" aria-hidden="true">→</span>
      <section className="topology-overview-stage topology-overview-engines">
        <h3>Verification engines</h3>
        {engineIds.map(id=>{
          const node=data.find(n=>n[0]===id)!
          return <button key={id} type="button" aria-pressed={selected===id}
            onClick={()=>selectNode(id)} data-active={active.has(id)||done.has(id)}>
            <strong>{({ledger:'Blockchain', emissions:'Emissions collection & validation', assurance:'Third-party audit', claims:'AI-driven ESG & greenwashing', quality:'DevSecOps', compliance:'Regulatory compliance'} as Record<string,string>)[id]}</strong>
            <span>{node[6]}</span>
          </button>
        })}
      </section>
      <span className="topology-overview-arrow" aria-hidden="true">→</span>
      <section className="topology-overview-stage">
        <h3>Assessment & reporting</h3>
        {['result','standards','assessment','qwen','report','audit_workspace'].map(id=>{
          const node=data.find(n=>n[0]===id)!
          return <button key={id} type="button" aria-pressed={selected===id}
            onClick={()=>selectNode(id)} data-active={active.has(id)||done.has(id)}>
            <strong>{node[5]}</strong><span>{node[6]}</span>
          </button>
        })}
      </section>
    </div> : <>
    <div className="topology-diagram-scroll" role="region" aria-label="Scrollable architecture diagram" tabIndex={0}>
    <svg className="veridian-topology" viewBox="0 0 1495 535"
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

      <rect x="387" y="88" width="196" height="380"
        rx="14" fill="#f8faf8" stroke="#d9e4dc"
        strokeDasharray="4 5"/>


      <rect x="944" y="50" width="252" height="446"
        rx="8" className="engineering-boundary"/>

      <text x="956" y="63" className="engineering-boundary-label">
        GROUNDED INTELLIGENCE
      </text>

      <rect x="1230" y="210" width="250" height="288"
        rx="8" className="engineering-boundary"/>

      <text x="1240" y="225" className="engineering-boundary-label">
        REVIEW &amp; PERSISTENCE
      </text>

      {edges.map(([a,b,d,kind],i)=>
        <path key={i} d={d} markerEnd="url(#v4-arrow)"
          className={[
            'v4-edge',kind||'',
            ((active.has(a)&&active.has(b))||(done.has(a)&&active.has(b)))?'running':'',
            done.has(a)&&done.has(b)?'completed':'',
            selected===a||selected===b?'inspected':''
          ].join(' ')}/>
      )}

      <text x="210" y="525" className="v4-stage">SIMULATED COLLECTION</text>
      <text x="650" y="525" className="v4-stage">SELECTED ENGINE ONLY</text>


      <g className="engineering-protocols">
        <text x="195" y="132" textAnchor="middle">MQTT</text>
        <text x="235" y="265">REST / CSV</text>
        <text x="373" y="252" transform="rotate(-90 373 252)">Read only</text>
        <text x="294" y="276">SQL</text>
        <text x="259" y="368">Time series</text>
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
          {id!=='standards' && <path d={symbols[icon]}
            transform={`translate(${x+12} ${y+19})`}
            className="v4-symbol"/>}

          <circle
            cx={x+w-10}
            cy={y+10}
            r="3.5"
            fill={colors[
              health[bindings[id] ?? '']?.state
              ?? 'unknown'
            ]}
            stroke="none"
          />
          <title>
            {name} — {sub} —
            {health[bindings[id] ?? '']?.state
              ? `Endpoint: ${health[bindings[id] ?? ''].state}`
              : 'No independent probe result'}
          </title>

          {id==='standards' ? <>
            <NodeLabel x={x+12} y={y+20} width={w-28}
              value={name} kind="v4-name"/>
            {frameworks.map((item,i)=>{
              const left=x+9+(i%2)*102
              const top=y+28+Math.floor(i/2)*24
              return <g key={item.key} className="topology-framework-label"
                onClick={event=>{event.stopPropagation();setFramework(item.key);selectNode(id)}}>
                <rect x={left} y={top} width={98} height={20} rx="3"/>
                <text x={left+49} y={top+14} textAnchor="middle">{item.name}</text>
              </g>
            })}
          </> : <>
            <NodeLabel x={x+43} y={y+25}
              width={w-53} value={name} kind="v4-name"/>
            <NodeLabel x={x+43} y={y+43}
              width={w-53} value={id==='qwen' && analysis
                ? analysis.intelligence.model ?? 'No model recorded'
                : sub} kind="v4-sub"/>
          </>}
        </g>
      )}
    </svg>
    </div>

    <div className="engineering-legend">
      <span><i/> Data flow</span>
      <span><i className="control"/> Authorized control</span>
      <span><i className="audit"/> Storage / read-only data</span>
      <span><i className="active"/> Selected / recorded engine</span>
      <small>
        Green dot: endpoint check passed · Grey: not probed
        · Amber: degraded · Red: unavailable
      </small>
    </div>

    </>}

    {view==='deployment' && <div className="topology-deployment">
      <strong>Runtime evidence</strong>
      <p>These are the application's existing backend probes. A successful endpoint is not a guarantee of every associated component.</p>
      <div className="topology-health-grid">
        {services.map(service=><div key={service.id}>
          <span>{({api:'Verification API',database:'Verification database',collection:'Collection overview',fabric:'Fabric gateway',ledger:'Ledger query',standards:'Regulatory source register'} as Record<string,string>)[service.id] ?? service.id}</span>
          <b style={{color:colors[health[service.id]?.state ?? 'unknown']}}>
            {health[service.id]?.state ?? 'not checked'}
          </b>
          <small>{health[service.id]?.latency==null?'No latency recorded':`${health[service.id]?.latency} ms`}</small>
        </div>)}
      </div>
      <details className="topology-reference">
        <summary>Implemented security and deployment boundaries</summary>
        <p>Authenticated FastAPI endpoints, scoped confirmation before execution, separate verification and collection databases, read-only collection access, and a Fabric gateway Unix socket. Verification and analysis records are accessed through authorized session/run routes.</p>
        <p>Docker security configuration, signing-key isolation, MQTT broker, InfluxDB, worker processes and Ollama require separate runtime checks. This diagram does not infer their health from unrelated endpoints.</p>
      </details>
    </div>}

    {detail&&<aside className="v4-inspection" aria-label="Selected module details">
      <button aria-label="Close details"
        onClick={()=>setSelected(null)}>×</button>
      <strong>{(selected && examDomains[selected]?.[0]) || detail[5]}</strong>
      <p>{detail[8]}</p>
      {selected && examDomains[selected] && <details className="topology-reference">
        <summary>Examination objectives and technology</summary>

        <p>{examDomains[selected][1]}</p>
        {selected==='claims' && <p>TensorFlow is used for freight estimation; ESG claims use separate ML and NLP models.</p>}
        <ol>{examDomains[selected][2].map(objective=><li key={objective}>{objective}</li>)}</ol>
        <p>These are target objectives, not a certification of completion. Review recorded evidence and operational checks below.</p>
      </details>}

      {selected==='standards' && <StandardsInspector analysis={analysis} framework={framework} setFramework={setFramework}/>}
      {selected==='assessment' && <div className="topology-record-summary">
        {analysis ? <>
          <p><b>{analysis.assessment.controls.length} recorded technical controls</b> · {comparisonCount===null?'No evidence comparison recorded':`${comparisonCount} recorded evidence comparisons`}</p>
          <p>Candidate mapped controls: {analysis.assessment.requirement_mapping
            ? `${analysis.assessment.requirement_mapping.candidate_mapped_control_count}/${analysis.assessment.requirement_mapping.control_count}`
            : 'No recorded mapping'}. See the verification report's Standards tab for the expected-versus-observed evidence.</p>
        </> : <p>No recorded assessment available for this workflow yet.</p>}
      </div>}
      {analysis && onOpenStandards && ['standards','assessment'].includes(selected ?? '') &&
        <button type="button" className="topology-report-link" onClick={onOpenStandards}>
          Open recorded standards comparison →
        </button>}
      {selected==='qwen' && <p>{analysis
        ? `Recorded advisory mode: ${readable(analysis.intelligence.status)}. Model: ${analysis.intelligence.model ?? 'none recorded'}.`
        : 'Model usage is not known before a recorded analysis is available.'}</p>}
      {selected==='validation' && analysis && <p className="topology-result-digest">
        Recorded verification result fingerprint: <code>{analysis.verification_result_sha256}</code>
      </p>}

      <section className="topology-probe-details">
        <small>OPERATIONAL EVIDENCE</small>

        {current ? <>
          <div>
            <span>{selected==='standards'?'Regulatory register endpoint':selected==='ledger'?'Fabric gateway endpoint':'Endpoint state'}</span>
            <b>{current.state}</b>
          </div>
          <div>
            <span>HTTP response latency</span>
            <b>{current.latency===null
              ? 'Not measured'
              : `${current.latency} ms`}</b>
          </div>
          <div>
            <span>Last checked</span>
            <b>{current.checked
              ? new Date(current.checked).toLocaleTimeString()
              : 'Not checked'}</b>
          </div>

          {current.data && fields(
            bindings[selected ?? ''],current.data
          ).map(([key,value])=>
            <div key={key}>
              <span>{key}</span>
              <b>{scalar(value)}</b>
            </div>
          )}
        </> : <p>
          No independent live probe for this component.
          Its description represents the implemented
          architecture, not a current health assertion.
        </p>}

        {['meter','mqtt','worker','influx','collection_analytics'].includes(
          selected ?? ''
        ) && health.collection?.data && <>
          <small>COLLECTION PIPELINE EVIDENCE</small>
          {fields(
            'collection',health.collection.data
          ).map(([key,value])=>
            <div key={key}>
              <span>{key}</span>
              <b>{scalar(value)}</b>
            </div>
          )}
          <p>
            Collection database evidence does not
            independently prove each service is online.
          </p>
        </>}

        {selected==='ledger' && health.ledger?.data &&
          <>
            <small>RECORDED LEDGER STATE</small>
            {fields('ledger',health.ledger.data)
              .map(([key,value])=>
                <div key={key}>
                  <span>{key}</span>
                  <b>{scalar(value)}</b>
                </div>
              )}
          </>
        }
      </section>



      {selected==='ledger'&&
        <div className="fabric-inspection">
          <small>CONFIGURED FABRIC NETWORK</small>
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
