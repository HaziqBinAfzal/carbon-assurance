import { useEffect, useRef, useState } from 'react'
import { Upload, FileText, Download } from 'lucide-react'
import { useQueryClient } from '@tanstack/react-query'
import { useSearchParams } from 'react-router-dom'
import { useProfile } from '../lib/session'
import { content, download, pdfDocument, upload } from '../lib/evidence'
import { post, message } from '../lib/workflow'
import type { Evidence, Obj } from '../lib/workflow'
import {
  Heading,
  Panel,
  Notice,
  QueryState,
  Details,
  useLive,
} from '../components/UI'
export function Preview({ bytes }: { bytes: Uint8Array }) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const [page, setPage] = useState(1),
    [count, setCount] = useState(0),
    [error, setError] = useState('')
  useEffect(() => {
    let stopped = false
    let doc: any
    let task: any
    setError('')
    ;(async () => {
      try {
        doc = await pdfDocument(bytes)
        if (stopped) {
          await doc.destroy()
          return
        }
        setCount(doc.numPages)
        const p = await doc.getPage(Math.min(page, doc.numPages))
        if (stopped || !canvas.current) return
        const v = p.getViewport({
          scale: Math.min(1.4, 1200 / p.getViewport({ scale: 1 }).width),
        })
        canvas.current.width = v.width
        canvas.current.height = v.height
        task = p.render({ canvas: canvas.current, viewport: v })
        await task.promise
      } catch (e) {
        if (!stopped) setError(message(e))
      }
    })()
    return () => {
      stopped = true
      task?.cancel()
      if (doc) void doc.destroy()
    }
  }, [bytes, page])
  return (
    <div className="ca-preview">
      {error && <Notice error>{error}</Notice>}
      <div className="ca-actions">
        <button disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
          Previous
        </button>
        <span>
          Page {page} / {count || '—'}
        </span>
        <button disabled={page >= count} onClick={() => setPage((p) => p + 1)}>
          Next
        </button>
      </div>
      <canvas ref={canvas} />
    </div>
  )
}
export default function EvidencePage() {
  const admin = useProfile()?.role === 'administrator'
  const client = useQueryClient()
  const q = useLive<Evidence[]>('/api/audit/evidence')
  const [params] = useSearchParams()
  const input = useRef<HTMLInputElement>(null)
  const [selected, setSelected] = useState<Evidence | null>(null),
    [result, setResult] = useState<Obj | null>(null),
    [error, setError] = useState(''),
    [busy, setBusy] = useState(false),
    [auditor, setAuditor] = useState(''),
    [hours, setHours] = useState(24),
    [preview, setPreview] = useState<Awaited<
      ReturnType<typeof content>
    > | null>(null)
  const history = useLive<unknown>(
    '/api/audit/evidence/' + selected?.id + '/history',
    0,
    !!selected,
  )
  useEffect(() => {
    if (params.get('upload') === '1') input.current?.focus()
  }, [params])
  async function action(fn: () => Promise<void>) {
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
  function choose(e: Evidence) {
    setSelected(e)
    setResult(null)
    setPreview(null)
    setError('')
  }
  async function perform(s: string, payload: Obj = {}) {
    if (!selected) return
    await action(async () => {
      setResult(
        await post<Obj>(
          '/api/audit/evidence/' + selected.id + '/' + s,
          payload,
        ),
      )
      void history.refetch()
    })
  }
  return (
    <div className="ca-workspace">
      <Heading
        title="Evidence & audit"
        subtitle="Register original evidence, inspect integrity and confirm ledger records."
        action={<button onClick={() => void q.refetch()}>Refresh</button>}
      />
      {error && <Notice error>{error}</Notice>}
      {admin && (
        <div className="ca-grid two">
          <Panel title="Global evidence upload">
            <div className="ca-upload">
              <Upload size={28} />
              <strong>Register original file</strong>
              <span>PDF, text, CSV, JSON or other file · 5 MiB maximum</span>
              <input
                ref={input}
                type="file"
                disabled={busy}
                onChange={(e) => {
                  const f = e.target.files?.[0]
                  e.target.value = ''
                  if (f)
                    void action(async () => {
                      choose(await upload(f))
                      await client.invalidateQueries({
                        queryKey: ['/api/audit/evidence'],
                      })
                    })
                }}
              />
            </div>
          </Panel>
          <Panel title="Collect recorded emissions">
            <p>
              Capture an immutable telemetry reference for analysis and
              reporting.
            </p>
            <label>
              Lookback hours
              <input
                type="number"
                min={1}
                max={8760}
                value={hours}
                onChange={(e) => setHours(Number(e.target.value))}
              />
            </label>
            <button
              className="ca-primary"
              disabled={
                busy || !Number.isInteger(hours) || hours < 1 || hours > 8760
              }
              onClick={() =>
                void action(async () => {
                  choose(
                    await post<Evidence>('/api/audit/collect/emissions', {
                      hours,
                    }),
                  )
                  await q.refetch()
                })
              }
            >
              Collect evidence
            </button>
          </Panel>
        </div>
      )}
      <div className="ca-grid split">
        <Panel title="Evidence library">
          <QueryState query={q} empty={!q.data?.length} />
          <div className="ca-records">
            {q.data?.map((e) => (
              <button
                className={
                  'ca-record ' + (selected?.id === e.id ? 'selected' : '')
                }
                key={e.id}
                onClick={() => choose(e)}
              >
                <FileText size={19} />
                <span>
                  <strong>{e.title}</strong>
                  <small>
                    {e.source} · {e.collected_at}
                  </small>
                </span>
              </button>
            ))}
          </div>
        </Panel>
        <Panel title="Evidence inspection">
          {selected ? (
            <>
              <Details value={selected} />
              <div className="ca-actions">
                <button disabled={busy} onClick={() => void perform('verify')}>
                  Verify SHA-256
                </button>
                <button
                  disabled={busy}
                  onClick={() => void perform('verify-blockchain')}
                >
                  Verify blockchain
                </button>
                <button
                  disabled={busy}
                  onClick={() =>
                    void action(async () =>
                      setPreview(await content(selected.id)),
                    )
                  }
                >
                  Preview
                </button>
                <button
                  disabled={busy}
                  onClick={() =>
                    void action(async () =>
                      download(
                        (await content(selected.id)).bytes,
                        selected.title,
                      ),
                    )
                  }
                >
                  <Download size={15} /> Original
                </button>
              </div>
              {result && <Details value={result} />}{' '}
              {preview &&
                (preview.media_type === 'application/pdf' ||
                selected.title.toLowerCase().endsWith('.pdf') ? (
                  <Preview key={selected.id} bytes={preview.bytes} />
                ) : preview.media_type.startsWith('text/') ||
                  /\.(txt|csv|md|json)$/i.test(selected.title) ? (
                  <pre className="ca-source">
                    {new TextDecoder().decode(preview.bytes).slice(0, 100000)}
                  </pre>
                ) : (
                  <Notice>Preview unsupported. Download original.</Notice>
                ))}
              {admin && (
                <div className="ca-stack">
                  <label>
                    Auditor account UUID
                    <input
                      value={auditor}
                      onChange={(e) => setAuditor(e.target.value)}
                    />
                  </label>
                  <div className="ca-actions">
                    {['grant', 'revoke'].map((s) => (
                      <button
                        key={s}
                        disabled={busy || !auditor.trim()}
                        onClick={() => {
                          if (confirm(s + ' access for this auditor?'))
                            void perform(s, { auditor_id: auditor.trim() })
                        }}
                      >
                        {s === 'grant' ? 'Grant' : 'Revoke'} access
                      </button>
                    ))}
                  </div>
                </div>
              )}
              <h3>Lifecycle history</h3>
              <QueryState query={history} />
              {history.data !== undefined && <Details value={history.data} />}
            </>
          ) : (
            <Notice>Select evidence to inspect.</Notice>
          )}
        </Panel>
      </div>
    </div>
  )
}
