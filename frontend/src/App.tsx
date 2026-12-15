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


import { demonstrations } from './digital-twin/demonstrations'
import './App.css'
import './WorkspaceRefinement.css'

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
    'Overview'|'Analytics'|'Standards'|'Evidence'|'Audit Trail'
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
  const [panel,setPanel] = useState<'records'|null>(null)
  const [auditOpen,setAuditOpen] = useState(false)
  const isAuditor = user?.role === 'auditor'
  const showAudit = auditOpen || isAuditor
  const [sessionId,setSessionId] = useState('')
  const [sessions,setSessions] = useState<Session[]>([])
  useEffect(()=>{
    if(!user || user.role==='auditor')return
    let active=true
    api.sessions().then(r=>{if(active)setSessions(r.sessions)}).catch(e=>{if(active)setError(String(e))})
    return ()=>{active=false}
  },[user])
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
      resetVerification()
      setSessionId(id)
      const latest=details.runs.filter(
        r=>r.status==='completed'
      ).at(-1)
      if(latest){
        setResult(latest.result)
        void loadAnalysis(id,latest.id,false)
        const d=demonstrations.find(
          d=>d.workflow===latest.workflow
        )
        if(d)setSelected(d.id)
      }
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

  useEffect(()=>{if(approval)document.querySelector('.approval')?.scrollIntoView({block:'nearest'})},[approval])

  function handleError(e: unknown) {
    setError(e instanceof Error ? e.message : String(e))
    if(e instanceof ApiError && e.status===401){
      setUser(null)
      setAuditOpen(false)
      resetVerification();setSessions([])
      setApproval(null)
      setResult(null)
    }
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
      setSessions((await api.sessions()).sessions)
    }catch(e){handleError(e)}
    finally{setBusy('')}
  }

  async function logout(){
    setBusy('Signing out')
    try{
      await api.logout()
      setAuditOpen(false)
      resetVerification();setSessions([])
      setUser(null)
      setResult(null)
      setApproval(null)
      setFile(null)
    }catch(e){handleError(e)}
    finally{setBusy('')}
  }

  if(!entered || loading || !user)return (
    <main className="veridian-landing">
      <div className="wordmark">VERIDIAN</div>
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
            <input aria-label="Username" value={username}
              autoComplete="username"
              onChange={e=>setUsername(e.target.value)} required/>
            <input aria-label="Password" type="password"
              autoComplete="current-password" value={password}
              onChange={e=>setPassword(e.target.value)} required/>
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
    analysisLoading

  const showArchitecture = processing || inspectArchitecture
  const showReport = !!result && !showArchitecture
  const showCore = !showArchitecture && !showReport

  return <main className={`workspace intelligent-workspace ${
    showArchitecture ? 'screen-architecture' :
    showReport ? 'screen-report' : 'screen-core'
  }`}>
    <header className="masthead">
      <button className="brand-home"
        disabled={!!busy||!!approval}
        onClick={()=>setEntered(false)}
        aria-label="Return home">
        VERIDIAN
      </button>


      <nav className="veridian-navigation"
        aria-label="Workspace navigation">




        {!isAuditor && <>
        <button
          className={showCore && !panel && !showAudit ? 'nav-active' : ''}
          disabled={!!busy||!!approval||analysisLoading}
          onClick={()=>{
            setAuditOpen(false)
            setPanel(null)
            setInspectArchitecture(false)
            if(result) resetVerification()
          }}>
          Workspace
        </button>

        <button
          className={showArchitecture && !showAudit ? 'nav-active' : ''}
          disabled={!!busy||!!approval||analysisLoading}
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
          aria-pressed={showAudit}
          disabled={!!busy||!!approval||analysisLoading}
          onClick={()=>setAuditOpen(true)}>
          Audit
        </button>

        {!isAuditor && <>
        <button
          disabled={!!busy||!!approval||analysisLoading}
          onClick={()=>{
            setAuditOpen(false)
            setInspectArchitecture(false)
            setPanel('records')
          }}>
          Records
        </button>
        </>}

      </nav>

<details className="workspace-menu">
        <summary aria-label="Workspace controls">···</summary>
        <div className="workspace-menu-content">
          {!isAuditor && <>


          <button disabled={!!busy||!!approval}
            onClick={()=>{setAuditOpen(false);setPanel(panel==='records'?null:'records')}}>
            Verification records
          </button>
          </>}
          <button disabled={!!busy||!!approval}
            onClick={logout}>Lock workspace</button>
        </div>
      </details>
    </header>

    {showAudit && <div className="veridian-auditor-host">
      <AuditorWorkspace canRecordDecision reviewKind={isAuditor ? "EXTERNAL_AUDITOR" : "INTERNAL_REVIEW"} />
    </div>}

    {!isAuditor && <div
      className="veridian-existing-workspace"
      hidden={showAudit}>
    <div className="intelligence-main">

      <div className="main-canvas" hidden={showReport && panel!=='records'}>
        {panel==='records' ? <div className="verification-records">
          <select aria-label="Verification history"
            value={sessionId} disabled={!!busy||!!approval}
            onChange={e=>{
              if(e.target.value){
                void openVerification(e.target.value)
                setPanel(null)
              }
            }}>
            <option value="">Verification history</option>
            {sessions.map(s=>
              <option key={s.id} value={s.id}>{s.title}</option>
            )}
          </select>
          <Records/>
        </div> :

<>
  {showCore && (
<div className="veridian-command-center">
  <header className="vc-heading">
    <span>CLIMATE EVIDENCE INTELLIGENCE</span>
    <h1>Intelligence built on evidence.</h1>
    <p>Measure. Verify. Establish trust.</p>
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
          <small>VERIDIAN / SYSTEM TOPOLOGY</small>
          <h1>Verification architecture</h1>
          <p>{demo.name}</p>
        </div>
        {!processing && <button onClick={()=>
          setInspectArchitecture(false)}>
          {result?'Open Verification Analytics →':'Return to core'}
        </button>}
      </header>
<section className="vc-architecture">


    <ProcessingArchitecture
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
    </div>
  )}
</>

        }
      </div>

      <div className="activity-area">
      {approval&&<section className="approval">
        <div>
          <small>APPROVAL REQUIRED</small>
          <h2>{demo.name}</h2>
          <p>{approval.instruction}</p>
          <p>{approval.file.name}</p>
          <code>{approval.confirmation.evidence_sha256}</code>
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
        <div className="esg-workspace-heading">
          <small>{outcomeScreen==='observability'
            ? 'VERIDIAN / VERIFICATION ANALYTICS'
            : 'VERIDIAN / VERIFICATION REPORT'}</small>
          <span>Recorded verification</span>
        </div>
        <h2>{demonstrations.find(d=>d.workflow===result.workflow)?.name}</h2>
        <p className="result-status">{result.status.replaceAll('_',' ')}</p>
        <div className="outcome-navigation">
          <button onClick={()=>{
            setOutcomeScreen('observability')
            setReportTab('Analytics')
          }} aria-pressed={outcomeScreen==='observability'}>
            Verification Analytics
          </button>
          <button onClick={()=>{
            setOutcomeScreen('report')
            setReportTab('Overview')
          }} aria-pressed={outcomeScreen==='report'}>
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

        {outcomeScreen==='observability'&&
          <ObservabilityDashboard
            result={result}
            analysis={analysis}
            openReport={()=>{
              setOutcomeScreen('report')
              setReportTab('Overview')
            }}
          />}

        {outcomeScreen==='report'&&
        <div className="esg-tab-content">
        {(reportTab==='Overview'||reportTab==='Analytics')&&
          <VerificationSummary result={result}/>}


        {reportTab==='Overview'&&
          <div className="esg-overview">
            <small>ASSESSMENT SUMMARY</small>
            <h3>Understand the verification outcome</h3>
            <p>
              Explore the analytical results, supporting
              technical controls and recorded evidence.
              Formal compliance and independent assurance
              are not established by this verification.
            </p>
            <div className="esg-overview-links">
              <button onClick={()=>setOutcomeScreen('observability')}>
                Explore analytics →
              </button>
              <button onClick={()=>setReportTab('Standards')}>
                Review standards →
              </button>
              <button onClick={()=>setReportTab('Evidence')}>
                Inspect evidence →
              </button>
            </div>
          </div>}

        {(reportTab==='Standards'||
          reportTab==='Evidence')&&
        <StandardsIntelligence
          data={analysis}
          loading={analysisLoading}
          error={analysisError}
          retry={()=>{
            if(sessionId && runId)
              void loadAnalysis(sessionId,runId,true)
          }}
        />
        }
        </div>}
        <div className="report-actions">
          <button onClick={resetVerification}>
            New verification
          </button>
          <button onClick={()=>setInspectArchitecture(true)}>
            View architecture
          </button>
          {outcomeScreen==='report'&&
          <button onClick={()=>{
            downloadHtmlReport(
              result,
              demonstrations.find(d=>d.workflow===result.workflow)?.name
                || result.workflow,
              sessionId,
              analysis
            )
          }}>
            Export full report
          </button>}

        </div>


        {outcomeScreen==='report'&&reportTab==='Audit Trail'&&<>
        <h3 className="report-section-title">Execution history</h3>
        {result.execution_trace.map((event,i)=>
          <details className="trace-event" key={i}>
            <summary>
              {i+1}. {event.stage.replaceAll('_',' ')}
              <small>{event.status} · {event.duration_ms} ms</small>
            </summary>
            <ReadableEvidence value={event.result}/>
          </details>
        )}

        </>}

        {outcomeScreen==='report'&&reportTab==='Evidence'&&<details open>
          <summary>Complete evidence and findings</summary>
          <ReadableEvidence value={Object.fromEntries(
              Object.entries(result).filter(
                ([key])=>key!=='execution_trace'
              )
            )}/>
        </details>}

      </section>}

      {error&&<p className="error notice" role="alert">{error}</p>}
      {busy&&<p className="thinking" role="status">{busy}…</p>}

      </div>
      <div className="verification-dock" hidden={!showCore}>
        <form onSubmit={submit}>
          <div className="verification-controls">
            <select aria-label="Verification type"
              value={selected} disabled={!!busy||!!approval}
              onChange={e=>{
                resetVerification()
                setSelected(e.target.value)
              }}>
              {demonstrations.map(d=>
                <option key={d.id} value={d.id}>
                  {d.name}
                </option>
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
                  setFile(e.target.files?.[0]??null)
                  setResult(null)
                  setPanel(null)
                  setError('')
                  e.target.value=''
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
            {file?file.name:'Select supporting CSV evidence'}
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
