import type { RequirementMapping } from '../../core/api'
import './RequirementTraceability.css'

type Props = {
  mapping?: RequirementMapping
  resultDigest: string
}

export default function RequirementTraceability({
  mapping, resultDigest
}: Props) {
  if (!mapping) return (
    <section className="rt-panel">
      <div className="rt-eyebrow">STANDARDS TRACEABILITY</div>
      <h3>Historical assessment</h3>
      <p>
        Explicit requirement mappings were not recorded
        in this analysis version.
      </p>
    </section>
  )

  if (mapping.result_sha256 !== resultDigest) return (
    <section className="rt-panel">
      <h3>Mapping unavailable</h3>
      <p>The mapping does not match the recorded result reference.</p>
    </section>
  )

  const total = mapping.control_count
  const mapped = mapping.candidate_mapped_control_count

  const coverage = total > 0
    ? Math.max(0, Math.min(100, mapped / total * 100))
    : 0

  const metrics = [
    ['Candidate mapped', mapped],
    ['Unmapped controls', mapping.unmapped_control_count],
    ['Reviewed passages', mapping.reviewed_passage_count],
    ['Clause assessments', mapping.clause_assessments_performed],
  ] as const

  return (
    <section className="rt-panel">
      <header className="rt-header">
        <div>
          <div className="rt-eyebrow">STANDARDS TRACEABILITY</div>
          <h3>How does this relate to reporting standards?</h3>
          <p>Supporting standards and reporting guidance</p>
        </div>
        <span className="rt-review">Human review required</span>
      </header>

      <div className="rt-explanation">
        <p>
          VERIDIAN connects technical findings with
          potentially relevant reporting standards.
          These references help identify which
          requirements should be examined during review.
        </p>

        <p>
          For this assessment, {mapped} of {total}
          {' '}technical controls have candidate
          standards references.
          {' '}{mapping.unmapped_control_count}
          {' '}controls do not yet have explicit
          passage mappings.
        </p>

        <p>
          {mapping.reviewed_passage_count}
          {' '}referenced passages have been reviewed,
          and {mapping.clause_assessments_performed}
          {' '}clause assessments have been performed.
          Reference coverage alone does not demonstrate
          regulatory compliance.
        </p>
      </div>

      <div className="rt-overview">
        <div className="rt-ring">
          <svg viewBox="0 0 140 140" role="img"
            aria-label={`${mapped} of ${total} controls mapped`}>
            <circle cx="70" cy="70" r="58"
              fill="none" stroke="#e4ebe5" strokeWidth="10"/>
            <circle cx="70" cy="70" r="58"
              fill="none" stroke="#398562" strokeWidth="10"
              pathLength="100"
              strokeDasharray={`${coverage} 100`}
              transform="rotate(-90 70 70)"/>
            <text x="70" y="67" textAnchor="middle"
              fontSize="27" fill="#173d2c">
              {mapped}/{total}
            </text>
            <text x="70" y="86" textAnchor="middle"
              fontSize="10" fill="#627368">Mapped controls</text>
          </svg>
        </div>

        <div className="rt-metrics">
          {metrics.map(([label,value])=>(
            <div key={label}>
              <strong>{value}</strong>
              <span>{label}</span>
            </div>
          ))}
        </div>
      </div>

      <p className="rt-note">
        Mapping coverage is not a compliance score.
        Repository: {mapping.repository_status.replaceAll('_',' ')}.
      </p>

      <details className="rt-technical-details">
        <summary>
          View detailed standards relationships
          ({total} controls)
        </summary>

      {mapping.mappings.map(control=>(
        <details className="rt-control" key={control.control_id}>
          <summary>
            <span>
              <strong>{control.control_name}</strong>
              <small>{control.control_id}</small>
            </span>
            <span className="rt-count">
              {control.references.length} candidate references
            </span>
          </summary>

          <div className="rt-body">
            <p>
              Technical status: {control.technical_status.replaceAll('_',' ')}
            </p>
            <p>{control.technical_finding}</p>

            {control.references.length
              ? control.references.map(ref=>(
                <article className="rt-reference" key={ref.passage_id}>
                  <strong>{ref.document_version}</strong>
                  <p>{ref.section}</p>
                  <small>{ref.passage_id} · {ref.source_id}</small>

                  <dl>
                    <div>
                      <dt>Passage review</dt>
                      <dd>{ref.passage_review_status}</dd>
                    </div>
                    <div>
                      <dt>Relationship review</dt>
                      <dd>{ref.relationship_review_status}</dd>
                    </div>
                    <div>
                      <dt>Clause assessment</dt>
                      <dd>{ref.clause_assessment.replaceAll('_',' ')}</dd>
                    </div>
                  </dl>

                  {ref.source_url.startsWith('https://') &&
                    <a href={ref.source_url}
                      target="_blank"
                      rel="noopener noreferrer">
                      Source publication
                    </a>}

                  <details>
                    <summary>Passage integrity reference</summary>
                    <code>{ref.passage_sha256}</code>
                  </details>
                </article>
              ))
              : <p>No explicit passage mapping established.</p>}

            {control.corrective_action &&
              <p className="rt-action">
                <strong>Corrective action: </strong>
                {control.corrective_action}
              </p>}

            <p>
              Mandatory applicability: {
                control.mandatory_applicability.replaceAll('_',' ')
              }
            </p>

            <details>
              <summary>Control integrity reference</summary>
              <code>{control.control_sha256}</code>
            </details>
          </div>
        </details>
      ))}

      </details>

      <footer className="rt-boundary">
        <strong>What does this assessment establish?</strong>

        <p className="rt-conclusion">
          The assessment documents technical findings
          and supporting references. It does not
          establish legal compliance, authenticate
          original evidence or grant independent
          third-party assurance.
        </p>

        <details className="rt-technical-details">
          <summary>View assessment limitations</summary>

        {mapping.limitations.map(item=>(
          <p key={item}>{item}</p>
        ))}

        <p>Reviewed relationships: {mapping.reviewed_relationship_count}</p>
        <p>Legal compliance: {mapping.legal_compliance.replaceAll('_',' ')}</p>
        <p>Independent assurance: {mapping.independent_assurance.replaceAll('_',' ')}</p>

        <details>
          <summary>Mapping integrity reference</summary>
          <code>{mapping.mapping_sha256}</code>
          <small>{mapping.mapping_version}</small>
        </details>
        </details>
      </footer>
    </section>
  )
}
