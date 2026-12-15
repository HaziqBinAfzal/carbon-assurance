import type { VerificationResult } from '../../core/api'
import { energyNarrative } from '../../core/reportNarrative'

type RecordData = Record<string, unknown>

function obj(value: unknown): RecordData {
  return value && typeof value === 'object'
    ? value as RecordData : {}
}

function display(value: unknown, unit = '') {
  if (value === null || value === undefined) return 'Not available'
  if (typeof value === 'boolean') return value ? 'Yes' : 'No'
  if (typeof value === 'number' || typeof value === 'string')
    return `${value}${unit}`
  return 'See technical details'
}

export default function VerificationSummary({result}: {
  result: VerificationResult
}) {
  const r = result
  const narrative = energyNarrative(r)
  let metrics: [string, unknown, string?][] = []
  let note = ''

  switch (r.workflow) {
    case 'scope1_natural_gas_verification':
    case 'scope2_electricity_verification':
      metrics = [
        ['Calculated emissions', r.calculated_tco2e, ' tCO₂e'],
        ['Reported emissions', r.reported_tco2e, ' tCO₂e'],
        ['Difference', r.difference_tco2e, ' tCO₂e'],
        ['Activity', r.quantity_kwh, ' kWh'],
      ]
      note = 'Calculation checked. Source authenticity and emissions factor require independent verification.'
      break

    case 'scope3_freight_estimation': {
      const interval = obj(r.prediction_interval)
      metrics = [
        ['Estimated emissions', r.estimated_tco2e, ' tCO₂e'],
        ['Baseline', r.baseline_tco2e, ' tCO₂e'],
        ['Lower estimate', interval.lower_tco2e, ' tCO₂e'],
        ['Upper estimate', interval.upper_tco2e, ' tCO₂e'],
      ]
      note = 'Model trained on synthetic data. Real-world uncertainty coverage is not verified.'
      break
    }

    case 'carbon_credit_inspection': {
      const credit = obj(r.credit)
      const allocation = obj(r.allocation)
      metrics = [
        ['Credit quantity', credit.quantityKgCO2e, ' kg CO₂e'],
        ['Credit status', credit.status],
        ['Current owner', credit.ownerMSP],
        ['Remaining allocation', allocation.remaining_quantity_kg, ' kg'],
      ]
      note = 'Simulated credits. External double counting and certification are not independently verified.'
      break
    }

    case 'evidence_assurance_review':
      metrics = [
        ['Integrity verified', obj(r.verification).verified],
        ['Signature algorithm', r.algorithm],
        ['Evidence modified', r.evidence_mutated],
      ]
      note = 'Cryptographic integrity does not establish independent third-party assurance.'
      break

    case 'greenwashing_claim_analysis': {
      const assessments = Array.isArray(r.ml_assessments)
        ? r.ml_assessments : []
      const inputs = obj(obj(assessments[0]).inputs)
      metrics = [
        ['Claimed change', inputs.claimed_change_pct, '%'],
        ['Actual change', inputs.actual_change_pct, '%'],
        ['Discrepancy', inputs.discrepancy_pp, ' pp'],
        ['Benchmark status', obj(r.benchmark).status],
      ]
      note = 'Synthetic model and peer data. This is a screening result, not a fraud determination.'
      break
    }

    case 'software_quality_review':
      metrics = [
        ['Recorded stages passed', obj(r.quality_report).stages_passed, ' / 9'],
        ['Tests rerun', r.tests_executed_now],
        ['Current build verified', r.current_build_verified],
      ]
      note = 'Historical quality report. This request does not rerun the test suite.'
      break

    case 'regulatory_readiness_review':
      metrics = [
        ['Reporting period', r.period_id],
        ['Snapshot integrity', obj(r.assessment).snapshot_integrity_valid],
        ['Live regulatory status verified', r.live_regulatory_status_verified],
      ]
      note = 'Legal applicability and regulatory compliance require human review.'
      break
  }

  return <div className="verification-summary">
    <div className="verification-metrics">
      {metrics.map(([label,value,unit])=>
        <div className="verification-metric" key={label}>
          <small>{label}</small>
          <strong>{display(value,unit)}</strong>
        </div>
      )}
    </div>
    {narrative && <article className="report-explanation">
      <small>EXECUTIVE FINDING</small>
      <h3>{narrative.direction === 'consistent'
        ? 'Reported calculation is consistent'
        : narrative.percentage !== null
          ? `${narrative.percentage.toFixed(2)}% ${narrative.direction}`
          : `Emissions ${narrative.direction}`}</h3>

      <p>{narrative.explanation}</p>

      <div className="report-comparison">
        {[
          ['Calculated', narrative.calculated],
          ['Reported', narrative.reported]
        ].map(([label,value])=>
          <div key={label}>
            <span>{label}</span>
            <div className="report-bar">
              <i style={{
                width: `${Number(value) /
                  Math.max(narrative.calculated,
                    narrative.reported, 0.000001) * 100}%`
              }}/>
            </div>
            <strong>{String(value)} tCO₂e</strong>
          </div>
        )}
      </div>

      <small>CALCULATION METHOD</small>
      <div className="report-formula">{narrative.formula}</div>

      <h4>What this means</h4>
      <p>{narrative.implication}</p>
      <p className="verification-limitation">
        {narrative.limitation}
      </p>
    </article>}
    {!narrative && note &&
      <p className="verification-limitation">{note}</p>}
  </div>
}
