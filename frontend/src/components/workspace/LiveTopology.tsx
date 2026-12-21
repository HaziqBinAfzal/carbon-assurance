import { useEffect, useState } from 'react'
import type { TraceEvent } from '../../core/api'
import './LiveTopology.css'

type Data = Record<string, unknown>

type Reading = {
  state: 'online' | 'degraded' | 'unavailable' | 'unknown'
  latency: number | null
  checked: string | null
  data: Data | null
  detail: string
}

const services = [
  {
    id: 'api',
    name: 'FastAPI',
    category: 'Application layer',
    path: '/health',
    description: 'Verification API availability',
  },
  {
    id: 'database',
    name: 'PostgreSQL',
    category: 'Persistence layer',
    path: '/ready',
    description: 'Database readiness through the API',
  },
  {
    id: 'collection',
    name: 'Telemetry collection',
    category: 'Data acquisition',
    path: '/api/control-center/overview',
    description: 'Recorded simulated meter readings and ingestion statistics',
  },
  {
    id: 'fabric',
    name: 'Hyperledger Fabric',
    category: 'Blockchain layer',
    path: '/api/blockchain/status',
    description: 'Read-only gateway readiness',
  },
  {
    id: 'ledger',
    name: 'Carbon credit ledger',
    category: 'Blockchain layer',
    path: '/api/blockchain/summary',
    description: 'Recorded simulated carbon credit lifecycle',
  },
  {
    id: 'standards',
    name: 'Standards register',
    category: 'Governance layer',
    path: '/api/compliance/sources',
    description: 'Backend regulatory source register',
  },
]

const unknown: Reading = {
  state: 'unknown',
  latency: null,
  checked: null,
  data: null,
  detail: 'Awaiting backend response',
}

function object(value: unknown): Data {
  return value && typeof value === 'object' &&
    !Array.isArray(value) ? value as Data : {}
}

function scalar(value: unknown): string {
  return typeof value === 'string' ||
    typeof value === 'number' ||
    typeof value === 'boolean'
    ? String(value) : 'Not available'
}

function fields(id: string, data: Data): [string, unknown][] {
  switch (id) {
    case 'api':
      return [
        ['Service', data.service],
        ['Status', data.status],
      ]
    case 'database':
      return [
        ['Readiness', data.status],
        ['Database', data.database],
      ]
    case 'collection': {
      const stats = object(data.statistics)
      return [
        ['Collection status', data.status],
        ['Recorded events', stats.events],
        ['Synchronized events', stats.synchronized],
        ['Pending synchronization', stats.pending],
        ['Latest reading', stats.latest_reading],
        ['Meter count', Array.isArray(data.meters)
          ? data.meters.length : null],
        ['Simulated telemetry', data.simulated],
        ['Data retrieved', data.retrieved_at],
      ]
    }
    case 'fabric':
      return [
        ['Gateway status', data.status],
        ['Channel', data.channel],
        ['Chaincode', data.chaincode],
        ['Access mode', data.mode],
        ['Simulated credits', data.simulated_credits],
      ]
    case 'ledger':
      return [
        ['Total credits', data.total_credits],
        ['Active credits', data.active_credits],
        ['Retired credits', data.retired_credits],
        ['Verified credit records', data.verified_credits],
        ['Total quantity (kgCO2e)', data.total_quantity_kg],
        ['Externally certified', data.externally_certified],
      ]
    case 'standards':
      return [
        ['Register version', data.register_version],
        ['Registered sources', Array.isArray(data.sources)
          ? data.sources.length : null],
        ['Legal review required', data.legal_review_required],
      ]
    default:
      return []
  }
}

function classify(id: string, data: Data): Reading['state'] {
  if (id === 'api')
    return data.status === 'healthy' ? 'online' : 'degraded'

  if (id === 'database')
    return data.status === 'ready' &&
      data.database === 'connected' ? 'online' : 'degraded'

  if (id === 'collection')
    return data.status === 'available' ? 'online' : 'degraded'

  if (id === 'fabric')
    return ['ready', 'healthy', 'available', 'ok']
      .includes(String(data.status).toLowerCase())
      ? 'online' : 'degraded'

  if (id === 'ledger')
    return typeof data.total_credits === 'number'
      ? 'online' : 'unknown'

  if (id === 'standards')
    return Array.isArray(data.sources)
      ? 'online' : 'unknown'

  return 'unknown'
}

async function probe(
  service: typeof services[number],
  signal: AbortSignal,
): Promise<Reading> {
  const start = performance.now()

  try {
    const response = await fetch(service.path, {
      credentials: 'same-origin',
      cache: 'no-store',
      signal: AbortSignal.any([
        signal,
        AbortSignal.timeout(12000),
      ]),
    })

    const latency = Math.round(performance.now() - start)
    const checked = new Date().toISOString()

    if (!response.ok) {
      return {
        state: response.status === 401 ||
          response.status === 403
          ? 'unknown' : 'unavailable',
        latency,
        checked,
        data: null,
        detail: `Backend HTTP ${response.status}`,
      }
    }

    const data = object(await response.json())

    return {
      state: classify(service.id, data),
      latency,
      checked,
      data,
      detail: 'Backend response received',
    }
  } catch {
    return {
      state: 'unknown',
      latency: null,
      checked: new Date().toISOString(),
      data: null,
      detail: 'Request failed or timed out',
    }
  }
}

export default function LiveTopology({
  trace,
}: {
  trace?: TraceEvent[]
}) {
  const [readings, setReadings] =
    useState<Record<string, Reading>>({})

  const [selected, setSelected] = useState('api')
  const [refreshing, setRefreshing] = useState(false)
  const [refresh, setRefresh] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    let timer: ReturnType<typeof setTimeout>

    async function update() {
      setRefreshing(true)

      const results = await Promise.all(
        services.map(async service =>
          [service.id, await probe(
            service, controller.signal
          )] as const
        )
      )

      if (controller.signal.aborted) return

      setReadings(Object.fromEntries(results))
      setRefreshing(false)
      timer = setTimeout(update, 15000)
    }

    void update()

    return () => {
      controller.abort()
      clearTimeout(timer)
    }
  }, [refresh])

  const service = services.find(
    item => item.id === selected
  )!

  const reading = readings[selected] ?? unknown

  const events = Array.isArray(trace) ? trace : []

  return (
    <section className="lt-panel">
      <header className="lt-header">
        <div>
          <small>carbon-assurance / OPERATIONAL INTELLIGENCE</small>
          <h2>Live system architecture</h2>
          <p>
            Backend responses, measured request latency
            and recorded execution evidence.
          </p>
        </div>

        <button
          disabled={refreshing}
          onClick={() => setRefresh(n => n + 1)}
        >
          {refreshing ? 'Checking services…' : 'Refresh status'}
        </button>
      </header>

      <div className="lt-summary">
        <div>
          <small>Responsive checks</small>
          <strong>
            {services.filter(s =>
              readings[s.id]?.state === 'online'
            ).length}/{services.length}
          </strong>
        </div>
        <div>
          <small>Refresh interval</small>
          <strong>15 seconds</strong>
        </div>
        <div>
          <small>Measurement source</small>
          <strong>Backend HTTP</strong>
        </div>
      </div>

      <div className="lt-client">
        <small>CLIENT / PRESENTATION LAYER</small>
        <strong>carbon-assurance Workspace</strong>
        <span>Authenticated API requests</span>
      </div>

      <div className="lt-connector" aria-hidden="true"/>

      <div className="lt-grid">
        {services.map(item => {
          const r = readings[item.id] ?? unknown

          return (
            <button
              key={item.id}
              className="lt-node"
              data-state={r.state}
              aria-pressed={selected === item.id}
              onClick={() => setSelected(item.id)}
            >
              <small>{item.category}</small>
              <strong>{item.name}</strong>
              <span className="lt-state">
                <i aria-hidden="true"/>
                {r.state}
              </span>
              <span>
                {r.latency === null
                  ? 'Not measured'
                  : `${r.latency} ms`}
              </span>
            </button>
          )
        })}
      </div>

      <aside className="lt-inspector">
        <small>SELECTED COMPONENT</small>
        <h3>{service.name}</h3>
        <p>{service.description}</p>

        <dl>
          <div><dt>Endpoint</dt><dd>{service.path}</dd></div>
          <div><dt>State</dt><dd>{reading.state}</dd></div>
          <div><dt>Response time</dt><dd>
            {reading.latency === null
              ? 'Not measured'
              : `${reading.latency} ms`}
          </dd></div>
          <div><dt>Last checked</dt><dd>
            {reading.checked
              ? new Date(reading.checked).toLocaleString()
              : 'Not checked'}
          </dd></div>
          {reading.data &&
            fields(service.id, reading.data).map(([key, value]) =>
              <div key={key}>
                <dt>{key}</dt>
                <dd>{scalar(value)}</dd>
              </div>
            )}
        </dl>

        <p>{reading.detail}</p>
      </aside>

      <section className="lt-trace">
        <small>BACKEND EXECUTION EVIDENCE</small>
        <h3>Recorded processing sequence</h3>

        {!events.length ? (
          <p>
            Run a verification to inspect actual
            backend execution stages.
          </p>
        ) : (
          <ol>
            {events.map((event, index) =>
              <li key={`${event.stage}-${index}`}>
                <div>
                  <strong>
                    {event.stage.replaceAll('_', ' ')}
                  </strong>
                  <span>{event.status}</span>
                </div>
                <b>
                  {typeof event.duration_ms === 'number' &&
                    Number.isFinite(event.duration_ms) &&
                    event.duration_ms >= 0
                    ? `${event.duration_ms.toFixed(3)} ms`
                    : 'Not recorded'}
                </b>
              </li>
            )}
          </ol>
        )}
      </section>

      <p className="lt-boundary">
        HTTP latency includes browser and proxy overhead.
        Connectivity does not establish regulatory compliance,
        independent assurance or physical meter authenticity.
        Unprobed internal services remain unverified.
      </p>
    </section>
  )
}
