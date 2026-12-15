import type { VerificationResult } from '../../core/api'
import { Donut, RadialGauge, numeric } from './RadialAnalytics'
import './WorkflowAnalytics.css'

const obj = (v:unknown):Record<string,unknown> =>
  v && typeof v === 'object'
    ? v as Record<string,unknown> : {}

const fmt = (v:unknown,digits=2) => {
  const n=numeric(v)
  return n===null ? 'Unavailable' :
    n.toLocaleString('en-US',{
      maximumFractionDigits:digits
    })
}

const display = (v:unknown) =>
  typeof v==='string' || typeof v==='number'
    ? String(v)
    : typeof v==='boolean'
      ? v?'Yes':'No'
      : 'Unavailable'

function Field({label,value}:{
  label:string
  value:unknown
}) {
  return <div className="wa-field">
    <span>{label}</span>
    <strong>{display(value)}</strong>
  </div>
}

function State({label,value}:{
  label:string
  value:unknown
}) {
  const state=value===true
    ? 'confirmed'
    : value===false
      ? 'negative'
      : 'unknown'

  return <div className="wa-state" data-state={state}>
    <span className="wa-state-icon">
      {state==='confirmed'?'✓':
        state==='negative'?'×':'—'}
    </span>
    <div>
      <strong>{label}</strong>
      <small>
        {state==='confirmed'?'Yes':
          state==='negative'?'No':'Unavailable'}
      </small>
    </div>
  </div>
}

function Panel({title,eyebrow,children}:{
  title:string
  eyebrow:string
  children:React.ReactNode
}) {
  return <article className="wa-panel">
    <small className="wa-eyebrow">{eyebrow}</small>
    <h4>{title}</h4>
    {children}
  </article>
}

function Ledger({result:r}:{
  result:VerificationResult
}) {
  const credit=obj(r.credit)
  const allocation=obj(r.allocation)
  const reconciliation=obj(
    r.test_registry_reconciliation
  )

  return <section className="wa-grid">

    <Panel
      eyebrow="LEDGER EVIDENCE"
      title="Credit quantity and allocation">

      <div className="wa-hero-number">
        <strong>{fmt(credit.quantityKgCO2e)}</strong>
        <span>kg CO₂e · recorded credit</span>
      </div>

      <Field label="Remaining allocation (kg)"
        value={allocation.remaining_quantity_kg}/>

      <Field label="Credit state"
        value={credit.status}/>

      <Field label="Current owner"
        value={credit.ownerMSP}/>

      <p className="wa-note">
        Credit quantity and remaining allocation are
        reported separately. Allocation capacity is
        not assumed to equal the credit quantity.
      </p>
    </Panel>

    <Panel
      eyebrow="DISTRIBUTED VERIFICATION"
      title="Ledger consistency">

      <div className="wa-ledger-diagram">
        <svg viewBox="0 0 340 220"
          role="img"
          aria-label="Conceptual multi-organization ledger architecture">

          <path d="M85 65 L170 157 L255 65"
            stroke="#a6b9ac"
            strokeWidth="2"
            fill="none"
            strokeDasharray="5 4"/>

          <path d="M85 65 H255"
            stroke="#a6b9ac"
            strokeWidth="2"
            strokeDasharray="5 4"/>

          {[85,255].map((x,i)=>
            <g key={i}>
              <circle cx={x} cy="65" r="37"
                fill="#edf4ef"
                stroke="#82a38e"/>
              <rect x={x-15} y="48"
                width="30" height="24"
                rx="4"
                fill="none"
                stroke="#397c58"
                strokeWidth="2"/>
              <path d={`M${x-10} 55 h20
                M${x-10} 62 h20`}
                stroke="#397c58"
                strokeWidth="1.5"/>
              <text x={x} y="116"
                textAnchor="middle"
                fontSize="11"
                fill="#173d2c">
                Organization {i+1}
              </text>
            </g>
          )}

          <circle cx="170" cy="157" r="39"
            fill="#173d2c"/>

          <path d="M155 157 l10 10 21 -23"
            fill="none"
            stroke="#c4ddcd"
            strokeWidth="2.5"/>

          <text x="170" y="211"
            textAnchor="middle"
            fontSize="11"
            fill="#173d2c">
            Ledger inspection
          </text>
        </svg>
      </div>

      <Field label="Recorded peer consistency"
        value={r.peer_consistency}/>

      <Field label="Test registry conflicts"
        value={reconciliation.conflict_count}/>

      <p className="wa-note">
        Architecture illustration, not live peer health.
        Credits are simulated. External certification
        and cross-registry uniqueness remain unverified.
      </p>
    </Panel>

  </section>
}

function Claims({result:r}:{
  result:VerificationResult
}) {
  const assessments=Array.isArray(r.ml_assessments)
    ? r.ml_assessments : []

  const inputs=obj(obj(assessments[0]).inputs)

  const claimed=numeric(inputs.claimed_change_pct)
  const actual=numeric(inputs.actual_change_pct)
  const discrepancy=numeric(inputs.discrepancy_pp)

  const maximum=Math.max(
    50,
    Math.ceil(Math.abs(discrepancy??0)/25)*25
  )

  const extent=Math.max(
    10,
    Math.abs(claimed??0),
    Math.abs(actual??0)
  )*1.15

  const x=(v:number)=>260+v/extent*200

  const rows=[
    {
      label:'Claimed change',
      value:claimed,
      color:'#92ab9b'
    },
    {
      label:'Actual change',
      value:actual,
      color:'#397c58'
    }
  ]

  return <section className="wa-grid">

    <Panel
      eyebrow="CLAIM CONSISTENCY"
      title="Recorded discrepancy">

      <RadialGauge
        value={discrepancy===null
          ? null : Math.abs(discrepancy)}
        maximum={maximum}
        unit=" pp"
        label="Absolute discrepancy"
        color="#b98539"/>

      <Field label="Signed discrepancy (pp)"
        value={fmt(discrepancy)}/>

      <Field label="Benchmark status"
        value={obj(r.benchmark).status}/>

      <p className="wa-note">
        Percentage-point difference, not a probability
        of greenwashing. Gauge range is for display.
      </p>
    </Panel>

    <Panel
      eyebrow="EVIDENCE COMPARISON"
      title="Claimed versus actual change">

      <svg className="wa-comparison"
        viewBox="0 0 520 230"
        role="img"
        aria-label={
          `Claimed change ${claimed??'unavailable'},
           actual change ${actual??'unavailable'} percent`
        }>

        {[-1,-.5,0,.5,1].map(v=>
          <g key={v}>
            <line
              x1={x(v*extent)}
              x2={x(v*extent)}
              y1="25" y2="180"
              stroke={v===0?'#819a89':'#e0e8e2'}
              strokeDasharray={v===0?'0':'3 4'}/>
            <text x={x(v*extent)} y="202"
              textAnchor="middle"
              fontSize="10"
              fill="#607568">
              {fmt(v*extent,1)}%
            </text>
          </g>
        )}

        {rows.map((row,i)=>
          <g key={row.label}>
            <text x="30" y={40+i*76}
              fontSize="12"
              fill="#173d2c">
              {row.label}: {fmt(row.value)}%
            </text>

            {row.value!==null &&
              <rect
                x={Math.min(x(0),x(row.value))}
                y={51+i*76}
                width={Math.abs(x(row.value)-x(0))}
                height="29"
                rx="4"
                fill={row.color}>
                <title>
                  {row.label}: {row.value}%
                </title>
              </rect>
            }
          </g>
        )}

        <text x="60" y="223"
          fontSize="10"
          fill="#607568">
          Reduction
        </text>

        <text x="460" y="223"
          textAnchor="end"
          fontSize="10"
          fill="#607568">
          Increase
        </text>
      </svg>

      <p className="wa-note">
        Based on the first recorded ML assessment.
        Synthetic model and benchmark evidence.
        This is screening, not a fraud determination.
      </p>
    </Panel>

  </section>
}

function Quality({result:r}:{
  result:VerificationResult
}) {
  const passed=numeric(
    obj(r.quality_report).stages_passed
  )

  const valid=passed!==null &&
    Number.isInteger(passed) &&
    passed>=0 && passed<=9

  return <section className="wa-grid">

    <Panel
      eyebrow="RECORDED QUALITY EVIDENCE"
      title="Quality gate distribution">

      <Donut
        segments={valid?[
          {
            label:'Recorded passed',
            value:passed,
            color:'#397c58'
          },
          {
            label:'Not recorded as passed',
            value:9-passed,
            color:'#a8b4ac'
          }
        ]:[]}
        center={valid?`${passed}/9`:'N/A'}
        caption="QUALITY GATES"/>

      <Field label="Recorded passed"
        value={valid?passed:'Unavailable'}/>

      <Field label="Other stages"
        value={valid?9-passed:'Unavailable'}/>

      <p className="wa-note">
        Historical nine-stage quality gate report.
        Individual gate identities are not inferred
        from aggregate counts.
      </p>
    </Panel>

    <Panel
      eyebrow="EXECUTION BOUNDARY"
      title="Current verification status">

      <State label="Tests executed now"
        value={r.tests_executed_now}/>

      <State label="Current build verified"
        value={r.current_build_verified}/>

      <Field label="Recorded workflow status"
        value={r.status}/>

      <p className="wa-note">
        Inspecting historical test evidence does
        not establish that the current build passed.
      </p>
    </Panel>

  </section>
}

function Assurance({result:r}:{
  result:VerificationResult
}) {
  const verified=obj(r.verification).verified

  return <section className="wa-grid">

    <Panel
      eyebrow="CRYPTOGRAPHIC EVIDENCE"
      title="Signature verification">

      <div className="wa-integrity-symbol"
        data-state={verified===true?'confirmed':
          verified===false?'negative':'unknown'}>

        <svg viewBox="0 0 220 220"
          role="img"
          aria-label={`Signature verification:
            ${display(verified)}`}>

          <circle cx="110" cy="110" r="94"
            fill="none"
            stroke="#c5d5ca"
            strokeDasharray="2 6"/>

          <circle cx="110" cy="110" r="76"
            fill="#f0f5f1"
            stroke="#91ad9b"/>

          <path d="M110 55 L151 72 V112
            Q151 146 110 168
            Q69 146 69 112 V72 Z"
            fill="none"
            stroke="currentColor"
            strokeWidth="3"/>

          {verified===true?
            <path d="M90 110 l14 14 28 -31"
              fill="none"
              stroke="currentColor"
              strokeWidth="5"
              strokeLinecap="round"
              strokeLinejoin="round"/>
            : <text x="110" y="126"
                fontSize="40"
                textAnchor="middle"
                fill="currentColor">
                {verified===false?'×':'?'}
              </text>
          }
        </svg>
      </div>

      <State label="Signature verification passed"
        value={verified}/>

      <Field label="Signature algorithm"
        value={r.algorithm}/>
    </Panel>

    <Panel
      eyebrow="ASSURANCE BOUNDARY"
      title="Evidence integrity">

      <State label="Evidence modified"
        value={r.evidence_mutated}/>

      <Field label="Independent assurance"
        value="Not granted"/>

      <Field label="Source authenticity"
        value="Requires independent verification"/>

      <p className="wa-note">
        Cryptographic verification can establish
        integrity against the recorded signature.
        It does not establish the truth of the
        original sustainability claim.
      </p>
    </Panel>

  </section>
}

function Regulatory({result:r}:{
  result:VerificationResult
}) {
  const assessment=obj(r.assessment)
  const counts=obj(assessment.counts)

  const entries=Object.entries(counts)
    .flatMap(([label,value])=>{
      const n=numeric(value)

      return n!==null &&
        Number.isInteger(n) && n>=0
        ? [{label,value:n}]
        : []
    })

  return <section className="wa-grid">

    <Panel
      eyebrow="DISCLOSURE READINESS"
      title="Recorded assessment distribution">

      {entries.length>0?
        <>
          <Donut
            segments={entries.map((e,i)=>({
              ...e,
              color:[
                '#397c58','#c49a51','#82958a',
                '#9eafbf','#b1a18d'
              ][i%5]
            }))}
            center={String(entries.reduce(
              (sum,e)=>sum+e.value,0
            ))}
            caption="ASSESSMENTS"/>

          {entries.map(e=>
            <Field key={e.label}
              label={e.label.replaceAll('_',' ')}
              value={e.value}/>
          )}
        </>
        : <p className="wa-note">
            Assessment distribution unavailable.
          </p>
      }

      <p className="wa-note">
        Recorded assessment categories.
        Not a legal compliance percentage.
      </p>
    </Panel>

    <Panel
      eyebrow="REGULATORY BOUNDARY"
      title="Evidence and applicability">

      <Field label="Reporting period"
        value={r.period_id}/>

      <State label="Snapshot integrity valid"
        value={assessment.snapshot_integrity_valid}/>

      <State label="Live regulatory status verified"
        value={r.live_regulatory_status_verified}/>

      <Field label="Legal compliance"
        value="Not determined"/>

      <Field label="Human review"
        value="Required"/>

      <p className="wa-note">
        Current legal applicability and regulatory
        requirements require qualified human review.
      </p>
    </Panel>

  </section>
}

export default function WorkflowAnalytics({
  result
}:{
  result:VerificationResult
}) {
  switch(result.workflow) {
    case 'carbon_credit_inspection':
      return <Ledger result={result}/>

    case 'greenwashing_claim_analysis':
      return <Claims result={result}/>

    case 'software_quality_review':
      return <Quality result={result}/>

    case 'evidence_assurance_review':
      return <Assurance result={result}/>

    case 'regulatory_readiness_review':
      return <Regulatory result={result}/>

    default:
      return null
  }
}
