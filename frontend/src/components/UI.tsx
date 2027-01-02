import { useState } from 'react'
import type { ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api } from '../lib/api'
import { obj, arr, fmt } from '../lib/workflow'
import type { Obj } from '../lib/workflow'
export const human = (s: string) =>
  s.replaceAll('_', ' ').replace(/^./, (c) => c.toUpperCase())
export const display = (v: unknown): string =>
  v == null
    ? 'Not available'
    : typeof v === 'boolean'
      ? v
        ? 'Yes'
        : 'No'
      : typeof v === 'object'
        ? 'See details'
        : String(v)
export function useLive<T>(path: string, interval = 0, enabled = true) {
  return useQuery({
    queryKey: [path],
    queryFn: () => api<T>(path),
    refetchInterval: interval || false,
    enabled,
    retry: false,
  })
}
export function Heading({
  title,
  subtitle,
  action,
}: {
  title: string
  subtitle: string
  action?: ReactNode
}) {
  return (
    <header className="ca-heading">
      <div>
        <h1>{title}</h1>
        <p>{subtitle}</p>
      </div>
      {action}
    </header>
  )
}
export function Panel({
  title,
  children,
  extra,
}: {
  title?: string
  children: ReactNode
  extra?: ReactNode
}) {
  return (
    <section className="ca-panel">
      {title && (
        <div className="ca-panelhead">
          <h2>{title}</h2>
          {extra}
        </div>
      )}
      {children}
    </section>
  )
}
export function Notice({
  children,
  error = false,
}: {
  children: ReactNode
  error?: boolean
}) {
  return (
    <div
      className={error ? 'ca-notice ca-error' : 'ca-notice'}
      role={error ? 'alert' : 'status'}
    >
      {children}
    </div>
  )
}
export function QueryState({
  query,
  empty = false,
}: {
  query: { isPending: boolean; isError: boolean; error: unknown }
  empty?: boolean
}) {
  return query.isPending ? (
    <Notice>Retrieving backend records…</Notice>
  ) : query.isError ? (
    <Notice error>
      {query.error instanceof Error ? query.error.message : 'Request failed'}
    </Notice>
  ) : empty ? (
    <Notice>No records available.</Notice>
  ) : null
}
export function Tabs({
  items,
  value,
  onChange,
}: {
  items: string[]
  value: string
  onChange: (s: string) => void
}) {
  return (
    <div role="group" className="ca-tabs" aria-label="Workspace view">
      {items.map((n) => (
        <button
          type="button"
          key={n}
          aria-pressed={n === value}
          className={n === value ? 'selected' : ''}
          onClick={() => onChange(n)}
        >
          {n}
        </button>
      ))}
    </div>
  )
}
export function Details({ value }: { value: unknown }) {
  if (Array.isArray(value))
    return value.length ? (
      <div className="ca-records">
        {value.map((v, i) => (
          <div key={i}>
            <Details value={v} />
          </div>
        ))}
      </div>
    ) : (
      <p>No entries.</p>
    )
  if (value && typeof value === 'object')
    return (
      <dl className="ca-details">
        {Object.entries(obj(value)).map(([k, v]) => (
          <div key={k}>
            <dt>{human(k)}</dt>
            <dd>
              {v && typeof v === 'object' ? (
                <details>
                  <summary>View {human(k).toLowerCase()}</summary>
                  <Details value={v} />
                </details>
              ) : (
                display(v)
              )}
            </dd>
          </div>
        ))}
      </dl>
    )
  return <span>{display(value)}</span>
}
export function Records({
  rows,
  fields,
  onPick,
}: {
  rows: Obj[]
  fields: string[]
  onPick?: (r: Obj) => void
}) {
  return rows.length ? (
    <div className="ca-tablewrap">
      <table>
        <thead>
          <tr>
            {fields.map((f) => (
              <th key={f}>{human(f)}</th>
            ))}
            {onPick && <th>Inspect</th>}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={String(r.id ?? i)}>
              {fields.map((f) => (
                <td key={f}>{display(r[f])}</td>
              ))}
              {onPick && (
                <td>
                  <button className="ca-text" onClick={() => onPick(r)}>
                    Open →
                  </button>
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  ) : (
    <Notice>No records available.</Notice>
  )
}
export function Bars({
  items,
  unit = 'kg CO₂e',
}: {
  items: { name: string; value: unknown; alt?: unknown }[]
  unit?: string
}) {
  const [selected, setSelected] = useState('')
  const val = (v: unknown) => (v == null || v === '' ? NaN : Number(v))
  const max = Math.max(
    1,
    ...items.flatMap((d) => [val(d.value), val(d.alt)]).filter(Number.isFinite),
  )
  return (
    <div className="ca-bars" aria-label="Comparison chart">
      {items.map((d) => (
        <button
          type="button"
          key={d.name}
          className={'ca-barrow ' + (selected === d.name ? 'selected' : '')}
          onClick={() => setSelected(d.name === selected ? '' : d.name)}
        >
          <span>{d.name}</span>
          <div className="ca-bartracks">
            <div className="ca-track">
              {Number.isFinite(val(d.value)) && (
                <i
                  style={{
                    width: (Math.max(0, val(d.value)) / max) * 100 + '%',
                  }}
                />
              )}
              <small>
                {Number.isFinite(val(d.value)) ? fmt(d.value) : '—'}
              </small>
            </div>
            {d.alt !== undefined && (
              <div className="ca-track alt">
                {Number.isFinite(val(d.alt)) && (
                  <i
                    style={{
                      width: (Math.max(0, val(d.alt)) / max) * 100 + '%',
                    }}
                  />
                )}
                <small>{fmt(d.alt)}</small>
              </div>
            )}
          </div>
        </button>
      ))}
      <p className="ca-small">
        {unit}
        {items.some((d) => d.alt !== undefined)
          ? ' · Forest green: reference · Sage: reported'
          : ''}
        {selected ? ' · Selected: ' + selected : ''}
      </p>
    </div>
  )
}
export function Findings({ record }: { record: Obj }) {
  const r = Object.keys(obj(record.results)).length
    ? obj(record.results)
    : record
  const nlp = obj(r.nlp_claim_analysis ?? r)
  const claims = arr(nlp.claims)
  const estimate = obj(r.scope3_estimation)
  const benchmark = obj(r.peer_benchmark)
  return (
    <div className="ca-stack">
      <div className="ca-summaryrow">
        <div>
          <span>Analysis status</span>
          <strong>
            {display(nlp.assessment_status ?? r.assessment_status)}
          </strong>
        </div>
        <div>
          <span>Claims</span>
          <strong>{display(nlp.claims_extracted)}</strong>
        </div>
        <div>
          <span>Review</span>
          <strong>
            {nlp.review_required === true
              ? 'Required'
              : nlp.review_required === false
                ? 'Not flagged'
                : 'Unknown'}
          </strong>
        </div>
      </div>
      {claims.length > 0 && (
        <Panel title="Reported versus recorded">
          <Bars
            items={claims.map((c, i) => ({
              name: 'Scope ' + display(c.scope) + ' · claim ' + (i + 1),
              value: c.reference_kg_co2e ?? null,
              alt: c.claimed_kg_co2e,
            }))}
          />
          <div className="ca-records">
            {claims.map((c, i) => (
              <div key={i}>
                <strong>
                  Scope {display(c.scope)} · {display(c.status)}
                </strong>
                <blockquote>{display(c.source_text)}</blockquote>
                <p>
                  Difference: {fmt(c.difference_kg_co2e)} kg ·{' '}
                  {fmt(c.difference_percent)}%
                </p>
              </div>
            ))}
          </div>
        </Panel>
      )}
      {Object.keys(estimate).length > 0 && (
        <Panel title="Scope 3 — separate estimate">
          <Bars
            items={[
              {
                name: 'Reference',
                value: estimate.deterministic_reference_kg_co2e,
              },
              { name: 'TensorFlow', value: estimate.estimated_kg_co2e },
              {
                name: 'Reported',
                value: obj(estimate.validation).reported_kg_co2e,
              },
            ]}
          />
          <p>Controlled model; not part of recorded inventory.</p>
        </Panel>
      )}
      {Object.keys(benchmark).length > 0 && (
        <Panel title="Peer benchmarking">
          <Bars
            unit="Emissions intensity"
            items={[
              { name: 'Company', value: benchmark.company_intensity },
              { name: 'Peer median', value: benchmark.peer_median_intensity },
            ]}
          />
          <p>
            Dataset provenance:{' '}
            {display(benchmark.provenance_status ?? benchmark.benchmark_source)}
          </p>
        </Panel>
      )}
      <div className="ca-summaryrow">
        <div>
          <span>Extraction method</span>
          <strong>{display(nlp.method)}</strong>
        </div>
        <div>
          <span>Model response</span>
          <strong>{display(obj(nlp.extraction).status)}</strong>
        </div>
      </div>
      <Notice>
        Analysis is screening only. External assurance and boundary alignment
        are not established.
      </Notice>
      <details className="ca-panel">
        <summary>Evidence, provenance and technical details</summary>
        <Details value={record} />
      </details>
    </div>
  )
}
