export const engines = [
  {
    id: 'ledger',
    name: 'Carbon ledger',
    technology: 'Hyperledger Fabric',
    description: 'Issuance, transfer, retirement and duplicate-credit prevention.',
  },
  {
    id: 'emissions',
    name: 'Emissions intelligence',
    technology: 'MQTT / InfluxDB / ML',
    description: 'Scope 1, 2 and 3 emissions calculation and validation.',
  },
  {
    id: 'assurance',
    name: 'Evidence assurance',
    technology: 'SHA-256 / Ed25519',
    description: 'Evidence integrity, digital signatures and independent review.',
  },
  {
    id: 'greenwashing',
    name: 'Greenwashing detection',
    technology: 'Machine learning / NLP',
    description: 'Claim analysis, inconsistencies and peer benchmarking.',
  },
  {
    id: 'devsecops',
    name: 'DevSecOps',
    technology: 'Pytest / Bandit / CI',
    description: 'Software testing, security analysis and build verification.',
  },
  {
    id: 'compliance',
    name: 'Regulatory intelligence',
    technology: 'GHG Protocol / CSRD / SEC',
    description: 'Regulatory monitoring, evidence gaps and reporting.',
  },
] as const

export type EngineId = typeof engines[number]['id']

export type EngineStatus =
  | 'idle'
  | 'running'
  | 'passed'
  | 'failed'
  | 'pending'

export type EngineStates =
  Partial<Record<EngineId, EngineStatus>>
