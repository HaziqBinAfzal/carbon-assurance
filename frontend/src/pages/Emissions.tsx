import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { RefreshCw, Activity, Database } from 'lucide-react'
import { api } from '../lib/api'
import DataResult from '../components/DataResult'

export default function Emissions() {
  const [hours, setHours] = useState(24)

  const summary = useQuery({
    queryKey: ['emissions-summary', hours],
    queryFn: () =>
      api<unknown>(`/api/emissions/summary?hours=${hours}`),
    refetchInterval: 30000,
    retry: false,
  })

  const measurements = useQuery({
    queryKey: ['emissions-measurements', hours],
    queryFn: () => api<unknown>(
      `/api/emissions/measurements?hours=${hours}&limit=100`
    ),
    refetchInterval: 30000,
    retry: false,
  })

  const automation = useQuery({
    queryKey: ['automation-runs'],
    queryFn: () => api<unknown>('/api/automation/runs'),
    retry: false,
  })

  return (
    <section className="page">
      <div className="page-heading">
        <div>
          <span className="eyebrow">EMISSIONS INTELLIGENCE</span>
          <h1>Emissions tracking</h1>
          <p>Measured activity, calculated emissions and source provenance.</p>
        </div>
        <button className="secondary" onClick={() => {
          void summary.refetch()
          void measurements.refetch()
          void automation.refetch()
        }}>
          <RefreshCw size={16} /> Refresh
        </button>
      </div>

      <div className="definition-grid">
        <article className="panel">
          <h3>Scope 1 — Direct emissions</h3>
          <p>Emissions from sources owned or controlled by an organization.</p>
        </article>
        <article className="panel">
          <h3>Scope 2 — Purchased energy</h3>
          <p>Indirect emissions associated with purchased electricity and energy.</p>
        </article>
      </div>

      <div className="panel workspace-filter">
        <label>
          Measurement window
          <select value={hours}
            onChange={e => setHours(Number(e.target.value))}>
            <option value={1}>Last hour</option>
            <option value={24}>Last 24 hours</option>
            <option value={168}>Last 7 days</option>
            <option value={720}>Last 30 days</option>
            <option value={8760}>Last 365 days</option>
          </select>
        </label>
        <p>Controlled telemetry and demonstration emission factors
          are not independently verified corporate emissions.</p>
      </div>

      <article className="panel operational-panel">
        <h2><Activity size={19} /> Emissions summary</h2>
        {summary.isPending && <p>Retrieving summary…</p>}
        {summary.isError && <div className="error">
          {summary.error.message}
        </div>}
        {summary.isSuccess && <DataResult value={summary.data} />}
      </article>

      <article className="panel operational-panel">
        <h2><Database size={19} /> Recorded measurements</h2>
        <p>Latest 100 records within the selected window.</p>
        {measurements.isPending && <p>Retrieving measurements…</p>}
        {measurements.isError && <div className="error">
          {measurements.error.message}
        </div>}
        {measurements.isSuccess &&
          <DataResult value={measurements.data} />}
      </article>

      <article className="panel operational-panel">
        <h2>Automation history</h2>
        {automation.isPending && <p>Retrieving execution history…</p>}
        {automation.isError && <div className="error">
          {automation.error.message}
        </div>}
        {automation.isSuccess &&
          <DataResult value={automation.data} />}
      </article>
    </section>
  )
}
