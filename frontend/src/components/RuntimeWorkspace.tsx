import { useQuery } from '@tanstack/react-query'
import { RefreshCw, Activity, Database } from 'lucide-react'
import { api } from '../lib/api'

type RuntimeRecord = Record<string, unknown>

type RuntimeResponse = {
  observed_at: string
  source: string
  distributed_tracing_enabled: boolean
  statistics: Record<string, RuntimeRecord[]>
}

const format = (value: unknown): string => {
  if (value === null || value === undefined) return 'Not recorded'
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

const label = (value: string) =>
  value.replaceAll('_', ' ').replace(/^./, c => c.toUpperCase())

export default function RuntimeWorkspace() {
  const query = useQuery({
    queryKey: ['architecture-runtime'],
    queryFn: () =>
      api<RuntimeResponse>('/api/architecture/runtime'),
    refetchInterval: 30000,
    retry: false,
  })

  return (
    <section className="runtime-workspace">
      <div className="workspace-toolbar">
        <div>
          <h2>Execution records</h2>
          <p>Observed activity from persistent backend records.</p>
        </div>
        <button
          className="secondary"
          disabled={query.isFetching}
          onClick={() => query.refetch()}
        >
          <RefreshCw size={16} />
          Refresh records
        </button>
      </div>

      {query.isPending && (
        <div className="panel">Retrieving execution records…</div>
      )}

      {query.isError && (
        <div className="error" role="alert">
          {query.error.message}
        </div>
      )}

      {query.data && (
        <>
          <div className="runtime-notice">
            <Activity size={18} />
            <div>
              <strong>Persistent execution observations</strong>
              <p>
                Distributed tracing:
                {' '}
                {query.data.distributed_tracing_enabled
                  ? 'Enabled'
                  : 'Not implemented'}
              </p>
            </div>
          </div>

          <div className="runtime-grid">
            {Object.entries(query.data.statistics).map(
              ([name, records]) => {
                const columns = [
                  ...new Set(records.flatMap(
                    record => Object.keys(record)
                  )),
                ]

                return (
                  <article className="panel runtime-card" key={name}>
                    <div className="runtime-card-heading">
                      <Database size={17} />
                      <h3>{label(name)}</h3>
                    </div>

                    {records.length === 0 ? (
                      <p>No records returned by the backend.</p>
                    ) : (
                      <div className="table-scroll">
                        <table className="data-table">
                          <thead>
                            <tr>
                              {columns.map(column => (
                                <th key={column}>{label(column)}</th>
                              ))}
                            </tr>
                          </thead>
                          <tbody>
                            {records.map((record, index) => (
                              <tr key={index}>
                                {columns.map(column => (
                                  <td key={column}>
                                    {format(record[column])}
                                  </td>
                                ))}
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                  </article>
                )
              }
            )}
          </div>

          <div className="observation-footer">
            <span>
              Observed: {
                new Date(query.data.observed_at).toLocaleString()
              }
            </span>
            <span>Source: {label(query.data.source)}</span>
          </div>
        </>
      )}
    </section>
  )
}
