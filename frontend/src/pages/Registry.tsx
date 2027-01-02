import { useRef, useState } from 'react'
import { useProfile } from '../lib/session'
import { api } from '../lib/api'
import { post, message, obj } from '../lib/workflow'
import type { Obj } from '../lib/workflow'
import {
  Heading,
  Panel,
  Notice,
  Details,
  Records,
  useLive,
  QueryState,
} from '../components/UI'
const forms: Record<string, string[]> = {
  issue: ['Credit ID', 'Verification ID', 'Registry', 'Registry credit ID'],
  transfer: ['Credit ID', 'Recipient Fabric identity'],
  retire: ['Credit ID', 'Retirement reason'],
  verification: [
    'Verification ID',
    'Beneficiary Fabric identity',
    'Project ID',
    'Vintage',
    'Unit serial',
    'Standard',
    'Evidence SHA-256',
    'Quantity',
    'Approved (true/false)',
  ],
  registry: [
    'Registry',
    'Registry credit ID',
    'Project ID',
    'Vintage',
    'Unit serial',
    'Evidence SHA-256',
    'Status (ELIGIBLE/ISSUED/RETIRED)',
  ],
}
export default function Registry() {
  const role = useProfile()?.role,
    admin = role === 'administrator',
    identity = useLive<Obj>('/api/blockchain/transactions/identity'),
    transactions = useLive<Obj[]>('/api/blockchain/transactions', 10000),
    runtime = useLive<Obj>('/api/architecture', 30000, admin)
  const signer = obj(identity.data?.identity).signing_role
  const ops =
    signer === 'operator'
      ? ['issue', 'transfer', 'retire']
      : signer === 'verifier'
        ? ['verification']
        : signer === 'registry'
          ? ['registry']
          : []
  const [op, setOp] = useState(''),
    [args, setArgs] = useState<string[]>([]),
    [credit, setCredit] = useState(''),
    [unit, setUnit] = useState({
      project_id: '',
      vintage: '',
      unit_serial: '',
    }),
    [result, setResult] = useState<Obj | null>(null),
    [error, setError] = useState(''),
    [busy, setBusy] = useState(false),
    [request, setRequest] = useState('')
  const key = useRef({ signature: '', id: '' })
  const req = useLive<Obj>(
    '/api/blockchain/transactions/' + request,
    3000,
    !!request,
  )
  async function run(fn: () => Promise<void>) {
    setBusy(true)
    setError('')
    try {
      await fn()
    } catch (e) {
      setError(message(e))
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="ca-workspace">
      <Heading
        title="Carbon credit registry"
        subtitle="Fabric credit lifecycle, duplicate detection and signed transaction requests."
      />
      <div className="ca-lifecycle">
        {['Verification', 'Issuance', 'Transfer', 'Retirement'].map((x, i) => (
          <span key={x}>
            {i > 0 && '→ '}
            {x}
          </span>
        ))}
      </div>
      {error && <Notice error>{error}</Notice>}
      {admin && (
        <div className="ca-grid two">
          <Panel title="Credit inspection">
            <label>
              Credit identifier
              <input
                value={credit}
                onChange={(e) => setCredit(e.target.value)}
              />
            </label>
            <div className="ca-actions">
              {['Credit', 'History'].map((x) => (
                <button
                  key={x}
                  disabled={busy || !credit.trim()}
                  onClick={() =>
                    void run(async () =>
                      setResult(
                        await api<Obj>(
                          '/api/blockchain/credits/' +
                            encodeURIComponent(credit) +
                            (x === 'History' ? '/history' : ''),
                        ),
                      ),
                    )
                  }
                >
                  {x}
                </button>
              ))}
            </div>
          </Panel>
          <Panel title="Double-count and registry reconciliation">
            {Object.entries(unit).map(([k, v]) => (
              <label key={k}>
                {k.replaceAll('_', ' ')}
                <input
                  value={v}
                  onChange={(e) =>
                    setUnit((s) => ({ ...s, [k]: e.target.value }))
                  }
                />
              </label>
            ))}
            <div className="ca-actions">
              {[
                ['Duplicate check', 'duplicates/check'],
                ['Registry conflicts', 'registry/conflicts'],
              ].map(([label, p]) => (
                <button
                  disabled={
                    busy ||
                    !unit.project_id ||
                    !unit.unit_serial ||
                    !/^\d{4}$/.test(unit.vintage)
                  }
                  key={p}
                  onClick={() =>
                    void run(async () =>
                      setResult(
                        await post<Obj>('/api/blockchain/' + p, {
                          ...unit,
                          vintage: Number(unit.vintage),
                        }),
                      ),
                    )
                  }
                >
                  {label}
                </button>
              ))}
            </div>
          </Panel>
        </div>
      )}
      {result && (
        <Panel title="Ledger response">
          <Details value={result} />
        </Panel>
      )}
      <Panel title="Authorized signing identity">
        <QueryState query={identity} />
        {identity.data && <Details value={identity.data} />}{' '}
        {role === 'operator' &&
        identity.data?.signing_enabled === true &&
        ops.length > 0 ? (
          <>
            <label>
              Operation
              <select
                value={op}
                onChange={(e) => {
                  setOp(e.target.value)
                  setArgs(Array(forms[e.target.value]?.length ?? 0).fill(''))
                }}
              >
                <option value="">Choose operation</option>
                {ops.map((o) => (
                  <option key={o}>{o}</option>
                ))}
              </select>
            </label>
            {forms[op]?.map((label, i) => (
              <label key={label}>
                {label}
                <input
                  value={args[i] ?? ''}
                  onChange={(e) =>
                    setArgs((a) =>
                      a.map((x, j) => (j === i ? e.target.value : x)),
                    )
                  }
                />
              </label>
            ))}
            <button
              className="ca-primary"
              disabled={busy || !op || args.some((a) => !a.trim())}
              onClick={() => {
                if (!confirm('Submit this signed transaction request?')) return
                void run(async () => {
                  const signature = JSON.stringify([op, args])
                  if (key.current.signature !== signature)
                    key.current = { signature, id: crypto.randomUUID() }
                  const r = await post<Obj>('/api/blockchain/transactions', {
                    operation: op,
                    arguments: args,
                    idempotency_key: key.current.id,
                  })
                  setRequest(String(r.id))
                  await transactions.refetch()
                })
              }}
            >
              Queue transaction
            </button>
            <p className="ca-small">
              A queued request is not a committed ledger transaction.
            </p>
          </>
        ) : (
          <Notice>
            Transaction submission requires an enabled operator signing
            identity. Read access remains role controlled.
          </Notice>
        )}
      </Panel>
      <Panel title="Transaction request history">
        <QueryState query={transactions} empty={!transactions.data?.length} />
        <Records
          rows={transactions.data ?? []}
          fields={['operation', 'status', 'created_at', 'id']}
          onPick={(r) => setRequest(String(r.id))}
        />
        {request && (
          <>
            <QueryState query={req} />
            {req.data && <Details value={req.data} />}
          </>
        )}
      </Panel>
      {admin && (
        <Panel title="Network topology">
          <QueryState query={runtime} />
          {runtime.data && (
            <details>
              <summary>Backend architecture and network status</summary>
              <Details value={runtime.data} />
            </details>
          )}
        </Panel>
      )}
    </div>
  )
}
