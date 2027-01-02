import { useState } from 'react'
import {
  Heading,
  Panel,
  QueryState,
  Notice,
  Details,
  Records,
  useLive,
} from '../components/UI'
import { post, message } from '../lib/workflow'
import type { Obj } from '../lib/workflow'
export default function Compliance() {
  const sources = useLive<Obj[]>('/api/regulatory/sources', 30000),
    jobs = useLive<Obj[]>('/api/automation/jobs', 30000),
    runs = useLive<Obj[]>('/api/automation/runs', 30000)
  const [id, setId] = useState(''),
    [result, setResult] = useState<Obj | null>(null),
    [error, setError] = useState(''),
    [busy, setBusy] = useState(false)
  const history = useLive<unknown>(
    '/api/regulatory/sources/' + encodeURIComponent(id) + '/history',
    0,
    !!id,
  )
  return (
    <div className="ca-workspace">
      <Heading
        title="Regulatory compliance"
        subtitle="Monitor authoritative regulatory sources and inspect recorded changes."
        action={<button onClick={() => void sources.refetch()}>Refresh</button>}
      />
      <Notice>
        Monitoring records support review; they are not a legal compliance
        certification.
      </Notice>
      <div className="ca-grid split">
        <Panel title="Regulatory sources">
          <QueryState query={sources} />
          <Records
            rows={sources.data ?? []}
            fields={['id', 'name', 'last_checked_at', 'status']}
            onPick={(r) => {
              setId(String(r.id))
              setResult(null)
            }}
          />
        </Panel>
        <Panel title="Source inspection">
          {id ? (
            <>
              <Details value={sources.data?.find((r) => r.id === id)} />
              <button
                disabled={busy}
                onClick={async () => {
                  setBusy(true)
                  setError('')
                  try {
                    setResult(
                      await post<Obj>(
                        '/api/regulatory/sources/' +
                          encodeURIComponent(id) +
                          '/check',
                      ),
                    )
                    await sources.refetch()
                    await history.refetch()
                  } catch (e) {
                    setError(message(e))
                  } finally {
                    setBusy(false)
                  }
                }}
              >
                Check official source
              </button>
              {error && <Notice error>{error}</Notice>}
              {result && <Details value={result} />}
              <h3>Change history</h3>
              <QueryState query={history} />
              {history.data !== undefined && <Details value={history.data} />}
            </>
          ) : (
            <Notice>Select a source.</Notice>
          )}
        </Panel>
      </div>
      <div className="ca-grid two">
        <Panel title="Automation jobs">
          <QueryState query={jobs} />
          <Records
            rows={jobs.data ?? []}
            fields={['id', 'job_type', 'enabled', 'next_run_at']}
          />
        </Panel>
        <Panel title="Execution history">
          <QueryState query={runs} />
          <Records
            rows={runs.data ?? []}
            fields={['job_id', 'status', 'started_at', 'finished_at']}
          />
        </Panel>
      </div>
    </div>
  )
}
