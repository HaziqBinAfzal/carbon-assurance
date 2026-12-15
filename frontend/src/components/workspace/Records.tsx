import { useState } from 'react'
import { api } from '../../core/api'

export default function Records() {
  const [period, setPeriod] = useState('2026-11')
  const [busy, setBusy] = useState(false)
  const [data, setData] = useState<unknown>(null)
  const [title, setTitle] = useState('')
  const [error, setError] = useState('')

  async function load(name: string, action: () => Promise<unknown>) {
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
    const blob = new Blob(
      [JSON.stringify(data, null, 2)],
      { type: 'application/json' }
    )
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `veridian-${period}-record.json`
    a.click()
    URL.revokeObjectURL(url)
  }

  return (
    <details className="records-panel">
      <summary>Regulatory monitoring & disclosure records</summary>

      <div className="records-controls">
        <label>
          Reporting period
          <input type="month" value={period}
            disabled={busy}
            onChange={e=>{
              setPeriod(e.target.value)
              setData(null)
              setError('')
            }}/>
        </label>

        <button disabled={busy}
          onClick={()=>load('Official regulatory sources', api.regulatorySources)}>
          Regulatory sources
        </button>

        <button disabled={busy || !period}
          onClick={()=>load('Compliance assessment', ()=>api.compliance(period))}>
          Assess compliance
        </button>

        <button className="primary" disabled={busy || !period}
          onClick={()=>load('Draft climate disclosure', ()=>api.generateReport(period))}>
          Generate disclosure
        </button>

        <button disabled={busy || !period}
          onClick={()=>load('Archived reports', ()=>api.archivedReports(period))}>
          Report archive
        </button>
      </div>

      {busy && <p>Retrieving backend records...</p>}
      {error && <p className="error" role="alert">{error}</p>}

      {data !== null && (
        <section>
          <h3>{title}</h3>
          <button onClick={exportJSON}>Export JSON</button>
          <pre>{JSON.stringify(data, null, 2)}</pre>
        </section>
      )}

      <small>
        Regulatory readiness and draft disclosures.
        Human review remains required.
      </small>
    </details>
  )
}
