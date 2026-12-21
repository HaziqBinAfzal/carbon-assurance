import TechnologyArchitecture from './components/workspace/TechnologyArchitecture'
import ExamRequirements from './components/workspace/ExamRequirements'
import EvidenceComparison from './components/workspace/EvidenceComparison'
import AuditorWorkspace from './auditor/AuditorWorkspace'
import VerificationCore from './components/workspace/VerificationCore'
import StandardsIntelligence from './components/workspace/StandardsIntelligence'
import type { IntelligenceAnalysis } from './core/api'
import { useRef } from 'react'
import ReadableEvidence from './components/workspace/ReadableEvidence'
import { downloadHtmlReport } from './core/htmlReport'
import VerificationSummary from './components/workspace/VerificationSummary'
import ObservabilityDashboard from './components/workspace/ObservabilityDashboard'
import ProcessingArchitecture from './components/workspace/ProcessingArchitecture'
import Records from './components/workspace/Records'
import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { api, ApiError } from './core/api'
import type { User, Plan, VerificationResult, Session } from './core/api'


import { examDomains } from './core/examDomains'
import { demonstrations } from './digital-twin/demonstrations'
import './App.css'
import './WorkspaceRefinement.css'
import './ProductRefinement.css'

type Approval = {
  sessionId: string
  file: File
  instruction: string
  confirmation: NonNullable<Plan['confirmation']>
}

export default function App() {
  const [entered,setEntered] = useState(false)
  const [outcomeScreen,setOutcomeScreen] =
    useState<'observability'|'report'>('observability')
  const [reportTab,setReportTab] = useState<
    'Overview'|'Standards'|'Evidence'|'Audit Trail'
  >('Overview')
  const [user,setUser] = useState<User|null>(null)
  const [loading,setLoading] = useState(true)
  const [username,setUsername] = useState('haziq-demo')
  const [password,setPassword] = useState('')
  const [selected,setSelected] = useState('electricity')

  const [file,setFile] = useState<File|null>(null)

  const [approval,setApproval] = useState<Approval|null>(null)
  const [result,setResult] = useState<VerificationResult|null>(null)
  const [analysis,setAnalysis] = useState<IntelligenceAnalysis|null>(null)
  const [analysisLoading,setAnalysisLoading] = useState(false)
  const [analysisError,setAnalysisError] = useState('')
  const [runId,setRunId] = useState('')
  const analysisEpoch = useRef(0)

  function clearAnalysis(){
    analysisEpoch.current++
    setAnalysis(null)
    setAnalysisLoading(false)
    setAnalysisError('')
    setRunId('')
  }

  async function loadAnalysis(sid:string,rid:string,generate:boolean){
    const epoch=++analysisEpoch.current
    setRunId(rid)
    setAnalysis(null)
    setAnalysisLoading(true)
    setAnalysisError('')
    try{
      let response=await api.analysis(sid,rid)
      if(generate && !response.intelligence &&
         epoch===analysisEpoch.current)
        response=await api.generateAnalysis(sid,rid)
      if(epoch===analysisEpoch.current)
        setAnalysis(response.intelligence)
    }catch(e){
      if(epoch===analysisEpoch.current){
        if(e instanceof ApiError && e.status===401)
          handleError(e)
        else setAnalysisError(
          e instanceof Error ? e.message : String(e)
        )
      }
    }finally{
      if(epoch===analysisEpoch.current)
        setAnalysisLoading(false)
    }
  }
  const [inspectArchitecture,setInspectArchitecture] = useState(false)
  const [busy,setBusy] = useState('')
  const [error,setError] = useState('')
  const [panel,setPanel] = useState<'records'|'requirements'|null>(null)
  const [auditOpen,setAuditOpen] = useState(false)
  const isAuditor = user?.role === 'auditor'
  const showAudit = auditOpen || isAuditor
  const [sessionId,setSessionId] = useState('')
  const [sessions,setSessions] = useState<Session[]>([])
  const [sessionsLoading,setSessionsLoading] = useState(false)
  const [sessionsError,setSessionsError] = useState('')
  const [sessionRefresh,setSessionRefresh] = useState(0)
  useEffect(()=>{
    if(!user || user.role==='auditor')return
    let active=true
    setSessionsLoading(true)
    setSessionsError('')
    api.sessions().then(r=>{if(active)setSessions(r.sessions)})
      .catch(e=>{if(active)setSessionsError(e instanceof Error ? e.message : String(e))})
      .finally(()=>{if(active)setSessionsLoading(false)})
    return ()=>{active=false}
  },[user,sessionRefresh])
  async function ensureSession(title:string){
    if(sessionId)return sessionId
    const session=await api.createSession(title.slice(0,200))
    setSessionId(session.id)
    setSessions(old=>[session,...old])
    return session.id
  }
  function resetVerification(){
    setOutcomeScreen('observability')
    setReportTab('Overview')
    setInspectArchitecture(false)
    clearAnalysis()
    setSessionId('')
    setResult(null)
    setApproval(null)
    setFile(null)
    setError('')
  }

  async function openVerification(id:string){
    if(!id)return
    setBusy('Loading verification')
    setError('')
    try{
      const details=await api.session(id)
      const latest=details.runs.filter(
        r=>r.status==='completed'
      ).at(-1)
      if(!latest)throw new Error('This session has no completed verification yet.')
      resetVerification()
      setSessionId(id)
      setPanel(null)
      setResult(latest.result)
      void loadAnalysis(id,latest.id,false)
      const d=demonstrations.find(
        d=>d.workflow===latest.workflow
      )
      if(d)setSelected(d.id)
    }catch(e){handleError(e)}
    finally{setBusy('')}
  }

  const demo = demonstrations.find(d=>d.id===selected)!

  useEffect(()=>{
    api.me().then(setUser).catch(e=>{
      if(!(e instanceof ApiError && e.status===401))
        setError(String(e))
    }).finally(()=>setLoading(false))
  },[])

  useEffect(()=>{
    window.scrollTo({top:0,left:0,behavior:'instant'})
  },[entered,auditOpen,panel,inspectArchitecture,outcomeScreen,reportTab])
  useEffect(()=>{if(approval)document.querySelector('.approval')?.scrollIntoView({block:'nearest'})},[approval])

  function handleError(e: unknown) {
    if(e instanceof ApiError && e.status===401){
      setUser(null)
      setAuditOpen(false)
      setPanel(null)
      resetVerification();setSessions([])
      setSessionsError('')
    }
    setError(e instanceof Error ? e.message : String(e))
  }

  async function login(e: FormEvent) {
    e.preventDefault()
    setBusy('Authenticating')
    setError('')
    try {
      await api.login(username,password)
      setUser(await api.me())
    } catch(e){handleError(e)}
    finally{setPassword('');setBusy('')}
  }

  async function prepare(command: string, input: File) {
    setReportTab('Overview')
    setOutcomeScreen('observability')
    setInspectArchitecture(true)
    clearAnalysis()
    setPanel(null)
    setBusy('Preparing verification')
    setError('')
    setResult(null)
    try {

      const id=await ensureSession(command)
      const plan=await api.plan(id,command,input,demo.workflow)
      if(plan.decision!=='confirmation_required' ||
        !plan.confirmation || plan.execution_authorized!==false)
        throw new Error(plan.reason || 'Execution not authorized')
      const matched=demonstrations.find(
        d=>d.workflow===plan.confirmation?.workflow
      )
      if(!matched || matched.workflow!==demo.workflow)throw new Error('Unsupported verification workflow')
      setSelected(matched.id)
      setApproval({
        sessionId:id,file:input,
        instruction:command,
        confirmation:plan.confirmation,
      })
    }catch(e){handleError(e)}
    finally{setBusy('')}
  }

  async function execute() {
    if(!approval)return
    const pending=approval
    setApproval(null)
    setPanel(null)
    setBusy('Executing verification')
    setError('')
    try{
      if(Date.parse(pending.confirmation.expires_at)<=Date.now())
        throw new Error('Approval expired. Prepare the verification again.')
      const response=await api.execute(
        pending.sessionId,pending.instruction,pending.file,
        pending.confirmation.confirmation_token,
      )
      setResult(response.result);setFile(null)
      void loadAnalysis(
        pending.sessionId,response.run_id,true
      )
      setSessionRefresh(v=>v+1)
    }catch(e){handleError(e)}
    finally{setBusy('')}
  }

  async function logout(){
    setBusy('Signing out')
    try{
      await api.logout()
      setAuditOpen(false)
      setPanel(null)
      resetVerification();setSessions([])
      setSessionsError('')
      setUser(null)
      setResult(null)
      setApproval(null)
      setFile(null)
    }catch(e){handleError(e)}
    finally{setBusy('')}
  }

  if(!entered || loading || !user)return (
    <main className="veridian-landing">
      <div className="wordmark">carbon-assurance</div>
      <section>
        <small>CARBON INTELLIGENCE & EVIDENCE ASSURANCE</small>
        <h1>Can this climate<br/>claim be verified?</h1>
        <p>Trace the evidence. Examine the calculations. Understand the integrity of carbon credits and ESG disclosures.</p>
        <button className="primary enter-workspace"
          disabled={loading}
          onClick={()=>setEntered(true)}>
          {loading?'Connecting…':'Enter workspace →'}
        </button>
      </section>
      <footer>Developed by Haziq</footer>

      {entered && !loading && !user &&
        <div className="access-overlay">
          <form className="access-modal" onSubmit={login}
            role="dialog" aria-modal="true"
            aria-label="Workspace access">
            <h2>Workspace access</h2>
            <label className="access-field">Username
              <input autoFocus aria-label="Username" value={username}
                autoComplete="username"
                onChange={e=>setUsername(e.target.value)} required/>
            </label>
            <label className="access-field">Password
              <input aria-label="Password" type="password"
                autoComplete="current-password" value={password}
                onChange={e=>setPassword(e.target.value)} required/>
            </label>
            <button className="primary" disabled={!!busy}>
              {busy?'Connecting…':'Continue'}
            </button>
            <button type="button" disabled={!!busy}
              onClick={()=>setEntered(false)}>Cancel</button>
            {error&&<p className="error">{error}</p>}
          </form>
        </div>}
    </main>
  )

  async function submit(e:FormEvent){
    e.preventDefault()
    if(busy||approval||!file)return
    await prepare(demo.instruction,file)
  }

  async function example(id:string){
    const item=demonstrations.find(d=>d.id===id)
    if(!item||busy||approval)return
    setBusy('Loading demonstration')
    try{
      const response=await fetch(`/demonstrations/${id}.csv`)
      if(!response.ok)throw new Error('Evidence unavailable')
      setFile(new File([await response.blob()],`${id}.csv`,{type:'text/csv'}))
      setSelected(id)
      setError('')
    }catch(e){handleError(e)}
    finally{setBusy('')}
  }

  const processing = !!approval ||
    busy === 'Preparing verification' ||
    busy === 'Executing verification' ||
    (analysisLoading && inspectArchitecture)

  const showRequirements = panel==='requirements'
  const showRecords = panel==='records'
  const showArchitecture = !showRequirements && !showRecords && (processing || inspectArchitecture)
  const showReport = !showRequirements && !showRecords && !!result && !showArchitecture
  const showCore = !showRequirements && !showRecords && !showArchitecture && !showReport
  const navBusy = !!busy || !!approval || analysisLoading
  const retryAnalysis = ()=>{
    if(sessionId && runId)void loadAnalysis(sessionId,runId,true)
  }
  const openStandards = ()=>{
    setOutcomeScreen('report')
    setReportTab('Standards')
    setInspectArchitecture(false)
  }

  return <main className={`workspace intelligent-workspace product-refined ${
    showAudit ? 'screen-audit' :
    (showRecords || showRequirements) ? 'screen-records' :
    showArchitecture ? 'screen-architecture' :
    showReport ? 'screen-report' : 'screen-core'
  }`}>
    <header className="masthead">
      <button className="brand-home"
        disabled={!!busy||!!approval}
        onClick={()=>setEntered(false)}
        aria-label="Return home">
        carbon-assurance
      </button>


      <nav className="veridian-navigation"
        aria-label="Workspace navigation">




        {!isAuditor && <>
        <button
          className={(showCore || showReport) && !showAudit ? 'nav-active' : ''}
          aria-current={(showCore || showReport) && !showAudit ? 'page' : undefined}
          disabled={navBusy}
          onClick={()=>{
            setAuditOpen(false)
            setPanel(null)
            setInspectArchitecture(false)
          }}>
          Workspace
        </button>

        <button
          className={showArchitecture && !showAudit ? 'nav-active' : ''}
          aria-current={showArchitecture && !showAudit ? 'page' : undefined}
          disabled={navBusy}
          onClick={()=>{
            setAuditOpen(false)
            setPanel(null)
            setInspectArchitecture(true)
          }}>
          Architecture
        </button>




        </>}

        <button
          className={showAudit ? 'nav-active' : ''}
          aria-current={showAudit ? 'page' : undefined}
          disabled={navBusy}
          onClick={()=>setAuditOpen(true)}>
          Audit
        </button>

        {!isAuditor && <>
        <button
          className={showRecords && !showAudit ? 'nav-active' : ''}
          aria-current={showRecords && !showAudit ? 'page' : undefined}
          disabled={navBusy}
          onClick={()=>{
            setAuditOpen(false)
            setInspectArchitecture(false)
            setPanel('records')
          }}>
          Records
        </button>
        </>}

        {!isAuditor && <button className={showRequirements && !showAudit ? 'nav-active' : ''}
          aria-current={showRequirements && !showAudit ? 'page' : undefined}
          disabled={navBusy} onClick={()=>{setAuditOpen(false);setInspectArchitecture(false);setPanel('requirements')}}>Requirements</button>}
      </nav>

<details className="workspace-menu">
        <summary aria-label="Workspace controls">···</summary>
        <div className="workspace-menu-content">
          <button disabled={navBusy}
            onClick={logout}>Lock workspace</button>
        </div>
      </details>
    </header>

    {showAudit && <div className="veridian-auditor-host">
      <AuditorWorkspace canRecordDecision reviewKind={isAuditor ? "EXTERNAL_AUDITOR" : "INTERNAL_REVIEW"} />
    </div>}

    {!isAuditor && !showAudit && <div
      className="veridian-existing-workspace">
    <div className="intelligence-main">

      <div className="main-canvas" hidden={showReport}>
        {showRequirements ? <ExamRequirements role={user.role}
          openAudit={()=>setAuditOpen(true)}
          openWorkflow={id=>{if(!demonstrations.some(d=>d.id===id))return;resetVerification();setPanel(null);setSelected(id)}}/> : showRecords ? <Records
          sessions={sessions}
          loading={sessionsLoading}
          historyError={sessionsError}
          opening={busy==='Loading verification'}
          currentSession={sessionId}
          openVerification={openVerification}
          refresh={()=>setSessionRefresh(v=>v+1)}
        /> :
<>
  {showCore && (
<div className="veridian-command-center">
  <header className="vc-heading">
    <h1>Intelligence built on evidence.</h1>
    <p>Choose a verification workflow and attach supporting evidence.</p>
  </header>
  <VerificationCore phase={
    error ? 'Review error' :
    approval ? 'Awaiting approval' :
    analysisLoading ? 'Analyzing evidence' :
    busy || (result
      ? 'Result recorded'
      : 'Ready for verification')
  }/>

  </div>
  )}
  {showArchitecture && (
    <div className="engineering-screen">
      <header className="engineering-screen-header">
        <div>
          <h1>Verification architecture</h1>
          <p>{result?'Recorded workflow':'Selected workflow'}: {demo.name}</p>
        </div>
        {!processing && <button onClick={()=>
          setInspectArchitecture(false)}>
          {result?'Open verification result →':'Back to workspace'}
        </button>}
      </header>
<section className="vc-architecture">



    <ProcessingArchitecture
            analysis={result && analysis?.workflow === result.workflow ? analysis : null}
            onOpenStandards={openStandards}
            trace={result?.execution_trace}
            onModuleSelect={()=>{}}
            phase={error?'Review error':
              approval?'Awaiting approval':
              analysisLoading?'Analyzing evidence':busy||(result?'Result recorded':'Ready for verification')}
            engine={
              result
                ? demonstrations.find(d=>d.workflow===result.workflow)?.engine||''
                : approval||busy==='Executing verification'
                  ? demo.engine : ''
            }
            filename={approval?.file.name||file?.name}
            recorded={!!result}
            failed={!!error}
          />
  </section>
  {!processing && <TechnologyArchitecture openRequirements={()=>{setInspectArchitecture(false);setPanel('requirements')}}/>}
    </div>
  )}
</>

        }
      </div>

      <div className="activity-area">
      {approval&&<section className="approval">
        <div>
          <small>Approval required</small>
          <h2>{demo.name}</h2>
          <p>{approval.instruction}</p>
          <p className="approval-file">{approval.file.name} · {approval.confirmation.evidence_size.toLocaleString()} bytes</p>
          <details><summary>Evidence integrity reference</summary>
            <code>{approval.confirmation.evidence_sha256}</code>
          </details>
        </div>
        <button onClick={()=>{
          setApproval(null)
          setInspectArchitecture(false)
        }}>Cancel</button>
        <button className="primary" onClick={execute}>
          Approve & execute
        </button>
      </section>}

      {showReport&&result&&<section className="results">
        <header className="result-header">
          <div>
            <small>{outcomeScreen==='observability'?'Verification analytics':'Verification report'}</small>
            <h1>{demonstrations.find(d=>d.workflow===result.workflow)?.name ?? result.workflow.replaceAll('_',' ')}</h1>
            <span className="result-status" data-tone={/discrepanc|failed|review_required/i.test(result.status)?'warning':'neutral'}>
              {result.status.replaceAll('_',' ')}
            </span>
          </div>
          <div className="result-header-actions">
            <button disabled={navBusy} onClick={()=>setInspectArchitecture(true)}>View architecture</button>
            <button className="primary" disabled={navBusy} onClick={resetVerification}>New verification</button>
          </div>
        </header>
        <aside className="result-boundary">
          <span>Technical assessment</span>
          <span>Legal compliance: not determined</span>
          <span>Independent assurance: not granted</span>
        </aside>
        <div className="outcome-navigation" aria-label="Verification result views">
          <button onClick={()=>setOutcomeScreen('observability')}
            aria-pressed={outcomeScreen==='observability'}>
            Verification Analytics
          </button>
          <button onClick={()=>{setOutcomeScreen('report');setReportTab('Overview')}}
            aria-pressed={outcomeScreen==='report'}>
            Verification report
          </button>
        </div>

        {outcomeScreen==='report'&&
        <nav className="esg-tabs"
          aria-label="Report sections">
          {(['Overview','Standards',
            'Evidence','Audit Trail'] as const).map(tab=>
            <button key={tab}
              aria-pressed={reportTab===tab}
              onClick={()=>setReportTab(tab)}>
              {tab}
            </button>
          )}
        </nav>}

        {outcomeScreen==='observability'&&!analysis&&<section className="analysis-availability">
          <p role="status">{analysisLoading?'Retrieving recorded analysis…':analysisError||'Supporting analysis is not available yet.'}</p>
          {!analysisLoading&&<button disabled={navBusy||!runId} onClick={retryAnalysis}>Generate or retry analysis</button>}
        </section>}
        {outcomeScreen==='observability'&&
          <ObservabilityDashboard
            result={result}
            analysis={analysis}
            openStandards={openStandards}
            openReport={()=>{
              setOutcomeScreen('report')
              setReportTab('Overview')
            }}
          />}

        {outcomeScreen==='report'&&
        <div className="esg-tab-content">
          {reportTab==='Overview'&&<>
            <VerificationSummary result={result}/>
            {analysis && <section className="report-review-summary">
              <h3>Review priorities</h3>
              <p>{analysis.assessment.controls.length} recorded technical controls. {analysis.assessment.controls.filter(c=>c.status!=='PASSED').length} have not passed.</p>
              <div className="report-priority-list">
                {analysis.assessment.controls.filter(c=>c.corrective_action).slice(0,3).map(c=>
                  <article key={c.control_id}><strong>{c.name}</strong><p>{c.corrective_action}</p></article>
                )}
              </div>
              <button onClick={()=>setOutcomeScreen('observability')}>View all technical findings and actions →</button>
            </section>}
            <div className="esg-overview-links">
              <button onClick={openStandards}>Review standards →</button>
              <button onClick={()=>setReportTab('Evidence')}>Inspect recorded evidence →</button>
            </div>
          </>}

          {reportTab==='Standards'&&<>
            <EvidenceComparison
              value={(analysis?.assessment as {evidence_comparison?: unknown} | undefined)?.evidence_comparison}
              resultDigest={analysis?.verification_result_sha256 ?? ''}
              workflow={result.workflow}
            />
            <StandardsIntelligence data={analysis} loading={analysisLoading}
              error={analysisError} retry={retryAnalysis}/>
          </>}

          {reportTab==='Evidence'&&<section className="report-evidence-panel">
            <h3>Recorded evidence and findings</h3>
            <p>Inspect the underlying result exactly as it was recorded. Integrity references identify the record; they do not authenticate its source.</p>
            <ReadableEvidence value={Object.fromEntries(
              Object.entries(result).filter(([key])=>key!=='execution_trace')
            )}/>
            {analysis && <details className="report-detail">
              <summary>Recorded technical assessment and result fingerprint</summary>
              <ReadableEvidence value={{
                verification_result_sha256:analysis.verification_result_sha256,
                pipeline_version:analysis.pipeline_version,
                status:analysis.assessment.status,
                controls:analysis.assessment.controls
              }}/>
            </details>}
          </section>}

          {reportTab==='Audit Trail'&&<section className="report-evidence-panel">
            <h3>Execution history</h3>
            <p>These stages and durations were recorded by the verification engine.</p>
            {!result.execution_trace.length&&<p>No execution events were recorded.</p>}
            {result.execution_trace.map((event,i)=>
              <details className="trace-event" key={i}>
                <summary>
                  <span>{i+1}. {event.stage.replaceAll('_',' ')}</span>
                  <small>{event.status} · {event.duration_ms} ms</small>
                </summary>
                <ReadableEvidence value={event.result}/>
              </details>
            )}
          </section>}
        </div>}
        {outcomeScreen==='report'&&<div className="report-actions">
          <button onClick={()=>downloadHtmlReport(
            result,
            demonstrations.find(d=>d.workflow===result.workflow)?.name || result.workflow,
            sessionId,analysis
          )}>Export full report</button>
        </div>}

      </section>}

      {error&&<p className="error notice product-notice" role="alert">{error}</p>}
      {busy&&<p className="thinking product-notice" role="status">{busy}…</p>}

      </div>
      <div className="verification-dock" hidden={!showCore}>
        <form onSubmit={submit}>
          <div className="workflow-selection-title">
            <strong>Verify evidence</strong>
            <span>{demo.category} · {demo.scope}</span>
          </div>
          <div className="verification-controls">
            <select aria-label="Verification type"
              value={selected} disabled={!!busy||!!approval}
              onChange={e=>{
                resetVerification()
                setSelected(e.target.value)
              }}>
              {Object.entries(examDomains).map(([engine,domain]) =>
                <optgroup key={engine} label={domain[0]}>
                  {demonstrations.filter(d=>d.engine===(engine==='claims'?'greenwashing':engine)).map(d=>
                    <option key={d.id} value={d.id}>{d.name} · {d.scope}</option>
                  )}
                </optgroup>
              )}
            </select>

            <label className="evidence-upload">
              <svg width="18" height="18"
                viewBox="0 0 24 24" fill="none"
                stroke="currentColor" strokeWidth="1.6"
                aria-hidden="true">
                <path d="M12 16V3m-5 5 5-5 5 5"/>
                <path d="M4 16v4h16v-4"/>
              </svg>
              <span>Attach evidence</span>
              <input type="file" accept=".csv,text/csv"
                disabled={!!busy||!!approval}
                onChange={e=>{
                  const next=e.target.files?.[0]
                  e.target.value=''
                  if(!next)return
                  if(!next.name.toLowerCase().endsWith('.csv') || next.size===0 || next.size>1048576){
                    setFile(null)
                    setError('Select a non-empty CSV file no larger than 1 MiB.')
                    return
                  }
                  setFile(next)
                  clearAnalysis()
                  setResult(null)
                  setPanel(null)
                  setError('')
                }}/>
            </label>

            <button type="button"
              disabled={!!busy||!!approval}
              onClick={()=>void example(selected)}>
              Load example
            </button>

            <button className="primary"
              disabled={!!busy||!!approval||!file}>
              Verify evidence →
            </button>
          </div>

          <div className="evidence-caption">
            <span>{file?file.name:'Attach a CSV file (up to 1 MiB), or load the workflow example.'}</span>
            {file&&<button type="button"
              disabled={!!busy||!!approval}
              onClick={()=>setFile(null)}>Remove</button>}
          </div>
        </form>
      </div>
    </div>

    </div>}

    <footer>
      <span>Developed by Haziq</span>

    </footer>
  </main>
}
