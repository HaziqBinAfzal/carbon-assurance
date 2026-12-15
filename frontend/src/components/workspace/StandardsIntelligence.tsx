import type { IntelligenceAnalysis } from '../../core/api'
import './StandardsIntelligence.css'

type Props = {
  data: IntelligenceAnalysis | null
  loading: boolean
  error: string
  retry: () => void
}

const labels: Record<string,string> = {
  PASSED: 'Passed',
  FAILED: 'Failed',
  REVIEW_REQUIRED: 'Review required',
  MISSING_EVIDENCE: 'Missing evidence',
  NOT_ASSESSED: 'Not assessed'
}

export default function StandardsIntelligence({
  data, loading, error, retry
}: Props) {
  if (loading) return (
    <section className="si-panel">
      <div className="si-eyebrow">VERIDIAN / INTELLIGENCE</div>
      <div className="si-loading">
        <span className="si-spinner"/>
        <div>
          <h3>Analyzing verified evidence</h3>
          <p>Evaluating technical controls and retrieving relevant guidance.</p>
        </div>
      </div>
    </section>
  )

  if (error || !data) return (
    <section className="si-panel">
      <div className="si-eyebrow">VERIDIAN / INTELLIGENCE</div>
      <h3>Advisory analysis</h3>
      <p>{error || 'Analysis has not been generated.'}</p>
      <button onClick={retry}>Generate analysis</button>
    </section>
  )

  const assessment = data.assessment
  const intelligence = data.intelligence
  const guidance = intelligence.standards_interpretation
  const citations = guidance?.citations || []
  const sources = [...new Set(citations.map(c => c.source_id))]
  const counts = assessment.counts
  const total = Object.values(counts).reduce((a,b)=>a+b,0)
  const actions = intelligence.recommended_actions || []

  return (
    <section className="si-panel">
      <header className="si-header">
        <div>
          <div className="si-eyebrow">VERIDIAN / EVIDENCE INTELLIGENCE</div>
          <h2>Intelligence assessment</h2>
          <p>Technical findings and supporting standards guidance.</p>
        </div>
        <span className="si-label">
          <i/>
          {intelligence.status === 'model_assisted'
      ? `${intelligence.model || 'Local model'} assisted`
      : intelligence.status === 'WITHHELD'
        ? 'Analysis withheld'
        : 'Deterministic analysis'}
        </span>
      </header>

      <div className="si-overview">
        <div className="si-eyebrow">01 / ASSESSMENT OVERVIEW</div>
        <div className="si-metrics">
          {Object.entries(labels).map(([key,label])=>(
            <div key={key} data-status={key}>
              <strong>{counts[key] || 0}</strong>
              <span>{label}</span>
            </div>
          ))}
        </div>
        <div className="si-distribution">
          {Object.keys(labels).map(key=>(
            <span key={key}
              data-status={key}
              style={{
                flex: counts[key] || 0,
                display: counts[key] ? 'block' : 'none'
              }}
            />
          ))}
        </div>
        <div className="si-meta">{total} technical controls reviewed</div>
      </div>

      <article className="si-analysis">
        <div className="si-eyebrow">02 / INTELLIGENCE ANALYSIS</div>
        <h3>What the evidence indicates</h3>
        <p>{intelligence.analysis}</p>
        <div className="si-meta">Evidence-grounded advisory interpretation</div>
      </article>

      <div className="si-section">
        <div className="si-eyebrow">03 / TECHNICAL ASSESSMENT</div>
        <h3>Verification controls</h3>

        {assessment.controls.map(control=>(
          <details className="si-control" key={control.control_id}>
            <summary>
              <span className="si-control-dot"
                data-status={control.status}/>
              <span className="si-control-name">
                {control.name}
                <small>{control.control_id}</small>
              </span>
              <span className="si-status"
                data-status={control.status}>
                {labels[control.status] || control.status}
              </span>
            </summary>
            <div className="si-control-body">
              <p>{control.detail}</p>
              {control.corrective_action &&
                <p className="si-action">
                  <strong>Next action: </strong>
                  {control.corrective_action}
                </p>}
            </div>
          </details>
        ))}
      </div>

      <div className="si-section">
        <div className="si-eyebrow">04 / STANDARDS INTELLIGENCE</div>
        <h3>Accounting and disclosure guidance</h3>
        <p className="si-meta">
          {citations.length} candidate {citations.length === 1 ? 'reference' : 'references'} across
          {' '}{sources.length} {sources.length === 1 ? 'source' : 'sources'}.
          Human review required.
        </p>

        {sources.map(source=>(
          <details className="si-source" key={source}>
            <summary>
              <span className="si-document-icon">§</span>
              <span className="si-control-name">
                {source === 'GHG-SCOPE2'
                  ? 'GHG Protocol Scope 2 Guidance'
                  : source === 'GHG-CORPORATE'
                  ? 'GHG Protocol Corporate Standard'
                  : source}
                <small>
                  {citations.filter(c=>c.source_id===source).length}
                  {' '}candidate {citations.filter(c=>c.source_id===source).length === 1 ? 'reference' : 'references'}
                </small>
              </span>
            </summary>
            <div className="si-control-body">
              {citations.filter(c=>c.source_id===source).map(c=>(
                <div className="si-reference" key={c.passage_id}>
                  <a href={c.source_url}
                    target="_blank"
                    rel="noopener noreferrer">
                    {c.document_version} ↗
                  </a>
                  <p>{c.section}</p>
                  <small>
                    {c.passage_id} · {c.review_status}
                  </small>
                </div>
              ))}
            </div>
          </details>
        ))}

        <details className="si-source">
          <summary>
            <span className="si-control-name">
              Complete standards interpretation
            </span>
          </summary>
          <div className="si-control-body">
            <p>{guidance?.analysis ||
              'No usable guidance is available for this workflow.'}</p>
          </div>
        </details>
      </div>

      <div className="si-section">
        <div className="si-eyebrow">05 / CORRECTIVE ACTIONS</div>
        <h3>Recommended next steps</h3>

        {actions.length ? actions.map((action,index)=>(
          <div className="si-step" key={action.id}>
            <span>{String(index+1).padStart(2,'0')}</span>
            <p>{action.text}</p>
          </div>
        )) : <p>No corrective recommendations available.</p>}
      </div>

      <footer className="si-disclaimer">
        <strong>Assurance boundary</strong>
        <p>
          Legal compliance has not been determined.
          Independent assurance has not been granted.
          Human review remains necessary.
        </p>
        <details>
          <summary>Verification integrity reference</summary>
          <code>{data.verification_result_sha256}</code>
        </details>
      </footer>
    </section>
  )
}
