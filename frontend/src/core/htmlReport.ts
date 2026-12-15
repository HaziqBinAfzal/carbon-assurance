import type { VerificationResult, IntelligenceAnalysis } from './api'
import { energyNarrative } from './reportNarrative'

const esc = (v: unknown) =>
  String(v ?? 'Not available')
    .replaceAll('&','&amp;')
    .replaceAll('<','&lt;')
    .replaceAll('>','&gt;')
    .replaceAll('"','&quot;')
    .replaceAll("'",'&#39;')

const label = (v: string) =>
  v.replaceAll('_',' ').replace(/([a-z])([A-Z])/g,'$1 $2')

const obj = (v: unknown): Record<string,unknown> =>
  v && typeof v === 'object'
    ? v as Record<string,unknown> : {}

function fields(v: unknown): string {
  if(typeof v === 'boolean') return v ? 'Yes' : 'No'
  if(v === null || typeof v !== 'object') return esc(v)
  return `<dl>${Object.entries(v).map(([k,x]) =>
    `<div><dt>${esc(label(k))}</dt><dd>${
      x && typeof x === 'object'
        ? `<details><summary>View details</summary>${fields(x)}</details>`
        : fields(x)
    }</dd></div>`
  ).join('')}</dl>`
}

function tone(status: string) {
  if(/pending|review|partial/i.test(status)) return 'amber'
  if(/flagged|discrepancy|failed|missing/i.test(status)) return 'red'
  if(/passed|completed|verified|generated/i.test(status)) return 'green'
  return 'neutral'
}

function summary(r: VerificationResult) {
  const a = obj(r.assessment)
  const c = obj(r.credit)
  const allocation = obj(r.allocation)
  const ml = obj((r.ml_assessments as unknown[] | undefined)?.[0])
  const inputs = obj(ml.inputs)

  let metrics: [string,unknown][] = []
  let finding = ''

  switch(r.workflow) {
    case 'scope1_natural_gas_verification':
    case 'scope2_electricity_verification':
      metrics = [
        ['Calculated emissions', `${r.calculated_tco2e} tCO₂e`],
        ['Reported emissions', `${r.reported_tco2e} tCO₂e`],
        ['Difference', `${r.difference_tco2e} tCO₂e`],
        ['Activity', `${r.quantity_kwh} kWh`]
      ]
      finding = 'Emissions were recalculated and compared with the reported figure. Source authenticity and the emissions factor require independent verification.'
      break
    case 'scope3_freight_estimation':
      metrics = [
        ['ML estimate', `${r.estimated_tco2e} tCO₂e`],
        ['Baseline', `${r.baseline_tco2e} tCO₂e`],
        ['Lower estimate', obj(r.prediction_interval).lower_tco2e],
        ['Upper estimate', obj(r.prediction_interval).upper_tco2e]
      ]
      finding = 'Freight emissions were estimated using machine learning. The model uses synthetic training data.'
      break
    case 'carbon_credit_inspection':
      metrics = [
        ['Credit quantity', `${c.quantityKgCO2e} kg CO₂e`],
        ['Credit status', c.status],
        ['Current owner', c.ownerMSP],
        ['Remaining allocation', `${allocation.remaining_quantity_kg} kg`]
      ]
      finding = 'Ledger records and credit allocation were inspected. External certification and cross-registry double counting remain unverified.'
      break
    case 'evidence_assurance_review':
      metrics = [
        ['Integrity verified', obj(r.verification).verified],
        ['Algorithm', r.algorithm],
        ['Evidence modified', r.evidence_mutated]
      ]
      finding = 'Cryptographic evidence verification was performed. Digital signatures do not replace independent assurance.'
      break
    case 'greenwashing_claim_analysis':
      metrics = [
        ['Claimed change', `${inputs.claimed_change_pct}%`],
        ['Actual change', `${inputs.actual_change_pct}%`],
        ['Discrepancy', `${inputs.discrepancy_pp} pp`],
        ['Benchmark', obj(r.benchmark).status]
      ]
      finding = 'The sustainability claim was compared against emissions evidence using NLP, ML and benchmarking. This is screening, not a fraud determination.'
      break
    case 'software_quality_review':
      metrics = [
        ['Recorded stages passed', obj(r.quality_report).stages_passed],
        ['Tests rerun', r.tests_executed_now],
        ['Current build verified', r.current_build_verified]
      ]
      finding = 'A historical quality report was inspected. Fresh tests were not executed by this workflow.'
      break
    case 'regulatory_readiness_review':
      metrics = Object.entries(obj(a.counts))
      finding = 'Disclosure readiness was assessed against the recorded regulatory register. Legal applicability and current regulatory status require human review.'
      break
  }

  return {metrics,finding}
}



function requirementSections(data: IntelligenceAnalysis) {
  const mapping = data.assessment.requirement_mapping

  if (!mapping) return `
    <h2>Requirement traceability</h2>
    <p>Explicit mappings were not recorded in this historical analysis.</p>`

  if (mapping.result_sha256 !== data.verification_result_sha256) {
    return `<h2>Requirement traceability</h2>
      <p>Mapping unavailable: result reference mismatch.</p>`
  }

  return `
    <h2>Requirement traceability</h2>
    <p>Candidate mapped controls:
      ${esc(mapping.candidate_mapped_control_count)}
      of ${esc(mapping.control_count)}.</p>
    <p>Unmapped controls: ${esc(mapping.unmapped_control_count)}</p>
    <p>Reviewed passages: ${esc(mapping.reviewed_passage_count)}</p>
    <p>Reviewed relationships: ${esc(mapping.reviewed_relationship_count)}</p>
    <p>Clause assessments: ${esc(mapping.clause_assessments_performed)}</p>
    <p>Repository: ${esc(mapping.repository_status)}</p>
    <p>Mapping coverage is not a compliance score.</p>

    ${mapping.mappings.map(control => `
      <section class="stage">
        <h3>${esc(control.control_name)}</h3>
        <small>${esc(control.control_id)}</small>
        <p>Technical status: ${esc(control.technical_status)}</p>
        <p>${esc(control.technical_finding)}</p>

        ${control.references.length
          ? control.references.map(ref => `
            <section>
              <p><b>${esc(ref.document_version)}</b></p>
              <p>${esc(ref.section)}</p>
              <p>${esc(ref.passage_id)} · ${esc(ref.source_id)}</p>
              <p>Passage review: ${esc(ref.passage_review_status)}</p>
              <p>Relationship review: ${esc(ref.relationship_review_status)}</p>
              <p>Clause assessment: ${esc(ref.clause_assessment)}</p>
              <p class="source-url">${esc(ref.source_url)}</p>
              <p class="source-url">Passage digest:
                ${esc(ref.passage_sha256)}</p>
            </section>
          `).join('')
          : '<p>No explicit passage mapping established.</p>'}

        <p>Mandatory applicability:
          ${esc(control.mandatory_applicability)}</p>
        <p>Corrective action:
          ${esc(control.corrective_action || 'None recorded')}</p>
        <p class="source-url">Control digest:
          ${esc(control.control_sha256)}</p>
      </section>
    `).join('')}

    <h3>Mapping limitations</h3>
    ${mapping.limitations.map(item => `<p>${esc(item)}</p>`).join('')}
    <p>Legal compliance: ${esc(mapping.legal_compliance)}</p>
    <p>Independent assurance: ${esc(mapping.independent_assurance)}</p>
    <p class="source-url">Mapping digest:
      ${esc(mapping.mapping_sha256)}</p>
    <p class="source-url">Result digest:
      ${esc(mapping.result_sha256)}</p>
    <small>${esc(mapping.mapping_version)}</small>
  `
}

function intelligenceSections(data: IntelligenceAnalysis | null) {
  if (!data) return `
    <h2>Intelligence assessment</h2>
    <p>Advisory analysis was not available at export time.
    This report contains the recorded verification only.</p>`

  const assessment = data.assessment
  const intelligence = data.intelligence
  const guidance = intelligence.standards_interpretation
  const citations = guidance?.citations || []
  const actions = intelligence.recommended_actions || []

  const mode = intelligence.status === 'model_assisted'
    ? `${intelligence.model || 'Local model'} assisted`
    : intelligence.status === 'WITHHELD'
      ? 'Analysis withheld'
      : 'Deterministic analysis'

  return `
    <h2>Intelligence assessment</h2>
    <p><small>Analysis mode: ${esc(mode)}</small></p>
    <p>${esc(intelligence.analysis)}</p>

    <h2>Technical control assessment</h2>
    <div class="metrics">
      ${Object.entries(assessment.counts).map(([k,v]) =>
        `<div class="metric">
          <small>${esc(label(k))}</small>
          <strong>${esc(v)}</strong>
        </div>`
      ).join('')}
    </div>

    ${assessment.controls.map(c => `
      <section class="stage">
        <h3>${esc(c.name)}</h3>
        <small>${esc(c.control_id)}</small>
        <p><span class="status ${tone(c.status)}">
          ${esc(label(c.status))}
        </span></p>
        <p>${esc(c.detail)}</p>
        <p><b>Standards relationship:</b>
          ${c.reference_ids?.length
            ? esc(c.reference_ids.join(', '))
            : 'Internal technical control'}
        </p>
        ${c.corrective_action
          ? `<p><b>Next action:</b>
              ${esc(c.corrective_action)}</p>`
          : ''}
      </section>`
    ).join('')}

    ${requirementSections(data)}

    <h2>Standards guidance</h2>
    <p>${esc(guidance?.analysis ||
      'No usable candidate guidance is available.')}</p>

    ${citations.map(c => `
      <section class="stage">
        <h3>${esc(c.source_id)}</h3>
        <p>${esc(c.document_version)}</p>
        <p>${esc(c.section)}</p>
        <p><small>${esc(c.passage_id)} ·
          ${esc(c.review_status)}</small></p>
        <p class="source-url">${esc(c.source_url)}</p>
      </section>`
    ).join('')}

    <p>Candidate references are not confirmed mandatory
    requirements or authoritative clause-level assessments.</p>

    <h2>Recommended corrective actions</h2>
    ${actions.length
      ? `<ol>${actions.map(a =>
          `<li>${esc(a.text)}</li>`
        ).join('')}</ol>`
      : '<p>No corrective recommendations available.</p>'}

    <h2>Verification integrity reference</h2>
    <p class="source-url">
      ${esc(data.verification_result_sha256)}
    </p>
    <small>${esc(data.pipeline_version)}</small>
  `
}

export function downloadHtmlReport(
  result: VerificationResult,
  title: string,
  sessionId: string,
  analysis: IntelligenceAnalysis | null = null
) {
  const {execution_trace: trace, ...findings} = result
  const {metrics,finding} = summary(result)
  const narrative = energyNarrative(result)

  const html = `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>VERIDIAN | ${esc(title)}</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#f3f5f2;color:#18392b;
font:15px/1.65 system-ui,sans-serif}
main{max-width:1050px;margin:32px auto;background:white;
padding:56px;border:1px solid #dce4dd}
header{border-bottom:1px solid #ccd8cf;padding-bottom:28px}
.brand{font-size:18px;letter-spacing:.28em;font-weight:650}
small{color:#627368}
h1{font-size:clamp(30px,5vw,46px);line-height:1.15;
font-weight:500;letter-spacing:-.04em;margin:32px 0 18px}
h2{font-size:21px;font-weight:550;margin:36px 0 16px}
.status{display:inline-block;padding:5px 12px;
border-radius:4px;font-size:12px;text-transform:capitalize}
.green{background:#e9f4eb;color:#21663b}
.amber{background:#fff3d9;color:#895900}
.red{background:#fae9e7;color:#a33429}
.neutral{background:#edf0ed;color:#4e6054}
.metrics{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));
border:1px solid #dce4dd;margin:26px 0}
.metric{padding:20px;border-right:1px solid #dce4dd}
.metric small{display:block;text-transform:capitalize}
.metric strong{display:block;font-size:25px;font-weight:500;
margin-top:8px;overflow-wrap:anywhere}
.stage{border-left:2px solid #c3d4c7;padding:12px 20px;
margin:14px 0;break-inside:avoid}
.stage h3{font-size:16px;margin:0 0 8px;font-weight:550;
text-transform:capitalize}
details{margin:12px 0}
summary{cursor:pointer;color:#486c56;font-size:13px}
dl{margin:8px 0}
dl>div{display:grid;grid-template-columns:minmax(100px,30%) 1fr;
gap:12px;border-bottom:1px solid #e4eae4;padding:8px 0}
dt{text-transform:capitalize;color:#617267;font-size:12px}
dd{margin:0;overflow-wrap:anywhere;font-size:13px}
footer{border-top:1px solid #ccd8cf;margin-top:40px;
padding-top:20px;font-size:12px;color:#627368}
button{background:#173b2b;color:white;border:0;
padding:10px 18px;border-radius:5px;cursor:pointer}
.formula{padding:20px;background:#f2f7f3;
      border-left:3px solid #398562;font-weight:600}
    .source-url{font-size:12px;overflow-wrap:anywhere}
    li{margin:10px 0}
    @media(max-width:650px){main{margin:0;padding:24px}}
@media print{body{background:white}main{margin:0;padding:0;border:0}
button{display:none}.metrics{break-inside:avoid}
.status{-webkit-print-color-adjust:exact;print-color-adjust:exact}}
</style>
</head>
<body>
<main>
<header>
<div class="brand">VERIDIAN</div>
<small>Carbon Credits &amp; ESG Data Verification</small>
<h1>${esc(title)}</h1>
<span class="status ${tone(result.status)}">${esc(label(result.status))}</span>
<p><small>Exported ${esc(new Date().toISOString())}</small></p>
<button onclick="window.print()">Print report</button>
</header>

<h2>01 — Verification summary</h2>
<div class="metrics">${metrics.map(([k,v]) =>
  `<div class="metric"><small>${esc(label(k))}</small>
  <strong>${fields(v)}</strong></div>`
).join('')}</div>
<p>${esc(finding)}</p>

${narrative ? `
      <h2>Quantitative analysis</h2>
      <p>${esc(narrative.explanation)}</p>
      <div class="formula">${esc(narrative.formula)}</div>
      <h3>What this means</h3>
      <p>${esc(narrative.implication)}</p>
      <p>${esc(narrative.limitation)}</p>
    ` : ''}

    ${intelligenceSections(analysis)}

    <h2>Execution history</h2>
${trace.map((event,i) => `<section class="stage">
<h3>${i+1}. ${esc(label(event.stage))}</h3>
<span class="status ${tone(event.status)}">${esc(label(event.status))}</span>
<small> &nbsp; ${esc(event.duration_ms)} ms</small>
<details><summary>Supporting evidence</summary>
${fields(event.result)}</details>
</section>`).join('')}

<h2>Conclusion and assurance limitations</h2>
<p>This report reproduces recorded system results.
It does not establish independent certification,
legal compliance or third-party assurance.</p>

<h2>Technical evidence</h2>
<details><summary>Complete verification record</summary>
${fields(findings)}</details>
<small>Session: ${esc(sessionId)}</small>

<footer>Developed by Haziq</footer>
</main>
</body>
</html>`

  const url = URL.createObjectURL(
    new Blob([html],{type:'text/html;charset=utf-8'})
  )
  const link = document.createElement('a')
  link.href = url
  link.download = `VERIDIAN-${result.workflow.replace(/[^a-z0-9_-]/gi,'_')}.html`
  link.click()
  setTimeout(()=>URL.revokeObjectURL(url),1000)
}
