import { useState } from 'react'
import WorkflowAnalytics from './WorkflowAnalytics'
import RequirementTraceability from './RequirementTraceability'
import { Donut, FreightAnalytics } from './RadialAnalytics'
import type { VerificationResult, IntelligenceAnalysis } from '../../core/api'
import OutcomeVisual from './OutcomeVisual'
import './ObservabilityDashboard.css'

type Props = {
  result: VerificationResult
  analysis: IntelligenceAnalysis | null
  openReport: () => void
}

const object = (v: unknown): Record<string, unknown> =>
  v && typeof v === 'object'
    ? v as Record<string, unknown>
    : {}

function number(v: unknown): number | null {
  if (typeof v !== 'number' && typeof v !== 'string')
    return null
  if (!String(v).trim()) return null
  const n = Number(v)
  return Number.isFinite(n) ? n : null
}

function format(v: unknown, digits = 2): string {
  const n = number(v)
  return n === null
    ? 'Unavailable'
    : n.toLocaleString('en-US', {
        minimumFractionDigits: digits,
        maximumFractionDigits: digits
      })
}

function Metric({label,value,unit,tone}: {
  label: string
  value: string
  unit?: string
  tone?: string
}) {
  return <article className="ob-metric" data-tone={tone}>
    <small>{label}</small>
    <strong>{value}</strong>
    {unit && <span>{unit}</span>}
  </article>
}


type DashboardMetric = {
  label: string
  value: string
  unit?: string
}

function display(v: unknown): string {
  if (v === null || v === undefined || v === '')
    return 'Unavailable'
  if (typeof v === 'boolean')
    return v ? 'Yes' : 'No'
  if (typeof v === 'string' || typeof v === 'number')
    return String(v).replace(/_/g, ' ')
  return 'Unavailable'
}

function WorkflowMetrics({result:r}:{
  result: VerificationResult
}) {
  let metrics: DashboardMetric[] = []

  const metric = (
    label:string,
    value:unknown,
    unit?:string,
    digits?:number
  ): DashboardMetric => ({
    label,
    value:digits===undefined
      ? display(value)
      : format(value,digits),
    unit
  })

  switch(r.workflow) {

    case 'scope3_freight_estimation': {
      const interval=object(r.prediction_interval)
      metrics=[
        metric('Estimated emissions',
          r.estimated_tco2e,'tCO₂e',4),
        metric('Baseline emissions',
          r.baseline_tco2e,'tCO₂e',4),
        metric('Lower estimate',
          interval.lower_tco2e,'tCO₂e',4),
        metric('Upper estimate',
          interval.upper_tco2e,'tCO₂e',4)
      ]
      break
    }

    case 'carbon_credit_inspection': {
      const credit=object(r.credit)
      const allocation=object(r.allocation)
      metrics=[
        metric('Credit quantity',
          credit.quantityKgCO2e,'kg CO₂e',2),
        metric('Credit status',credit.status),
        metric('Current owner',credit.ownerMSP),
        metric('Remaining allocation',
          allocation.remaining_quantity_kg,'kg',2)
      ]
      break
    }

    case 'evidence_assurance_review':
      metrics=[
        metric('Integrity verified',
          object(r.verification).verified),
        metric('Signature algorithm',r.algorithm),
        metric('Evidence modified',r.evidence_mutated),
        metric('Recorded outcome',r.status)
      ]
      break

    case 'greenwashing_claim_analysis': {
      const assessments=Array.isArray(r.ml_assessments)
        ? r.ml_assessments : []
      const inputs=object(object(assessments[0]).inputs)

      metrics=[
        metric('Claimed change',
          inputs.claimed_change_pct,'%',2),
        metric('Actual change',
          inputs.actual_change_pct,'%',2),
        metric('Discrepancy',
          inputs.discrepancy_pp,'percentage points',2),
        metric('Benchmark status',
          object(r.benchmark).status)
      ]
      break
    }

    case 'software_quality_review':
      metrics=[
        metric('Recorded stages passed',
          object(r.quality_report).stages_passed,
          'of 9 recorded stages',0),
        metric('Tests rerun',r.tests_executed_now),
        metric('Current build verified',
          r.current_build_verified),
        metric('Recorded outcome',r.status)
      ]
      break

    case 'regulatory_readiness_review':
      metrics=[
        metric('Reporting period',r.period_id),
        metric('Snapshot integrity',
          object(r.assessment).snapshot_integrity_valid),
        metric('Live status verified',
          r.live_regulatory_status_verified),
        metric('Recorded outcome',r.status)
      ]
      break
  }

  if(!metrics.length) return null

  return <div className="ob-kpis ob-workflow-kpis">
    {metrics.map(m=><Metric key={m.label} {...m}/>)}
  </div>
}

function Reconciliation({result:r}: {
  result: VerificationResult
}) {
  const rows = [
    {label:'Calculated',value:number(r.calculated_tco2e),color:'#397c58'},
    {label:'Reported',value:number(r.reported_tco2e),color:'#91ad9d'},
    {label:'Variance',value:number(r.difference_tco2e),color:'#c18a50'}
  ]

  const valid = rows.filter(x=>x.value!==null)
  const min = Math.min(0,...valid.map(x=>x.value!))
  const max = Math.max(0,...valid.map(x=>x.value!))
  const range = max-min || 1
  const y = (v:number)=>200-(v-min)/range*160
  const zero = y(0)

  return <article className="ob-panel ob-wide">
    <header>
      <h4>Emissions reconciliation</h4>
      <span>tCO₂e</span>
    </header>

    <svg viewBox="0 0 600 245"
      role="img"
      aria-label="Calculated and reported emissions comparison">

      {Array.from({length:5},(_,i)=>{
        const v=min+range*i/4
        return <g key={i}>
          <line x1="65" x2="580"
            y1={y(v)} y2={y(v)}
            stroke="#dce5df"/>
          <text x="55" y={y(v)+4}
            textAnchor="end"
            fontSize="11" fill="#607568">
            {format(v)}
          </text>
        </g>
      })}

      <line x1="65" x2="580"
        y1={zero} y2={zero}
        stroke="#81988a"/>

      {rows.map((row,i)=>{
        const x=115+i*170
        const v=row.value
        return <g key={row.label}>
          {v!==null && <>
            <rect x={x-34}
              y={Math.min(y(v),zero)}
              width="68"
              height={Math.abs(y(v)-zero)}
              rx="3" fill={row.color}/>
            <text x={x}
              y={v>=0?y(v)-9:y(v)+15}
              textAnchor="middle"
              fontSize="13" fill="#173d2c">
              {format(v)}
            </text>
          </>}
          <text x={x} y="230"
            textAnchor="middle"
            fontSize="12" fill="#607568">
            {row.label}
          </text>
        </g>
      })}
    </svg>

    <div className="ob-legend">
      {rows.map(row=><span key={row.label}>
        <i style={{background:row.color}}/>
        {row.label}: {format(row.value)}
      </span>)}
    </div>
  </article>
}

function ReportingRatio({result:r}:{
  result:VerificationResult
}) {
  const calculated=number(r.calculated_tco2e)
  const reported=number(r.reported_tco2e)

  const ratio=calculated!==null &&
    calculated>0 && reported!==null
    ? reported/calculated*100 : null

  const progress=ratio===null
    ? 0 : Math.max(0,Math.min(100,ratio))

  return <article className="ob-panel">
    <header>
      <h4>Reporting ratio</h4>
      <span>Reported / calculated</span>
    </header>

    <svg viewBox="0 0 240 150"
      role="img"
      aria-label="Reported to calculated emissions ratio">
      <path d="M30 120 A90 90 0 0 1 210 120"
        fill="none" stroke="#e5ece7"
        strokeWidth="15" strokeLinecap="round"/>

      {ratio!==null && <path
        d="M30 120 A90 90 0 0 1 210 120"
        pathLength="100"
        fill="none"
        stroke={ratio>100?'#c18a50':'#397c58'}
        strokeWidth="15"
        strokeLinecap="round"
        strokeDasharray={`${progress} 100`}/>}

      <text x="120" y="102"
        textAnchor="middle"
        fontSize="30" fill="#173d2c">
        {ratio===null?'N/A':`${format(ratio,1)}%`}
      </text>
      <text x="30" y="143"
        fontSize="10" fill="#607568">0%</text>
      <text x="210" y="143"
        textAnchor="end"
        fontSize="10" fill="#607568">100%</text>
    </svg>

    <p className="ob-note">
      Ratio only. Not an assurance or accuracy score.
      {ratio!==null && ratio>100 &&
        ' Reported emissions exceed calculated emissions.'}
    </p>
  </article>
}

function ControlDistribution({analysis}:{
  analysis: IntelligenceAnalysis | null
}) {
  const controls = analysis?.assessment.controls ?? []

  const statuses=[
    ['PASSED','Passed','#397c58'],
    ['FAILED','Failed','#b94d42'],
    ['REVIEW_REQUIRED','Review required','#c49a51'],
    ['MISSING_EVIDENCE','Missing evidence','#82958a'],
    ['NOT_ASSESSED','Not assessed','#c5cec8']
  ]

  const counts=statuses.map(([id,label,color])=>({
    id,label,color,
    count:controls.filter(c=>
      c.status===id
    ).length
  }))

  const unknown=controls.length-
    counts.reduce((sum,c)=>sum+c.count,0)

  if(unknown>0) counts.push({
    id:'UNKNOWN',
    label:'Other status',
    color:'#a8a8a8',
    count:unknown
  })

  return <article className="ob-panel">
    <header>
      <h4>Technical controls</h4>
      <span>{controls.length || '—'} controls</span>
    </header>

    {controls.length===0
      ? <p className="ob-note">
          Assessment data is not available.
        </p>
      : <>

        <Donut
          segments={counts.map(c=>({
            label:c.label,
            value:c.count,
            color:c.color
          }))}
          center={String(controls.length)}
          caption="CONTROLS"
        />

        <div className="ob-control-list">
          {counts.map(c=><div key={c.id}>
            <i style={{background:c.color}}/>
            <span>{c.label}</span>
            <strong>{c.count}</strong>
          </div>)}
        </div>
      </>}
  </article>
}


function EnergyIntelligence({result:r}:{
  result: VerificationResult
}) {
  const quantity=number(r.quantity_kwh)
  const factor=number(r.factor_kg_co2e_per_kwh)
  const calculated=number(r.calculated_tco2e)
  const reported=number(r.reported_tco2e)
  const variance=number(r.difference_tco2e)

  const [adjustment,setAdjustment]=useState(0)

  const scenarioFactor=factor===null
    ? null : factor*(1+adjustment/100)

  const scenarioEmissions=
    quantity!==null && scenarioFactor!==null
      ? quantity*scenarioFactor/1000 : null

  const scenarioGap=
    scenarioEmissions!==null && reported!==null
      ? scenarioEmissions-reported : null

  const breakEven=
    quantity!==null && quantity>0 && reported!==null
      ? reported*1000/quantity : null

  const gap=variance===null
    ? 'Comparison unavailable'
    : variance>0
      ? 'Understatement against supplied evidence'
      : variance<0
        ? 'Overstatement against supplied evidence'
        : 'No numerical discrepancy'

  return <div className="ob-enhanced-grid">

    <article className="ob-panel ob-full">
      <header>
        <h4>Emission calculation trace</h4>
        <span>Deterministic accounting</span>
      </header>

      <div className="ob-formula">
        <div>
          <small>Activity quantity</small>
          <strong>{format(quantity,2)}</strong>
          <span>kWh</span>
        </div>
        <b aria-hidden="true">×</b>
        <div>
          <small>Emission factor</small>
          <strong>{format(factor,4)}</strong>
          <span>kg CO₂e/kWh</span>
        </div>
        <b aria-hidden="true">÷</b>
        <div>
          <small>Unit conversion</small>
          <strong>1,000</strong>
          <span>kg per tonne</span>
        </div>
        <b aria-hidden="true">=</b>
        <div className="ob-formula-result">
          <small>Recorded calculation</small>
          <strong>{format(calculated,2)}</strong>
          <span>tCO₂e</span>
        </div>
      </div>

      <p className="ob-note">
        Activity quantity multiplied by the supplied
        emission factor, converted from kilograms to tonnes.
        This explains the calculation, not the authenticity
        of the supplied evidence.
      </p>
    </article>

    <article className="ob-panel">
      <header>
        <h4>Discrepancy intelligence</h4>
        <span>Recorded comparison</span>
      </header>

      <div className="ob-finding"
        data-tone={variance!==null && variance!==0
          ? 'warning':'neutral'}>
        <small>{gap}</small>
        <strong>{format(
          variance===null?null:Math.abs(variance),4
        )}</strong>
        <span>tCO₂e absolute difference</span>
      </div>

      <div className="ob-detail-row">
        <span>Signed difference</span>
        <strong>{format(variance,2)} tCO₂e</strong>
      </div>

      <div className="ob-detail-row">
        <span>Reported-equivalent factor</span>
        <strong>{format(breakEven,4)} kg CO₂e/kWh</strong>
      </div>

      <p className="ob-note">
        The reported-equivalent factor is the mathematical
        factor that would reproduce the reported emissions.
        It is not a recommended or authenticated factor.
      </p>
    </article>

    <article className="ob-panel">
      <header>
        <h4>Emission factor sensitivity</h4>
        <span>Hypothetical scenario</span>
      </header>

      {quantity!==null && factor!==null ? <>
        <div className="ob-scenario-heading">
          <span>Factor adjustment</span>
          <strong>
            {adjustment>0?'+':''}{adjustment}%
          </strong>
        </div>

        <input
          className="ob-slider"
          type="range"
          min={-50}
          max={50}
          step={1}
          value={adjustment}
          aria-label="Hypothetical emission factor adjustment"
          onChange={e=>setAdjustment(Number(e.target.value))}
        />

        <div className="ob-slider-labels">
          <span>−50%</span>
          <span>Original</span>
          <span>+50%</span>
        </div>

        <div className="ob-detail-row">
          <span>Scenario factor</span>
          <strong>{format(scenarioFactor,4)} kg CO₂e/kWh</strong>
        </div>

        <div className="ob-detail-row">
          <span>Scenario emissions</span>
          <strong>{format(scenarioEmissions,2)} tCO₂e</strong>
        </div>

        <div className="ob-detail-row">
          <span>Scenario reporting gap</span>
          <strong>{format(scenarioGap,2)} tCO₂e</strong>
        </div>

        <button className="ob-reset"
          onClick={()=>setAdjustment(0)}>
          Restore original factor
        </button>

        <p className="ob-note">
          Scenario calculations do not change the
          recorded verification result or its evidence.
          The adjustment range is illustrative,
          not a statistical uncertainty interval.
        </p>
      </> : <p className="ob-note">
        Required activity data is unavailable.
      </p>}
    </article>

  </div>
}

function ControlIntelligence({analysis}:{
  analysis: IntelligenceAnalysis | null
}) {
  const controls=analysis?.assessment.controls ?? []
  const actions=controls.filter(c=>c.corrective_action)

  const passed=controls.filter(c=>c.status==='PASSED')
  const failed=controls.filter(c=>c.status==='FAILED')
  const outstanding=controls.filter(c=>
    c.status!=='PASSED' && c.status!=='FAILED'
  )

  const statusLabel=(status:string)=>{
    const labels:Record<string,string>={
      PASSED:'Passed',
      FAILED:'Discrepancy identified',
      REVIEW_REQUIRED:'Needs review',
      MISSING_EVIDENCE:'Evidence needed',
      NOT_ASSESSED:'Not yet assessed'
    }
    return labels[status] ??
      status.replaceAll('_',' ').toLowerCase()
  }

  const orderedActions=[...actions].sort((a,b)=>{
    const priority=(status:string)=>
      status==='FAILED'?0:
      status==='MISSING_EVIDENCE'?1:
      status==='REVIEW_REQUIRED'?2:3

    return priority(a.status)-priority(b.status)
  })

  return <div className="ob-enhanced-grid">

    <article className="ob-panel ob-full">
      <header>
        <h4>What did VERIDIAN discover?</h4>
        <span>Technical assessment</span>
      </header>

      {!controls.length
        ? <p className="ob-explanation">
            No technical assessment has been recorded
            for this result yet.
          </p>
        : <>
          <p className="ob-explanation">
            VERIDIAN evaluated the supplied evidence
            using {controls.length} technical checks.
            {' '}{passed.length} passed,
            {' '}{failed.length} failed, and
            {' '}{outstanding.length} require further
            evidence, assessment or review.
          </p>

          <div className="ob-explain-metrics">
            <div>
              <strong>{passed.length}</strong>
              <span>Passed</span>
            </div>
            <div>
              <strong>{failed.length}</strong>
              <span>Failed</span>
            </div>
            <div>
              <strong>{outstanding.length}</strong>
              <span>Outstanding</span>
            </div>
          </div>

          {!!passed.length && <section
            className="ob-explain-section">
            <h5>What was successfully checked?</h5>
            {passed.map(c=>
              <p key={c.control_id}>
                <strong>{c.name}.</strong>{' '}
                {c.detail}
              </p>
            )}
          </section>}

          {!!failed.length && <section
            className="ob-explain-section">
            <h5>What problems were identified?</h5>
            {failed.map(c=>
              <p key={c.control_id}>
                <strong>{c.name}.</strong>{' '}
                {c.detail}
              </p>
            )}
          </section>}

          {!!outstanding.length && <section
            className="ob-explain-section">
            <h5>What remains uncertain?</h5>
            {outstanding.map(c=>
              <p key={c.control_id}>
                <strong>{c.name}.</strong>{' '}
                {c.detail}
              </p>
            )}
          </section>}

          <details className="ob-explain-details">
            <summary>
              View all {controls.length} technical controls
            </summary>

            <div className="ob-control-register">
              {controls.map(c=>
                <details key={c.control_id}>
                  <summary>
                    <span>
                      <small>{c.control_id}</small>
                      <strong>{c.name}</strong>
                    </span>
                    <span className="ob-status"
                      data-status={c.status}>
                      {statusLabel(c.status)}
                    </span>
                  </summary>

                  <div className="ob-control-detail">
                    <p>{c.detail}</p>

                    {c.corrective_action &&
                      <p>{c.corrective_action}</p>}

                    {!!c.reference_ids?.length &&
                      <small>
                        Reference IDs:
                        {' '}{c.reference_ids.join(', ')}
                      </small>}
                  </div>
                </details>
              )}
            </div>
          </details>
        </>}
    </article>

    <article className="ob-panel ob-full">
      <header>
        <h4>What should be corrected?</h4>
        <span>{actions.length} recorded actions</span>
      </header>

      {actions.length
        ? <>
          <p className="ob-explanation">
            The following actions address the gaps
            identified during verification.
            Failed checks are listed first, followed
            by outstanding evidence and review requirements.
          </p>

          <ol className="ob-explain-actions">
            {orderedActions.map(c=>
              <li key={c.control_id}>
                <strong>{c.name}</strong>
                <p>{c.corrective_action}</p>
              </li>
            )}
          </ol>
        </>
        : <p className="ob-explanation">
            No corrective actions were recorded.
            This does not establish that no further
            action is required.
          </p>}
    </article>

  </div>
}

function ExecutionIntelligence({result:r,analysis}:{
  result: VerificationResult
  analysis: IntelligenceAnalysis | null
}) {
  const trace=Array.isArray(r.execution_trace)
    ? r.execution_trace : []

  const durations=trace.map(t=>number(t.duration_ms))

  const maximum=Math.max(
    0,...durations.map(v=>v!==null && v>=0?v:0)
  )

  const evidenceDigest=
    typeof r.evidence_sha256==='string' &&
    /^[a-f0-9]{64}$/i.test(r.evidence_sha256)
      ? r.evidence_sha256 : null

  const resultDigest=
    analysis?.verification_result_sha256

  return <div className="ob-enhanced-grid">

    <article className="ob-panel ob-full">
      <header>
        <h4>How was the evidence verified?</h4>
        <span>{trace.length} recorded stages</span>
      </header>

      <p className="ob-explanation">
        VERIDIAN records the processing stages used
        to produce this verification result.
        Completed stages describe recorded execution,
        while flagged or pending stages identify
        issues requiring attention.
      </p>

      {!!trace.length &&
        <div className="ob-explain-section">
          {trace.map((t,i)=>
            <p key={i}>
              <strong>{display(t.stage)}.</strong>{' '}
              {display(t.status)==='passed'
                ? 'This stage passed its recorded check.'
                : display(t.status)==='completed'
                ? 'This processing stage was completed.'
                : display(t.status)==='flagged'
                ? 'This stage identified an issue for review.'
                : display(t.status)==='pending'
                ? 'This stage remains pending.'
                : `Recorded status: ${display(t.status)}.`}
            </p>
          )}
        </div>}

      <details className="ob-explain-details">
        <summary>View execution timings</summary>

      {trace.length
        ? <div className="ob-timeline">
            {trace.map((t,i)=>{
              const duration=durations[i]
              return <div className="ob-stage" key={i}>
                <div className="ob-stage-index">
                  {String(i+1).padStart(2,'0')}
                </div>
                <div className="ob-stage-body">
                  <div className="ob-stage-heading">
                    <strong>{display(t.stage)}</strong>
                    <span>{display(t.status)}</span>
                  </div>

                  <div className="ob-stage-track">
                    <div style={{
                      width:`${duration!==null && duration>=0
                        ? (maximum>0?duration/maximum*100:0):0}%`
                    }}/>
                  </div>

                  <small>
                    {duration!==null && duration>=0
                      ? `${format(duration,3)} ms`
                      : 'Duration unavailable'}
                  </small>
                </div>
              </div>
            })}
          </div>
        : <p className="ob-note">
            Execution trace unavailable for this result.
          </p>}

      <p className="ob-note">
        Bars represent recorded stage durations relative
        to the longest recorded stage, not workflow
        completion percentages or wall-clock latency.
      </p>
      </details>
    </article>

    <details className="ob-panel ob-full ob-integrity-details">
      <summary>
        <strong>Technical evidence and integrity</strong>
        <span>SHA-256 · Expand details</span>
      </summary>

      <div className="ob-digest">
        <small>Recorded evidence fingerprint</small>
        <code>{evidenceDigest ?? 'Unavailable'}</code>
      </div>

      <div className="ob-digest">
        <small>Recorded verification result fingerprint</small>
        <code>{resultDigest ?? 'Unavailable'}</code>
      </div>

      <div className="ob-detail-row">
        <span>Verification workflow</span>
        <strong>{display(r.workflow)}</strong>
      </div>

      <div className="ob-detail-row">
        <span>Recorded outcome</span>
        <strong>{display(r.status)}</strong>
      </div>

      <div className="ob-detail-row">
        <span>Assessment pipeline</span>
        <strong>{display(analysis?.pipeline_version)}</strong>
      </div>

      <p className="ob-note">
        These are recorded integrity references.
        Displaying a fingerprint does not independently
        verify the source or its authenticity.
      </p>
    </details>

  </div>
}

export default function ObservabilityDashboard({
  result:r,analysis,openReport
}:Props) {

  const energy =
    r.workflow==='scope1_natural_gas_verification' ||
    r.workflow==='scope2_electricity_verification'

  const variance=number(r.difference_tco2e)
  const percentage=number(
    r.difference_percent_of_calculated
  )

  const data=object(r)

  return <section className="ob-dashboard">

    <div className="ob-heading">
      <div>
        <small>RECORDED EVIDENCE &amp; FINDINGS</small>
        <h3>Evidence analytics</h3>
      </div>
      <span className="ob-recorded">
        <i/> Recorded assessment
      </span>
    </div>

    {energy && <div className="ob-kpis">
      <Metric label="Calculated emissions"
        value={format(r.calculated_tco2e)}
        unit="tCO₂e"/>

      <Metric label="Reported emissions"
        value={format(r.reported_tco2e)}
        unit="tCO₂e"/>

      <Metric label="Emissions variance"
        value={format(variance)}
        unit="tCO₂e"
        tone={variance!==null&&variance!==0
          ?'warning':undefined}/>

      <Metric label={
          percentage===null?'Relative variance':
          percentage<0?'Overstatement':
          percentage>0?'Understatement':'Relative variance'
        }
        value={percentage===null?'Unavailable':
          format(Math.abs(percentage))}
        unit="%"
        tone={percentage!==null&&percentage!==0
          ?'warning':undefined}/>
    </div>}

    {!energy && <WorkflowMetrics result={r}/>}

    <div className="ob-grid">

      {energy ? <>
        <Reconciliation result={r}/>
        <ReportingRatio result={r}/>

        <article className="ob-panel">
          <header>
            <h4>Activity evidence</h4>
            <span>Supplied input</span>
          </header>

          <div className="ob-activity">
            <small>Recorded consumption</small>
            <strong>{format(
              data.quantity_kwh,0
            )}</strong>
            <span>kWh</span>
          </div>

          <div className="ob-activity">
            <small>Emission factor</small>
            <strong>{format(
              data.factor_kg_co2e_per_kwh,4
            )}</strong>
            <span>kg CO₂e/kWh</span>
          </div>

          <p className="ob-note">
            Supplied factor has not been independently
            authenticated.
          </p>
        </article>
      </> : <div className="ob-specialized">

        {r.workflow==='scope3_freight_estimation'
          ? <FreightAnalytics
              baseline={r.baseline_tco2e}
              estimate={r.estimated_tco2e}
              lower={object(r.prediction_interval).lower_tco2e}
              upper={object(r.prediction_interval).upper_tco2e}
            />
          : [
              'carbon_credit_inspection',
              'greenwashing_claim_analysis',
              'software_quality_review',
              'evidence_assurance_review',
              'regulatory_readiness_review'
            ].includes(r.workflow)
              ? <WorkflowAnalytics result={r}/>
              : <OutcomeVisual result={r}/>}

      </div>}

      <ControlDistribution analysis={analysis}/>

      <article className="ob-panel">
        <header>
          <h4>Assessment boundary</h4>
        </header>
        <div className="ob-boundaries">
          <div>
            <span>Data source</span>
            <strong>Recorded result</strong>
          </div>
          <div>
            <span>Legal compliance</span>
            <strong>Not determined</strong>
          </div>
          <div>
            <span>Independent assurance</span>
            <strong>Not granted</strong>
          </div>
        </div>
      </article>
    </div>

    {energy && <EnergyIntelligence
      key={JSON.stringify([
        r.workflow,r.evidence_sha256,
        r.quantity_kwh,r.factor_kg_co2e_per_kwh,
        r.reported_tco2e
      ])}
      result={r}
    />}

    <ControlIntelligence analysis={analysis}/>

    <div className="ob-standards-section">
      <RequirementTraceability
        mapping={analysis?.assessment.requirement_mapping}
        resultDigest={analysis?.verification_result_sha256 ?? ''}
      />
    </div>

    <ExecutionIntelligence
      result={r}
      analysis={analysis}
    />

    <footer className="ob-footer">
      <span>Recorded engine results · Evidence-based analytics</span>
      <button onClick={openReport}>
        Open verification report →
      </button>
    </footer>

  </section>
}
