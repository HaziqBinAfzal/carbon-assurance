import { useEffect, useState } from 'react'
import { api } from '../../core/api'
import type { Session, ReportingPeriod, ArchivedDisclosure } from '../../core/api'
import ReadableEvidence from './ReadableEvidence'

type Props = {
  sessions: Session[]
  loading: boolean
  historyError: string
  opening: boolean
  currentSession: string
  openVerification: (id: string) => Promise<void>
  refresh: () => void
}

function updatedDate(value: string) {
  const date=new Date(value)
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString()
}

export default function Records({
  sessions,loading,historyError,opening,currentSession,openVerification,refresh
}: Props) {
  const [query, setQuery] = useState('')
  const [period, setPeriod] = useState('')
  const [periods, setPeriods] = useState<ReportingPeriod[]>([])
  const [periodBusy, setPeriodBusy] = useState(true)
  const [periodError, setPeriodError] = useState('')
  const [periodReload, setPeriodReload] = useState(0)
  const [archive, setArchive] = useState<ArchivedDisclosure[] | null>(null)
  const [submissionId, setSubmissionId] = useState('')
  useEffect(()=>{
    let active=true
    setPeriodBusy(true)
    setPeriodError('')
    api.reportingPeriods().then(rows=>{
      if(!active)return
      const sorted=[...rows].sort((a,b)=>b.start_date.localeCompare(a.start_date))
      setPeriods(sorted)
      setPeriod(previous=>sorted.some(row=>row.id===previous)?previous:sorted[0]?.id??'')
    }).catch(error=>{
      if(active){setPeriods([]);setPeriod('');setPeriodError(error instanceof Error?error.message:String(error))}
    }).finally(()=>{if(active)setPeriodBusy(false)})
    return ()=>{active=false}
  },[periodReload])
  const [busy, setBusy] = useState(false)
  const [data, setData] = useState<unknown>(null)
  const [title, setTitle] = useState('')
  const [error, setError] = useState('')

  const visible=sessions.filter(s=>
    (s.title+' '+s.id).toLowerCase().includes(query.trim().toLowerCase())
  ).sort((a,b)=>Date.parse(b.updated_at)-Date.parse(a.updated_at))

  async function load(name: string, action: () => Promise<unknown>, isArchive = false) {
    if(busy)return
    setBusy(true)
    setError('')
    setData(null)
    setArchive(null)
    setTitle(name)
    try {
      const response=await action()
      if(isArchive && Array.isArray(response))setArchive(response as ArchivedDisclosure[])
      else setData(response)
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    } finally {
      setBusy(false)
    }
  }

  function exportJSON() {
    const blob=new Blob([JSON.stringify(data,null,2)],{type:'application/json'})
    const url=URL.createObjectURL(blob)
    const a=document.createElement('a')
    a.href=url
    a.download=`carbon-assurance-${period||'source-register'}-record.json`
    a.click()
    setTimeout(()=>URL.revokeObjectURL(url),1000)
  }

  async function download(reportId:string, format:'pdf'|'json') {
    if(busy)return
    setBusy(true)
    setError('')
    try {
      const blob=await api.downloadArchivedReport(period,reportId,format)
      const url=URL.createObjectURL(blob)
      const a=document.createElement('a')
      a.href=url
      a.download=`${reportId}.${format}`
      a.click()
      setTimeout(()=>URL.revokeObjectURL(url),1000)
    }catch(error){setError(error instanceof Error ? error.message : String(error))}
    finally{setBusy(false)}
  }

  return <section className="verification-records records-refined">
    <header className="records-heading">
      <h1>Verification records</h1>
      <p>Reopen recorded verification sessions and access reporting-period disclosures.</p>
    </header>
    <section className="records-card" aria-label="Verification history">
      <div className="records-card-heading">
        <div><h2>Verification history</h2>
          <p>{loading?'Retrieving recorded sessions…':`${sessions.length} recorded sessions`}</p>
        </div>
        <button disabled={loading||opening} onClick={refresh}>Refresh</button>
      </div>
      {sessions.length>0&&<label className="record-search">
        <span>Find a verification</span>
        <input type="search" placeholder="Search by title or session ID"
          value={query} onChange={e=>setQuery(e.target.value)}/>
      </label>}
      {historyError&&<p className="error" role="alert">{historyError}</p>}
      {opening&&<p role="status">Opening recorded verification…</p>}
      {!loading&&!sessions.length&&!historyError&&
        <p className="records-empty">No sessions available yet. Complete a verification to build your history.</p>}
      {!!sessions.length&&!visible.length&&
        <p className="records-empty">No matching verification sessions.</p>}
      <ul className="records-list">
        {visible.map(session=><li key={session.id}>
          <button disabled={opening} onClick={()=>void openVerification(session.id)}>
            <span><strong>{session.title || 'Untitled verification'}</strong>
              <small>Updated {updatedDate(session.updated_at)}</small>
            </span>
            <span className="records-open-label">{session.id===currentSession?'Current record':'Open record'} →</span>
          </button>
        </li>)}
      </ul>
    </section>

    <section className="records-card">
      <div className="records-card-heading">
        <div><h2>Regulatory and disclosure records</h2>
          <p>Retrieve the source register, readiness assessment and reporting-period drafts. Human review remains necessary.</p>
        </div>
      </div>
      <div className="records-controls">
        <label>Reporting period
          <select value={period} disabled={busy||periodBusy}
            onChange={e=>{setPeriod(e.target.value);setData(null);setArchive(null);setError('')}}>
            <option value="">{periodBusy?'Loading periods…':'Select reporting period'}</option>
            {periods.map(row=><option key={row.id} value={row.id}>{row.id} · {row.start_date} — {row.end_date}</option>)}
          </select>
        </label>
        <button disabled={busy||periodBusy} onClick={()=>{setData(null);setArchive(null);setPeriodReload(v=>v+1)}}>Refresh periods</button>
        <button disabled={busy} onClick={()=>void load('Regulatory source register',api.regulatorySources)}>Regulatory sources</button>
        <button disabled={busy||periodBusy||!period} onClick={()=>void load('Regulatory readiness assessment',()=>api.compliance(period))}>Assess readiness</button>
        <button className="primary" disabled={busy||periodBusy||!period}
          onClick={()=>void load('Draft climate disclosure',()=>api.generateReport(period))}>Generate disclosure</button>
        <button disabled={busy||periodBusy||!period} onClick={()=>void load('Archived reports',()=>api.archivedReports(period),true)}>Report archive</button>
      </div>
      {periodError&&<p role="alert" className="error">{periodError}</p>}
      {!periodBusy&&!periodError&&!periods.length&&<p>No authorized reporting periods are available.</p>}
      <details className="report-detail">
        <summary>Regulatory submission audit trail</summary>
        <p>Retrieve a recorded submission by its ID. This platform's submission workflow is a simulation, not an external regulatory filing.</p>
        <div className="records-controls">
          <label>Submission ID
            <input value={submissionId} onChange={e=>setSubmissionId(e.target.value)} disabled={busy} placeholder="SUB-…"/>
          </label>
          <button disabled={busy||periodBusy||!period||!submissionId.trim()}
            onClick={()=>void load('Submission audit trail',()=>api.submissionHistory(period,submissionId.trim()))}>Retrieve audit trail</button>
        </div>
      </details>
      {busy&&<p role="status">Retrieving backend records…</p>}
      {error&&<p className="error" role="alert">{error}</p>}
      {archive!==null&&<div className="records-response">
        <h3>Archived disclosures</h3>
        {!archive.length&&<p>No archived disclosures for this reporting period.</p>}
        {archive.map(report=><article key={report.id} className="records-archive-item">
          <strong>{report.id}</strong>
          <p>Created {updatedDate(report.created_at)}</p>
          <div className="records-controls">
            <button disabled={busy} onClick={()=>void load('Archived disclosure',()=>api.archivedReport(period,report.id))}>Inspect report</button>
            <button disabled={busy} onClick={()=>void download(report.id,'pdf')}>Download PDF</button>
            <button disabled={busy} onClick={()=>void download(report.id,'json')}>Download JSON</button>
          </div>
        </article>)}
        <p>Report inspection and downloads require backend signature verification.</p>
      </div>}
      {data!==null&&<div className="records-response">
        <div className="records-card-heading">
          <h3>{title}</h3><button onClick={exportJSON}>Export JSON</button>
        </div>
        <ReadableEvidence value={data}/>
        <details className="report-detail">
          <summary>Raw recorded JSON</summary>
          <pre>{JSON.stringify(data,null,2)}</pre>
        </details>
      </div>}
    </section>
  </section>
}
