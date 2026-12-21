import RequirementTraceability from './RequirementTraceability'
import type { IntelligenceAnalysis } from '../../core/api'
import './StandardsIntelligence.css'

type Props = {
  data: IntelligenceAnalysis | null
  loading: boolean
  error: string
  retry: () => void
}

const sourceNames: Record<string,string> = {
  'GHG-CORPORATE': 'GHG Protocol Corporate Standard',
  'GHG-SCOPE2': 'GHG Protocol Scope 2 Guidance',
  'GHG-SCOPE3': 'GHG Protocol Scope 3',
  'TCFD': 'TCFD recommendations',
  'SEC-CLIMATE': 'SEC climate disclosure rules',
  'EU-CSRD': 'EU Corporate Sustainability Reporting Directive'
}

export default function StandardsIntelligence({data,loading,error,retry}: Props) {
  if (loading) return <section className="si-panel" role="status">
    <div className="si-loading"><span className="si-spinner"/>
      <div><h3>Analyzing verified evidence</h3>
        <p>Evaluating technical controls and retrieving relevant guidance.</p></div>
    </div>
  </section>

  if (error || !data) return <section className="si-panel">
    <h3>Supporting standards guidance</h3>
    <p>{error || 'Analysis has not been generated.'}</p>
    <button onClick={retry}>{error?'Retry analysis':'Generate analysis'}</button>
  </section>

  const {assessment,intelligence}=data
  const guidance=intelligence.standards_interpretation
  const citations=guidance?.citations || []
  const sources=[...new Set(citations.map(c=>c.source_id))]
  return <section className="si-panel standards-refined">
    <RequirementTraceability mapping={assessment.requirement_mapping}
      resultDigest={data.verification_result_sha256}/>
    <section className="si-section">
      <h3>Source publications</h3>
      <p>{citations.length
        ? 'Candidate references are listed below. Open the original publication to review the guidance in context.'
        : 'No candidate source citations were recorded in this analysis.'}</p>
      {sources.map(source=><details className="si-source" key={source}>
        <summary><span className="si-control-name">{sourceNames[source] || source}
          <small>{citations.filter(c=>c.source_id===source).length} candidate references</small>
        </span></summary>
        <div className="si-control-body">
          {citations.filter(c=>c.source_id===source).map(c=><div className="si-reference" key={c.passage_id}>
            {c.source_url.startsWith('https://')? <a href={c.source_url} target="_blank" rel="noopener noreferrer">{c.document_version} ↗</a>:<strong>{c.document_version}</strong>}
            <p>{c.section}</p><small>{c.passage_id} · {c.review_status}</small>
          </div>)}
        </div>
      </details>)}
      <details className="si-source">
        <summary><span className="si-control-name">Advisory interpretation and recommendations</span></summary>
        <div className="si-control-body">
          <p className="si-meta">{intelligence.status==='WITHHELD'?'Interpretation withheld':intelligence.status==='model_assisted'?'Model-assisted advisory interpretation':'Recorded advisory analysis'}</p>
          <p>{intelligence.analysis}</p>
          <h4>Standards interpretation</h4>
          <p>{guidance?.analysis || 'No usable guidance is available for this workflow.'}</p>
          <h4>Recommended next steps</h4>
          {intelligence.recommended_actions?.length?<ul>
            {intelligence.recommended_actions.map(action=><li key={action.id}>{action.text}</li>)}
          </ul>:<p>No corrective recommendations recorded.</p>}
          <details><summary>Verification integrity reference</summary>
            <code>{data.verification_result_sha256}</code>
          </details>
        </div>
      </details>
    </section>
  </section>
}
