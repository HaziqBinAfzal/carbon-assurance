import { useState } from 'react'
import { Link } from 'react-router-dom'
import { BrainCircuit, Send, Paperclip } from 'lucide-react'
import {
  useLive,
  Heading,
  Panel,
  Notice,
  QueryState,
  Findings,
  Records,
  Details,
} from '../components/UI'
import { extractText } from '../lib/evidence'
import { api } from '../lib/api'
import { post, message, obj } from '../lib/workflow'
import type { Evidence, Obj } from '../lib/workflow'
export default function Intelligence() {
  const evidence = useLive<Evidence[]>('/api/audit/evidence'),
    history = useLive<Obj[]>('/api/intelligence/analyses')
  const [reference, setReference] = useState(''),
    [text, setText] = useState(''),
    [source, setSource] = useState(''),
    [record, setRecord] = useState<Obj | null>(null),
    [error, setError] = useState(''),
    [busy, setBusy] = useState(false),
    [kind, setKind] = useState('')
  const [scope, setScope] = useState({
    distance_km: 100,
    cargo_tonnes: 5,
    kg_co2e_per_tonne_km: 0.1,
  })
  const [scopeResult, setScopeResult] = useState<Obj | null>(null)
  const [benchmark, setBenchmark] = useState(''),
    [benchResult, setBenchResult] = useState<Obj | null>(null)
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
  async function analyze(provisional: boolean) {
    await run(async () => {
      setRecord(null)
      setKind(
        provisional
          ? 'Provisional screening — not persisted'
          : 'Persistent evidence-backed analysis',
      )
      setRecord(
        await post<Obj>(
          provisional
            ? '/api/esg/claims/analyze'
            : '/api/intelligence/analyses',
          { evidence_id: reference, report_text: text },
        ),
      )
      if (!provisional) await history.refetch()
    })
  }
  return (
    <div className="ca-workspace">
      <Heading
        title="Qwen intelligence"
        subtitle="Source-grounded ESG claim extraction and deterministic comparison."
        action={
          <Link className="ca-button" to="/evidence?upload=1">
            <Paperclip size={16} /> Upload evidence
          </Link>
        }
      />
      {error && <Notice error>{error}</Notice>}
      <div className="ca-grid split">
        <Panel title="Analysis history">
          <QueryState query={history} empty={!history.data?.length} />
          <Records
            rows={history.data ?? []}
            fields={['id', 'created_at']}
            onPick={(r) =>
              void run(async () => {
                setKind('Stored analysis')
                setRecord(await api<Obj>('/api/intelligence/analyses/' + r.id))
              })
            }
          />
        </Panel>
        <div className="ca-stack">
          <Panel>
            <div className="ca-ai-intro">
              <BrainCircuit size={36} />
              <h2>Analyze a carbon disclosure</h2>
              <p>
                Qwen 3.5 4B · configured backend model, actual extraction method
                shown in results.
              </p>
            </div>
            <QueryState query={evidence} />
            <label>
              Recorded telemetry reference
              <select
                value={reference}
                onChange={(e) => setReference(e.target.value)}
              >
                <option value="">Select collected evidence</option>
                {evidence.data
                  ?.filter((e) => e.source === 'influxdb_collection')
                  .map((e) => (
                    <option key={e.id} value={e.id}>
                      {e.title} · {e.collected_at}
                    </option>
                  ))}
              </select>
            </label>
            <label>
              Disclosure evidence (optional)
              <select
                value={source}
                disabled={busy}
                onChange={(e) => {
                  const id = e.target.value
                  setSource(id)
                  const item = evidence.data?.find((x) => x.id === id)
                  if (item)
                    void run(async () => {
                      setText(await extractText(item.id, item.title))
                    })
                }}
              >
                <option value="">Choose file to extract text</option>
                {evidence.data
                  ?.filter((e) => e.source !== 'influxdb_collection')
                  .map((e) => (
                    <option key={e.id} value={e.id}>
                      {e.title}
                    </option>
                  ))}
              </select>
            </label>
            <p className="ca-small">
              PDF extraction: up to 80 pages / 100,000 characters; scanned
              images require OCR outside this workspace. The backend stores
              report text and the telemetry reference, not a separate
              disclosure-file link.
            </p>
            <label>
              Report text
              <textarea
                rows={8}
                maxLength={100000}
                value={text}
                onChange={(e) => setText(e.target.value)}
                placeholder="Paste quantitative Scope 1, 2 or 3 disclosures…"
              />
            </label>
            <div className="ca-actions">
              <button
                className="ca-primary"
                disabled={busy || !reference || !text.trim()}
                onClick={() => void analyze(false)}
              >
                <Send size={16} /> {busy ? 'Processing…' : 'Run analysis'}
              </button>
              <button
                disabled={busy || !reference || !text.trim()}
                onClick={() => void analyze(true)}
              >
                Provisional screening
              </button>
            </div>
            <p className="ca-small">
              Persistent analysis requires a verified ledger anchor. Provisional
              screening is explicit and does not create a saved analysis.
            </p>
          </Panel>
          {record && (
            <Panel title={kind}>
              <Findings record={record} />
            </Panel>
          )}
        </div>
      </div>
      <div className="ca-grid two">
        <Panel title="TensorFlow Scope 3 estimator">
          {Object.entries(scope).map(([key, v]) => (
            <label key={key}>
              {key.replaceAll('_', ' ')}
              <input
                type="number"
                step="any"
                value={v}
                onChange={(e) =>
                  setScope((s) => ({ ...s, [key]: Number(e.target.value) }))
                }
              />
            </label>
          ))}
          <button
            disabled={
              busy ||
              scope.distance_km < 10 ||
              scope.distance_km > 2000 ||
              scope.cargo_tonnes < 0.1 ||
              scope.cargo_tonnes > 25 ||
              scope.kg_co2e_per_tonne_km < 0.05 ||
              scope.kg_co2e_per_tonne_km > 0.2
            }
            onClick={() =>
              void run(async () =>
                setScopeResult(
                  await post<Obj>('/api/intelligence/scope3/estimate', scope),
                ),
              )
            }
          >
            Estimate
          </button>
          {scopeResult && <Details value={scopeResult} />}
        </Panel>
        <Panel title="Peer benchmark">
          <p>
            Supply your own comparable company and at least three peer records
            with matching sector, scope, period and activity unit. No example
            data is submitted.
          </p>
          <textarea
            aria-label="Benchmark JSON"
            rows={7}
            value={benchmark}
            onChange={(e) => setBenchmark(e.target.value)}
            placeholder={'{"company": {...}, "peers": [...]}'}
          />
          <button
            disabled={busy || !benchmark.trim()}
            onClick={() =>
              void run(async () =>
                setBenchResult(
                  await post<Obj>(
                    '/api/esg/benchmark',
                    obj(JSON.parse(benchmark)),
                  ),
                ),
              )
            }
          >
            Evaluate benchmark
          </button>
          {benchResult && <Details value={benchResult} />}
        </Panel>
      </div>
    </div>
  )
}
