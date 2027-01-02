import { useState } from 'react'
import type { FormEvent } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Search, ShieldCheck, RefreshCw } from 'lucide-react'
import { api } from '../lib/api'
import DataResult from '../components/DataResult'

type Result = {
  title: string
  data: unknown
}

export default function CarbonCredits() {
  const [credit, setCredit] = useState('')
  const [project, setProject] = useState('')
  const [vintage, setVintage] = useState('')
  const [serial, setSerial] = useState('')
  const [result, setResult] = useState<Result | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const transactions = useQuery({
    queryKey: ['blockchain-transactions'],
    queryFn: () => api<unknown>('/api/blockchain/transactions'),
    refetchInterval: 15000,
    retry: false,
  })

  async function execute(
    title: string,
    path: string,
    body?: object,
  ) {
    setBusy(true)
    setError('')
    setResult(null)

    try {
      const data = await api<unknown>(
        path,
        body === undefined ? undefined : {
          method: 'POST',
          body: JSON.stringify(body),
        },
      )
      setResult({ title, data })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Request failed')
    } finally {
      setBusy(false)
    }
  }

  function lookup(event: FormEvent) {
    event.preventDefault()
    void execute(
      'Ledger record',
      `/api/blockchain/credits/${encodeURIComponent(credit)}`
    )
  }

  function check(conflicts: boolean) {
    void execute(
      conflicts ? 'Registry conflicts' : 'Duplicate check',
      conflicts
        ? '/api/blockchain/registry/conflicts'
        : '/api/blockchain/duplicates/check',
      {
        project_id: project,
        vintage: Number(vintage),
        unit_serial: serial,
      },
    )
  }

  return (
    <section className="page">
      <div className="page-heading">
        <div>
          <span className="eyebrow">BLOCKCHAIN ASSURANCE</span>
          <h1>Carbon credits</h1>
          <p>Ledger verification, mitigation units and transaction records.</p>
        </div>
      </div>

      <div className="definition-grid">
        <article className="panel">
          <h3>Carbon credit</h3>
          <p>A transferable unit representing a quantified emissions
            reduction or removal, typically one tonne of CO₂e.</p>
        </article>
        <article className="panel">
          <h3>Double counting</h3>
          <p>Multiple claims against the same mitigation outcome.
            Registry identifiers and ledger rules help prevent duplication.</p>
        </article>
      </div>

      <div className="operation-grid">
        <form className="panel operation-form" onSubmit={lookup}>
          <h2><Search size={19} /> Ledger inspection</h2>
          <label>
            Carbon credit identifier
            <input required value={credit}
              maxLength={128}
              onChange={e => setCredit(e.target.value)} />
          </label>
          <div className="action-row">
            <button className="primary" disabled={busy}>
              Find credit
            </button>
            <button className="secondary" type="button"
              disabled={busy || !credit.trim()}
              onClick={() => execute(
                'Transaction history',
                `/api/blockchain/credits/${encodeURIComponent(credit)}/history`
              )}>
              View history
            </button>
          </div>
        </form>

        <form className="panel operation-form" onSubmit={e => {
          e.preventDefault()
          check(false)
        }}>
          <h2><ShieldCheck size={19} /> Registry verification</h2>
          <label>
            Project identifier
            <input required value={project} maxLength={128}
              onChange={e => setProject(e.target.value)} />
          </label>
          <label>
            Vintage year
            <input required type="number" min={1900} max={9999}
              step={1} value={vintage}
              onChange={e => setVintage(e.target.value)} />
          </label>
          <label>
            Mitigation unit serial
            <input required value={serial} maxLength={128}
              onChange={e => setSerial(e.target.value)} />
          </label>
          <div className="action-row">
            <button className="primary" disabled={busy}>
              Check duplicates
            </button>
            <button className="secondary" type="button"
              disabled={busy || !project || !serial ||
                Number(vintage) < 1900 || Number(vintage) > 9999}
              onClick={() => check(true)}>
              Registry conflicts
            </button>
          </div>
        </form>
      </div>

      {busy && <div className="panel">Querying blockchain…</div>}
      {error && <div className="error" role="alert">{error}</div>}

      {result && (
        <article className="panel operational-panel">
          <h2>{result.title}</h2>
          <DataResult value={result.data} />
        </article>
      )}

      <article className="panel operational-panel">
        <div className="workspace-toolbar">
          <h2>Transaction requests</h2>
          <button className="secondary"
            onClick={() => transactions.refetch()}>
            <RefreshCw size={16} /> Refresh
          </button>
        </div>
        {transactions.isPending && <p>Retrieving transactions…</p>}
        {transactions.isError && <div className="error">
          {transactions.error.message}
        </div>}
        {transactions.isSuccess &&
          <DataResult value={transactions.data} />}
      </article>

      <div className="runtime-notice">
        Registry checks cover records available to this ledger.
        They do not establish worldwide registry coverage or
        independent carbon credit certification.
      </div>
    </section>
  )
}
