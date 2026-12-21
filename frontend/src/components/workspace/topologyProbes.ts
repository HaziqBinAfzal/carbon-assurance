type Data = Record<string, unknown>

export type Reading = {
  state: 'online' | 'degraded' | 'unavailable' | 'unknown'
  latency: number | null
  checked: string | null
  data: Data | null
  detail: string
}

export const services = [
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

function object(value: unknown): Data {
  return value && typeof value === 'object' &&
    !Array.isArray(value) ? value as Data : {}
}

export function scalar(value: unknown): string {
  return typeof value === 'string' ||
    typeof value === 'number' ||
    typeof value === 'boolean'
    ? String(value) : 'Not available'
}

export function fields(id: string, data: Data): [string, unknown][] {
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

export async function probe(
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
