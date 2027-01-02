import { useState } from 'react'
import {
  Heading,
  Panel,
  Tabs,
  useLive,
  QueryState,
  Bars,
  Records,
  Notice,
  Details,
} from '../components/UI'
import { arr, fmt, post, message } from '../lib/workflow'
import type { Obj } from '../lib/workflow'
export default function Inventory() {
  const [hours, setHours] = useState(24),
    [tab, setTab] = useState('Overview'),
    [anomaly, setAnomaly] = useState<Obj | null>(null),
    [error, setError] = useState(''),
    [busy, setBusy] = useState(false),
    [reported, setReported] = useState('')
  const summary = useLive<Obj>('/api/emissions/summary?hours=' + hours, 30000),
    measurement = useLive<Obj>(
      '/api/emissions/measurements?hours=' + hours + '&limit=1000',
      30000,
    )
  const rows = arr(measurement.data?.measurements)
  const selected =
    tab === 'Overview'
      ? rows
      : rows.filter((r) => String(r.scope) === tab.slice(-1))
  return (
    <div className="ca-workspace">
      <Heading
        title="Emissions intelligence"
        subtitle="Recorded telemetry and independently estimated Scope 3 emissions."
        action={
          <select
            aria-label="Time range"
            value={hours}
            onChange={(e) => setHours(Number(e.target.value))}
          >
            {[1, 24, 168, 720, 8760].map((h) => (
              <option key={h} value={h}>
                {h} hours
              </option>
            ))}
          </select>
        }
      />
      <Tabs
        items={['Overview', 'Scope 1', 'Scope 2', 'Scope 3']}
        value={tab}
        onChange={setTab}
      />
      <QueryState query={summary} />
      {summary.data?.demonstration_only === true && (
        <Notice>
          Demonstration telemetry, not a certified emissions inventory.
        </Notice>
      )}
      {tab === 'Scope 3' ? (
        <Notice>
          Scope 3 estimates are separate from Scope 1 and 2 telemetry. Open Qwen
          intelligence for the TensorFlow estimator.
        </Notice>
      ) : (
        <>
          <div className="ca-summaryrow">
            {[
              ['Recorded total', summary.data?.total_kg_co2e],
              ['Scope 1', summary.data?.scope_1_kg_co2e],
              ['Scope 2', summary.data?.scope_2_kg_co2e],
              ['Measurements', summary.data?.measurement_count],
            ].map(([n, v]) => (
              <div key={String(n)}>
                <span>{String(n)}</span>
                <strong>
                  {fmt(v)}
                  {n === 'Measurements' ? '' : ' kg'}
                </strong>
              </div>
            ))}
          </div>
          <Panel title="Recorded inventory">
            <Bars
              items={[
                ...(tab !== 'Scope 2'
                  ? [{ name: 'Scope 1', value: summary.data?.scope_1_kg_co2e }]
                  : []),
                ...(tab !== 'Scope 1'
                  ? [{ name: 'Scope 2', value: summary.data?.scope_2_kg_co2e }]
                  : []),
              ]}
            />
          </Panel>
          <Panel title="Recent measurement trend">
            <QueryState query={measurement} empty={!selected.length} />
            {selected.length > 0 && (
              <Bars
                items={selected
                  .slice(0, 12)
                  .reverse()
                  .map((r, i) => ({
                    name: String(r._time ?? 'Measurement ' + (i + 1)),
                    value: r.kg_co2e,
                  }))}
              />
            )}
            <p className="ca-small">
              Up to 12 recent rows shown in the chart; inventory aggregates come
              directly from the summary endpoint.
            </p>
          </Panel>
          <Panel title="Measurement records">
            <Records
              rows={selected}
              fields={[
                '_time',
                'scope',
                'meter_id',
                'activity',
                'quantity',
                'unit',
                'kg_co2e',
              ]}
            />
          </Panel>
        </>
      )}
      <Panel title="Anomaly detection">
        <p>
          Compare the recorded inventory total with an explicitly supplied
          reported amount (kg CO₂e).
        </p>
        <label>
          Reported kg CO₂e
          <input
            type="number"
            min={0}
            max={200000}
            value={reported}
            onChange={(e) => setReported(e.target.value)}
          />
        </label>
        <button
          disabled={
            busy ||
            !reported ||
            Number(summary.data?.total_kg_co2e) < 100 ||
            Number(summary.data?.total_kg_co2e) > 100000 ||
            !summary.data
          }
          onClick={async () => {
            setBusy(true)
            setError('')
            try {
              setAnomaly(
                await post<Obj>('/api/intelligence/anomaly/detect', {
                  reference_kg_co2e: Number(summary.data?.total_kg_co2e),
                  reported_kg_co2e: Number(reported),
                }),
              )
            } catch (e) {
              setError(message(e))
            } finally {
              setBusy(false)
            }
          }}
        >
          Evaluate measurements
        </button>
        {error && <Notice error>{error}</Notice>}
        {anomaly && <Details value={anomaly} />}
      </Panel>
    </div>
  )
}
