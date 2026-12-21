import { useState } from 'react'
import './EvidenceComparison.css'

type Metric = {
  id: string
  label: string
  value: string | null
  unit: string
}

type Comparison = {
  control_id: string
  framework?: string
  references?: {
    passage_id: string
    source_id: string
    source_url: string
    section: string
    passage_review_status: string
  }[]
  supporting_controls?: string[]
  blocking_controls?: string[]
  title: string
  expected: string
  actual: string
  status: string
  corrective_action?: string | null
}

type Evidence = {
  comparison_version: string
  result_sha256: string
  comparison_sha256: string
  workflow: string
  status: string
  finding?: string
  interval_valid?: boolean
  frameworks?: {
    framework: string
    formal_conformance: string
  }[]
  metrics: Metric[]
  comparisons: Comparison[]
  limitations: string[]
  snapshot?: {
    integrity_valid: boolean
    profile_freshness: string
    fresh_snapshot_required: boolean
  }
}

const labels: Record<string, string> = {
  PASSED: 'Technical check passed',
  FAILED: 'Technical check failed',
  REVIEW_REQUIRED: 'Review required',
  MISSING_EVIDENCE: 'Missing evidence',
  NOT_ASSESSED: 'Not assessed',
  EVIDENCE_AVAILABLE: 'Evidence available',
  PARTIAL_EVIDENCE: 'Partial evidence',
}

function label(status: string) {
  return labels[status] ?? status.replace(/_/g, ' ')
}

function validEvidence(value: unknown): value is Evidence {
  if (!value || typeof value !== 'object') return false
  const v = value as Partial<Evidence>

  return (
    v.comparison_version === 'veridian-evidence-comparison-v1' &&
    typeof v.result_sha256 === 'string' &&
    typeof v.comparison_sha256 === 'string' &&
    typeof v.workflow === 'string' &&
    Array.isArray(v.metrics) &&
    Array.isArray(v.comparisons) &&
    Array.isArray(v.limitations)
  )
}

function EvidenceExplanation({data}: {data: Evidence}) {
  const metrics = new Map(
    data.metrics.map(m => [m.id, m])
  )

  function read(id: string) {
    const m = metrics.get(id)
    return m && m.value !== null
      ? `${m.value} ${m.unit}`
      : 'unavailable'
  }

  const energy = metrics.has('calculated_emissions')
  const freight = metrics.has('estimated_emissions')

  return <div className="ec-explanation">
    <h4>What does the evidence tell us?</h4>

    {energy ? <>
      <p>
        Recalculation from the supplied activity evidence
        produced {read('calculated_emissions')}, compared
        with {read('reported_emissions')} in the submitted record.
        The signed difference is {read('emissions_difference')}.
      </p>
      <p>
        {data.finding === 'UNDERSTATEMENT'
          ? 'The reported amount is lower than the recalculated amount.'
          : data.finding === 'OVERSTATEMENT'
            ? 'The reported amount exceeds the recalculated amount.'
            : data.finding === 'CONSISTENT'
              ? 'The reported and recalculated amounts agree.'
              : 'The calculation requires further investigation.'}
        {' '}The relative difference is
        {' '}{read('percentage_difference')}.
        Agreement alone does not establish inventory completeness
        or the validity of the supplied emissions factor.
      </p>
    </> : freight ? <>
      <p>
        The freight model estimated
        {' '}{read('estimated_emissions')}, against an illustrative
        baseline of {read('baseline_emissions')}.
        The estimated difference is {read('baseline_difference')}.
      </p>
      <p>
        The recorded prediction interval extends from
        {' '}{read('lower_bound')} to {read('upper_bound')}.
        {data.interval_valid === true
          ? ' The estimate falls within the recorded interval.'
          : data.interval_valid === false
            ? ' The recorded interval is inconsistent with the estimate.'
            : ' Interval consistency has not been established.'}
        {' '}These are model estimates, not independently
        measured shipment emissions.
      </p>
    </> : data.snapshot ? <>
      <p>
        {data.snapshot.integrity_valid
          ? 'The assessment uses an integrity-checked historical evidence snapshot.'
          : 'Snapshot integrity could not be established. Supporting evidence is withheld.'}
        {' '}Regulatory profile status:
        {' '}{data.snapshot.profile_freshness.replace(/_/g, ' ')}.
      </p>
      <p>
        The recorded disclosure checks identify available
        evidence, missing records and topics requiring review.
        They do not establish current legal applicability
        or regulatory compliance.
      </p>
    </> : null}
  </div>
}

function EmissionsGraph({metrics}: {metrics: Metric[]}) {
  const ids = [
    'calculated_emissions',
    'reported_emissions',
    'estimated_emissions',
    'baseline_emissions',
  ]

  const rows = metrics.filter(m =>
    ids.includes(m.id) &&
    m.value !== null &&
    Number.isFinite(Number(m.value)) &&
    Number(m.value) >= 0
  )

  if (rows.length < 2) return null

  const max = Math.max(...rows.map(m => Number(m.value)))

  return <figure className="ec-graph">
    <figcaption>Recorded emissions comparison</figcaption>

    {rows.map(m => <div className="ec-bar-row" key={m.id}>
      <div className="ec-bar-label">
        <span>{m.label}</span>
        <strong>{m.value} {m.unit}</strong>
      </div>
      <div className="ec-track">
        <div
          className="ec-bar"
          data-series={m.id}
          style={{
            width: `${max > 0 ? Number(m.value) / max * 100 : 0}%`
          }}
        />
      </div>
    </div>)}

    <p>
      Values are taken from the recorded assessment.
      Calculated and estimated values retain their original evidence limitations.
    </p>
  </figure>
}

export default function EvidenceComparison({
  value,
  resultDigest,
  workflow,
}: {
  value: unknown
  resultDigest: string
  workflow: string
}) {
  const [filter, setFilter] = useState('All')
  const [unresolvedOnly,setUnresolvedOnly] = useState(false)

  if (!validEvidence(value)) return null

  const data = value

  if (
    data.result_sha256 !== resultDigest ||
    data.workflow !== workflow
  ) {
    return <section className="ec-panel" role="alert">
      Standards comparison withheld: assessment identity mismatch.
    </section>
  }

  if (!data.comparisons.length) return null

  const frameworks = [...new Set(
    data.comparisons.map(c => c.framework).filter(
      (f): f is string => Boolean(f)
    )
  )]

  const selected = frameworks.includes(filter) ? filter : 'All'

  const unresolved = (status:string) => ['FAILED','MISSING_EVIDENCE','REVIEW_REQUIRED','NOT_ASSESSED','PARTIAL_EVIDENCE'].includes(status)
  const priority:Record<string,number> = {FAILED:0,MISSING_EVIDENCE:1,REVIEW_REQUIRED:2,PARTIAL_EVIDENCE:3,NOT_ASSESSED:4}
  const visible = data.comparisons.filter(c =>
    (selected === 'All' || c.framework === selected) &&
    (!unresolvedOnly || unresolved(c.status))
  ).sort((a,b)=>(priority[a.status]??5)-(priority[b.status]??5))

  const failed = data.comparisons.filter(
    c => c.status === 'FAILED'
  ).length

  const missing = data.comparisons.filter(
    c => c.status === 'MISSING_EVIDENCE'
  ).length

  const outstanding = data.comparisons.filter(
    c => unresolved(c.status)
  ).length

  return <section className="ec-panel">
    <header className="ec-heading">
      <h3>Expected conditions and actual evidence</h3>
      <p>
        The following comparison explains what the recorded
        evidence supports and what remains unresolved.
        It is a technical screening, not a legal compliance decision.
      </p>
    </header>

    <div className="ec-summary">
      <div>
        <strong>{data.comparisons.length}</strong>
        <span>Screening topics</span>
      </div>
      <div>
        <strong>{failed}</strong>
        <span>Failed checks</span>
      </div>
      <div>
        <strong>{missing}</strong>
        <span>Missing evidence</span>
      </div>
      <div>
        <strong>{outstanding}</strong>
        <span>Unresolved topics</span>
      </div>
    </div>

    {data.snapshot?.fresh_snapshot_required &&
      <p className="ec-warning" role="status">
        The regulatory profile has changed.
        Collect a fresh evidence snapshot before further review.
      </p>
    }

    <div className="ec-filter" aria-label="Framework and evidence filters">
      {['All', ...frameworks].map(f =>
        <button
          type="button"
          key={f}
          aria-pressed={selected === f}
          onClick={() => setFilter(f)}
        >{f}</button>
      )}
      <button type="button" aria-pressed={unresolvedOnly} onClick={()=>setUnresolvedOnly(v=>!v)}>Unresolved only</button>
    </div>
    <p className="ec-filter-count">{visible.length} of {data.comparisons.length} screening topics</p>
    {!visible.length&&<p>No topics match these filters.</p>}
    <div className="ec-comparison-details-list">
      <div className="ec-comparisons">
      {visible.map((c,index) => <details key={c.control_id} className="ec-comparison-row" open={index===0||undefined}>
        <summary>
          <div>
            <small>
              {c.framework ? `${c.framework} / ` : ''}
              {c.control_id}
            </small>
            <h4>{c.title}</h4>
          </div>
          <span className="ec-status" data-status={c.status}>
            {label(c.status)}
          </span>
        </summary>
        <div className="ec-comparison-body">
        <div className="ec-columns">
          <div>
            <h5>Expected condition</h5>
            <p>{c.expected}</p>
          </div>
          <div>
            <h5>Actual evidence</h5>
            <p>{c.actual}</p>
          </div>
        </div>

        {!!c.blocking_controls?.length && <p>
          <strong>Blocking technical controls: </strong>
          {c.blocking_controls.join(', ')}
        </p>}

        {!!c.references?.length && <details className="ec-references">
          <summary>Candidate standards references</summary>
          <p>
            These references support technical review.
            Formal requirement relationships remain unapproved.
          </p>
          {c.references.map(ref =>
            <div key={ref.passage_id}>
              <strong>{ref.source_id}</strong>
              <p>{ref.section}</p>
              <small>
                {ref.passage_id} · {ref.passage_review_status}
              </small>
              {ref.source_url?.startsWith('https://') &&
                <p><a href={ref.source_url}
                  target="_blank"
                  rel="noopener noreferrer">
                  Open source publication
                </a></p>}
            </div>
          )}
        </details>}

        {c.corrective_action && <p className="ec-action">
          <strong>Recommended action: </strong>
          {c.corrective_action}
        </p>}
        </div>
      </details>)}
      </div>
    </div>

    <details className="ec-comparison-details">
      <summary>Interpretation and recorded figures</summary>
      <EvidenceExplanation data={data}/>

    {!!data.frameworks?.length && <div className="ec-frameworks">
      {data.frameworks.map(f =>
        <span key={f.framework}>{f.framework}</span>
      )}
    </div>}

    <EmissionsGraph metrics={data.metrics}/>

    {!!data.metrics.length && <dl className="ec-metrics">
      {data.metrics.map(m => <div key={m.id}>
        <dt>{m.label}</dt>
        <dd>
          {m.value === null ? 'Not available' : `${m.value} ${m.unit}`}
        </dd>
      </div>)}
    </dl>}

    </details>

    <details className="ec-limitations">
      <summary>Assessment limitations and traceability</summary>
      {data.limitations.map((item, i) =>
        <p key={i}>{item}</p>
      )}
      <p>Legal compliance: Not determined.</p>
      <p>Independent assurance: Not granted.</p>
      <small>Comparison SHA-256</small>
      <code>{data.comparison_sha256}</code>
    </details>
  </section>
}
