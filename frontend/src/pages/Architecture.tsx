import { useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import {
  ReactFlow, Background, Controls, MiniMap,
  MarkerType, Position,
} from '@xyflow/react'
import type { Node, Edge } from '@xyflow/react'
import { RefreshCw, Network } from 'lucide-react'
import '@xyflow/react/dist/style.css'
import { api } from '../lib/api'
import RuntimeWorkspace from '../components/RuntimeWorkspace'

type Observation = {
  status: string
  detail: string
  duration_ms?: number
}

type ArchitectureNode = {
  id: string
  label: string
  category: string
  observation: Observation
}

type Topology = {
  kind: string
  observed_at: string
  nodes: ArchitectureNode[]
  edges: {
    id: string
    source: string
    target: string
    label: string
  }[]
  execution_tracing_enabled: boolean
}

const statusLabel = (status: string) =>
  status.replaceAll('_', ' ')

export default function Architecture() {
  const [view, setView] = useState<
    'topology' | 'execution' | 'infrastructure'
  >('topology')
  const [selected, setSelected] = useState<string | null>(null)

  const query = useQuery({
    queryKey: ['architecture'],
    queryFn: () => api<Topology>('/api/architecture'),
    refetchInterval: 30000,
    retry: 1,
  })

  const nodes = useMemo<Node[]>(() => {
    const items = query.data?.nodes ?? []
    const groups = [...new Set(items.map(n => n.category))]

    return items.map(item => {
      const group = groups.indexOf(item.category)
      const index = items
        .filter(n => n.category === item.category)
        .findIndex(n => n.id === item.id)

      const passed = item.observation.status === 'probe_passed'
      const failed = item.observation.status === 'probe_failed'

      return {
        id: item.id,
        position: {
          x: (group % 4) * 280,
          y: Math.floor(group / 4) * 400 + index * 120,
        },
        sourcePosition: Position.Right,
        targetPosition: Position.Left,
        data: {
          label: (
            <div className="flow-node">
              <span className="node-category">{item.category}</span>
              <strong>{item.label}</strong>
              <small>
                <i className={`dot ${passed ? 'good' : failed ? 'bad' : ''}`} />
                {statusLabel(item.observation.status)}
              </small>
            </div>
          ),
        },
        style: {
          width: 220,
          borderRadius: 10,
          border: `1px solid ${passed ? '#83b99a' : failed ? '#dc9292' : '#dce4df'}`,
          background: '#ffffff',
          padding: 10,
          boxShadow: '0 3px 12px #173b2510',
        },
      }
    })
  }, [query.data])

  const edges = useMemo<Edge[]>(() =>
    (query.data?.edges ?? []).map(edge => ({
      ...edge,
      type: 'smoothstep',
      markerEnd: { type: MarkerType.ArrowClosed },
      style: { stroke: '#8da89a', strokeWidth: 1.5 },
      labelStyle: { fontSize: 10, fill: '#52685b' },
    })),
  [query.data])

  const details = query.data?.nodes.find(n => n.id === selected)

  const passed = query.data?.nodes.filter(
    n => n.observation.status === 'probe_passed',
  ).length

  const failed = query.data?.nodes.filter(
    n => n.observation.status === 'probe_failed',
  ).length

  return (
    <section className="page">
      <div className="page-heading">
        <div>
          <span className="eyebrow">SYSTEM WORKSPACE</span>
          <h1>Architecture</h1>
          <p>Application topology and observed runtime diagnostics.</p>
        </div>

        <button
          className="secondary"
          onClick={() => query.refetch()}
          disabled={query.isFetching}
        >
          <RefreshCw size={16} />
          {query.isFetching ? 'Checking…' : 'Refresh probes'}
        </button>
      </div>

      <div className="workspace-tabs">
        {(['topology', 'execution', 'infrastructure'] as const).map(
          tab => (
            <button
              key={tab}
              aria-pressed={view === tab}
              className={view === tab ? 'active' : ''}
              onClick={() => setView(tab)}
            >
              {tab === 'topology' ? 'System topology'
                : tab === 'execution' ? 'Execution'
                : 'Infrastructure'}
            </button>
          )
        )}
      </div>

      {view === 'execution' && <RuntimeWorkspace />}

      {view === 'infrastructure' && (
        <section className="panel">
          <div className="workspace-toolbar">
            <div>
              <h2>Infrastructure observations</h2>
              <p>Actual configured probes and their limitations.</p>
            </div>
          </div>

          {query.isPending && <p>Retrieving probes…</p>}

          {query.isError && (
            <div className="error">{query.error.message}</div>
          )}

          {query.data && (
            <div className="table-scroll">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Component</th>
                    <th>Category</th>
                    <th>Observation</th>
                    <th>Diagnostic detail</th>
                    <th>Duration</th>
                  </tr>
                </thead>
                <tbody>
                  {query.data.nodes.map(node => (
                    <tr key={node.id}>
                      <td><strong>{node.label}</strong></td>
                      <td>{node.category}</td>
                      <td>
                        <span className={
                          'probe-status ' + node.observation.status
                        }>
                          {statusLabel(node.observation.status)}
                        </span>
                      </td>
                      <td>{node.observation.detail}</td>
                      <td>
                        {node.observation.duration_ms === undefined
                          ? 'Not measured'
                          : `${node.observation.duration_ms} ms`}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}

      {view === 'topology' && <>
      {query.isPending && <div className="panel">Loading topology…</div>}

      {query.isError && (
        <div className="error" role="alert">{query.error.message}</div>
      )}

      {query.data && (
        <>
          <div className="metric-grid">
            {[
              ['Declared components', query.data.nodes.length],
              ['Data connections', query.data.edges.length],
              ['Passed probes', passed],
              ['Failed probes', failed],
            ].map(([label, value]) => (
              <div className="metric" key={label}>
                <span>{label}</span>
                <strong>{value}</strong>
              </div>
            ))}
          </div>

          <div className="architecture-layout">
            <div className="panel canvas-panel">
              <div className="panel-heading">
                <Network size={18} />
                <strong>System topology</strong>
              </div>

              <div className="flow-canvas">
                <ReactFlow
                  nodes={nodes}
                  edges={edges}
                  onNodeClick={(_, node) => setSelected(node.id)}
                  nodesDraggable={false}
                  nodesConnectable={false}
                  fitView
                  minZoom={0.15}
                  maxZoom={2}
                >
                  <Background gap={22} size={1} />
                  <Controls />
                  <MiniMap pannable zoomable />
                </ReactFlow>
              </div>
            </div>

            <aside className="panel node-inspector">
              <h3>Component inspector</h3>

              {details ? (
                <>
                  <span className="eyebrow">{details.category}</span>
                  <h2>{details.label}</h2>
                  <dl>
                    <dt>Observation</dt>
                    <dd>{statusLabel(details.observation.status)}</dd>
                    <dt>Probe result</dt>
                    <dd>{details.observation.detail}</dd>
                    <dt>Probe duration</dt>
                    <dd>
                      {details.observation.duration_ms !== undefined
                        ? `${details.observation.duration_ms} ms`
                        : 'Not measured'}
                    </dd>
                  </dl>
                </>
              ) : (
                <p>Select a component to inspect its runtime observation.</p>
              )}

              <div className="inspector-note">
                Declared topology is not proof of operational health.
                Only configured probes have observed results.
              </div>
            </aside>
          </div>

          <div className="observation-footer">
            <span>
              Observed: {new Date(query.data.observed_at).toLocaleString()}
            </span>
            <span>
              Execution tracing: {
                query.data.execution_tracing_enabled
                  ? 'Enabled' : 'Not implemented'
              }
            </span>
          </div>
        </>
      )}
      </>}
    </section>
  )
}
