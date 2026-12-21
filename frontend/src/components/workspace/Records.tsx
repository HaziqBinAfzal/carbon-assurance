import { useState } from 'react'
import { api } from '../../core/api'
import type { Session } from '../../core/api'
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
  const [period, setPeriod] = useState('2026-11')
  const [busy, setBusy] = useState(false)
  const [data, setData] = useState<unknown>(null)
  const [title, setTitle] = useState('')
  const [error, setError] = useState('')

  const visible=sessions.filter(s=>
    (s.title+' '+s.id).toLowerCase().includes(query.trim().toLowerCase())
  ).sort((a,b)=>Date.parse(b.updated_at)-Date.parse(a.updated_at))

  async function load(name: string, action: () => Promise<unknown>) {
    if(busy)return
    setBusy(true)
    setError('')
    setData(null)
    setTitle(name)
    try {
      setData(await action())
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
    a.download=`veridian-${period||'source-register'}-record.json`
    a.click()
    setTimeout(()=>URL.revokeObjectURL(url),1000)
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
          <input type="month" value={period} disabled={busy}
            onChange={e=>{setPeriod(e.target.value);setData(null);setError('')}}/>
        </label>
        <button disabled={busy} onClick={()=>void load('Regulatory source register',api.regulatorySources)}>Regulatory sources</button>
        <button disabled={busy||!period} onClick={()=>void load('Regulatory readiness assessment',()=>api.compliance(period))}>Assess readiness</button>
        <button className="primary" disabled={busy||!period}
          onClick={()=>void load('Draft climate disclosure',()=>api.generateReport(period))}>Generate disclosure</button>
        <button disabled={busy||!period} onClick={()=>void load('Archived reports',()=>api.archivedReports(period))}>Report archive</button>
      </div>
      {busy&&<p role="status">Retrieving backend records…</p>}
      {error&&<p className="error" role="alert">{error}</p>}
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
