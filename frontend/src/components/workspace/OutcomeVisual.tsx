import type { VerificationResult } from '../../core/api'
import './OutcomeVisual.css'

const obj = (v: unknown): Record<string, unknown> =>
  v && typeof v === 'object'
    ? v as Record<string, unknown> : {}

function numeric(v: unknown): number | null {
  if (typeof v !== 'number' &&
      typeof v !== 'string') return null
  if (String(v).trim() === '') return null
  const n = Number(v)
  return Number.isFinite(n) ? n : null
}

function text(v: unknown): string {
  if (typeof v === 'boolean') return v ? 'Yes' : 'No'
  if (typeof v === 'number' ||
      typeof v === 'string') return String(v)
  return 'Not available'
}

function Comparison({rows,unit}: {
  rows: [string,unknown][]
  unit: string
}) {
  const values = rows.map(([,v])=>numeric(v))
  const max = Math.max(
    ...values.map(v=>Math.abs(v ?? 0)), 0.000001
  )
  return <div className="ov-comparison">
    {rows.map(([label,value],i)=>{
      const n = numeric(value)
      return <div className="ov-chart-row" key={label}>
        <span>{label}</span>
        <div className="ov-track">
          {n !== null &&
            <div className="ov-bar"
              data-series={i}
              data-negative={n<0}
              style={{
                width:`${Math.abs(n)/max*100}%`
              }}/>}
        </div>
        <strong>
          {n === null ? 'Not available' :
            `${n.toLocaleString('en-US',{
              maximumFractionDigits:6
            })} ${unit}`}
        </strong>
      </div>
    })}
  </div>
}

function CheckMatrix({rows}:{
  rows:[string,unknown][]
}) {
  return <div className="ov-checks">
    {rows.map(([label,value])=>
      <div key={label}>
        <span>{label}</span>
        <strong data-value={String(value)}>
          {text(value)}
        </strong>
      </div>
    )}
  </div>
}

export default function OutcomeVisual({
  result:r
}:{result:VerificationResult}) {
  let title = ''
  let description = ''
  let visual = null

  switch(r.workflow){

    case 'scope1_natural_gas_verification':
      title = 'Direct emissions reconciliation'
      description =
        'Scope 1 · Natural gas combustion'
      visual = <Comparison unit="tCO₂e" rows={[
        ['Calculated',r.calculated_tco2e],
        ['Reported',r.reported_tco2e],
        ['Difference',r.difference_tco2e]
      ]}/>
      break

    case 'scope2_electricity_verification':
      title = 'Electricity emissions reconciliation'
      description =
        'Scope 2 · Purchased electricity'
      visual = <Comparison unit="tCO₂e" rows={[
        ['Calculated',r.calculated_tco2e],
        ['Reported',r.reported_tco2e],
        ['Difference',r.difference_tco2e]
      ]}/>
      break

    case 'scope3_freight_estimation': {
      title = 'Freight emissions estimation'
      description =
        'Model estimate, baseline and prediction bounds'

      const interval = obj(r.prediction_interval)

      visual = <Comparison unit="tCO₂e" rows={[
        ['Baseline',r.baseline_tco2e],
        ['Lower bound',interval.lower_tco2e],
        ['ML estimate',r.estimated_tco2e],
        ['Upper bound',interval.upper_tco2e]
      ]}/>
      break
    }

    case 'carbon_credit_inspection': {
      title = 'Carbon credit ledger inspection'
      description =
        'Recorded credit state and allocation'

      const credit = obj(r.credit)
      const allocation = obj(r.allocation)

      visual = <>
        <div className="ov-ledger">
          <div>
            <small>Recorded credit</small>
            <strong>{text(credit.quantityKgCO2e)}</strong>
            <span>kg CO₂e</span>
          </div>
          <span className="ov-arrow">→</span>
          <div>
            <small>Ledger owner</small>
            <strong>{text(credit.ownerMSP)}</strong>
          </div>
          <span className="ov-arrow">→</span>
          <div>
            <small>Current state</small>
            <strong>{text(credit.status)}</strong>
          </div>
        </div>
        <CheckMatrix rows={[
          ['Remaining allocation (kg)',
            allocation.remaining_quantity_kg],
          ['Peer consistency',r.peer_consistency]
        ]}/>
      </>
      break
    }

    case 'evidence_assurance_review':
      title = 'Cryptographic evidence verification'
      description =
        'Integrity checks and signature metadata'
      visual = <CheckMatrix rows={[
        ['Signature algorithm',r.algorithm],
        ['Integrity verified',
          obj(r.verification).verified],
        ['Evidence modified',r.evidence_mutated]
      ]}/>
      break

    case 'greenwashing_claim_analysis': {
      title = 'Claim versus recorded evidence'
      description =
        'Sustainability claim consistency screening'

      const assessments = Array.isArray(r.ml_assessments)
        ? r.ml_assessments : []
      const inputs = obj(obj(assessments[0]).inputs)

      visual = <>
        <Comparison unit="%" rows={[
          ['Claimed change',inputs.claimed_change_pct],
          ['Actual change',inputs.actual_change_pct]
        ]}/>
        <CheckMatrix rows={[
          ['Discrepancy (percentage points)',
            inputs.discrepancy_pp],
          ['Benchmark status',obj(r.benchmark).status]
        ]}/>
      </>
      break
    }

    case 'software_quality_review': {
      title = 'Software quality evidence'
      description =
        'Historical DevSecOps verification record'

      const passed = numeric(
        obj(r.quality_report).stages_passed
      )

      visual = <>
        {passed !== null &&
          Number.isInteger(passed) &&
          passed>=0 && passed<=9 &&
          <div className="ov-quality">
            <strong>{passed} / 9</strong>
            <span>Recorded quality stages passed</span>
            <div className="ov-gates">
              {Array.from({length:9},(_,i)=>
                <i key={i} data-passed={i<passed}/>
              )}
            </div>
            <small>Aggregate count, not individual gate identity</small>
          </div>}
        <CheckMatrix rows={[
          ['Tests executed now',r.tests_executed_now],
          ['Current build verified',r.current_build_verified]
        ]}/>
      </>
      break
    }

    case 'regulatory_readiness_review':
      title = 'Regulatory reporting readiness'
      description =
        'Recorded assessment and regulatory evidence'
      visual = <CheckMatrix rows={[
        ['Reporting period',r.period_id],
        ['Snapshot integrity',
          obj(r.assessment).snapshot_integrity_valid],
        ['Live regulatory status verified',
          r.live_regulatory_status_verified],
        ['Legal compliance','Not determined']
      ]}/>
      break

    default:
      return null
  }

  return <section className="ov-panel">
    <header>
      <small>carbon-assurance / ANALYTICAL EVIDENCE</small>
      <h3>{title}</h3>
      <p>{description}</p>
    </header>
    {visual}
    <footer>
      Recorded engine results · Assessment boundaries apply
    </footer>
  </section>
}
