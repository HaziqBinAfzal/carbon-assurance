import type { EngineId } from '../../core/engines'

export type Position = [number, number, number]

export type WorkflowNode = {
  id: string
  label: string
  technology: string
  position: Position
  dimensions: Position
  engine?: EngineId
}

export const nodes: WorkflowNode[] = [
  {
    id: 'telemetry',
    label: 'Telemetry',
    technology: 'MQTT / IoT',
    position: [-3.2, 0, -3.4],
    dimensions: [1.5, 0.5, 1.15],
  },
  {
    id: 'documents',
    label: 'Evidence',
    technology: 'Data ingestion',
    position: [0, 0, -3.4],
    dimensions: [1.5, 0.5, 1.15],
  },
  {
    id: 'registry',
    label: 'Registry',
    technology: 'Registry records',
    position: [3.2, 0, -3.4],
    dimensions: [1.5, 0.5, 1.15],
  },
  {
    id: 'ingestion',
    label: 'Evidence gateway',
    technology: 'FastAPI',
    position: [0, 0, -1.65],
    dimensions: [4.5, 0.65, 0.95],
  },
  {
    id: 'emissions',
    label: 'Emissions',
    technology: 'Scope 1 / 2 / 3',
    position: [-2.6, 0, 0.1],
    dimensions: [2.15, 0.85, 1.5],
    engine: 'emissions',
  },
  {
    id: 'ledger',
    label: 'Carbon ledger',
    technology: 'Hyperledger Fabric',
    position: [2.6, 0, 0.1],
    dimensions: [2.15, 0.85, 1.5],
    engine: 'ledger',
  },
  {
    id: 'greenwashing',
    label: 'Claim intelligence',
    technology: 'ML / NLP',
    position: [-2.6, 0, 2.25],
    dimensions: [2.15, 0.75, 1.4],
    engine: 'greenwashing',
  },
  {
    id: 'assurance',
    label: 'Assurance',
    technology: 'SHA-256 / Ed25519',
    position: [2.6, 0, 2.25],
    dimensions: [2.15, 0.75, 1.4],
    engine: 'assurance',
  },
  {
    id: 'compliance',
    label: 'Reporting',
    technology: 'Regulatory intelligence',
    position: [0, 0, 4.3],
    dimensions: [4.5, 0.65, 1.1],
    engine: 'compliance',
  },
  {
    id: 'devsecops',
    label: 'Security controls',
    technology: 'DevSecOps',
    position: [-4.8, 0, 0.6],
    dimensions: [0.65, 0.5, 6.4],
    engine: 'devsecops',
  },
]

export const connections = [
  ['telemetry', 'ingestion'],
  ['documents', 'ingestion'],
  ['registry', 'ingestion'],
  ['ingestion', 'emissions'],
  ['ingestion', 'ledger'],
  ['emissions', 'greenwashing'],
  ['emissions', 'assurance'],
  ['ledger', 'assurance'],
  ['greenwashing', 'assurance'],
  ['greenwashing', 'compliance'],
  ['assurance', 'compliance'],
] as const
