import { Donut, RadialGauge, numeric } from './RadialAnalytics'
import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import './ControlCenter.css'

type Numeric = number | string

type Overview = {
  status: string
  company_id: string
  period: { id: string; status: string }
  statistics: {
    events: number
    synchronized: number
    pending: number
    latest_reading: string
  }
  meters: {
    meter_id: string
    readings: number
    consumption_kwh: Numeric
    last_reading: string
  }[]
  series: {
    meter_id: string
    event_timestamp: string
    quantity_kwh: Numeric
  }[]
  emissions: {
    scope: number
    tco2e: Numeric
    activity_records: number
  }[]
  alerts: { total: number; open: number }
  assessments: { assessed: number }
  retrieved_at: string
  simulated: boolean
  source: string
}

const fmt = (value: unknown, digits = 0) => {
  if (value === null || value === undefined || value === '') return '—'
  const n = Number(value)
  return Number.isFinite(n)
    ? n.toLocaleString('en-US', {
        minimumFractionDigits: digits,
        maximumFractionDigits: digits,
      })
    : '—'
}

const timestamp = (value: string) =>
  new Date(value).toLocaleString()

function Metric({
  label, value, unit, note, warning = false,
}: {
  label: string
  value: string
  unit?: string
  note: string
  warning?: boolean
}) {
  return (
    <article className={`cc-metric ${warning ? 'cc-warning' : ''}`}>
      <span>{label}</span>
      <div>{value} <small>{unit}</small></div>
      <p>{note}</p>
    </article>
  )
}

function MeterChart({
  name, readings,
}: {
  name: string
  readings: Overview['series']
}) {
  const points = readings
    .filter(r => Number.isFinite(Number(r.quantity_kwh))
      && Number.isFinite(Date.parse(r.event_timestamp)))
    .sort((a,b) => Date.parse(a.event_timestamp)
      - Date.parse(b.event_timestamp))

  const values = points.map(r => Number(r.quantity_kwh))
  const max = Math.max(1, ...values) * 1.12
  const minTime = points.length
    ? Date.parse(points[0].event_timestamp) : 0
  const maxTime = points.length
    ? Date.parse(points[points.length-1].event_timestamp) : 1

  const coordinates = points.map(r => ({
    x: 58 + (Date.parse(r.event_timestamp) - minTime)
      / Math.max(1,maxTime-minTime) * 650,
    y: 205 - Number(r.quantity_kwh) / max * 170,
  }))

  const line = coordinates.map(p => `${p.x},${p.y}`).join(' ')
  const latest = values.at(-1)

  return (
    <article className="cc-panel cc-chart">
      <div className="cc-panel-heading">
        <div>
          <span className="cc-eyebrow">INDUSTRIAL TELEMETRY</span>
          <h3>{name}</h3>
        </div>
        <div className="cc-chart-value">
          {fmt(latest,3)} <small>kWh</small>
        </div>
      </div>

      {points.length > 0 ? (
        <svg viewBox="0 0 740 245"
          role="img"
          aria-label={`${name}: recorded energy per interval`}>
          {[0,.25,.5,.75,1].map(t => (
            <g key={t}>
              <line x1="58" x2="708"
                y1={205-t*170} y2={205-t*170}
                stroke="#dce6df" strokeDasharray="3 5"/>
              <text x="46" y={209-t*170}
                textAnchor="end" fill="#68796f" fontSize="11">
                {fmt(max*t,2)}
              </text>
            </g>
          ))}

          <polygon
            points={`${coordinates[0].x},205 ${line} ${coordinates.at(-1)?.x},205`}
            fill="#dcece2" opacity=".7"/>

          <polyline points={line} fill="none"
            stroke="#28704d" strokeWidth="2.4"
            strokeLinejoin="round" strokeLinecap="round"/>

          {coordinates.map((p,i) => (
            <circle key={i} cx={p.x} cy={p.y}
              r="2.5" fill="#28704d">
              <title>
                {timestamp(points[i].event_timestamp)}:
                {' '}{values[i]} kWh
              </title>
            </circle>
          ))}

          {[0,.25,.5,.75,1].map(t => (
            <text key={t} x={58+t*650} y="229"
              textAnchor="middle" fontSize="10" fill="#68796f">
              {new Date(minTime+(maxTime-minTime)*t)
                .toLocaleTimeString([], {
                  hour:'2-digit', minute:'2-digit', second:'2-digit',
                })}
            </text>
          ))}
        </svg>
      ) : <p className="cc-empty">No readings available.</p>}

      <div className="cc-chart-footer">
        <span>Energy per recorded interval</span>
        <span>Latest {points.length} readings</span>
      </div>
    </article>
  )
}

function Dashboard({ close }: { close: () => void }) {
  const [data,setData] = useState<Overview|null>(null)
  const [error,setError] = useState('')
  const [paused,setPaused] = useState(false)
  const [refresh,setRefresh] = useState(0)

  useEffect(() => {
    let active = true
    let timer: ReturnType<typeof setTimeout>
    const controller = new AbortController()

    async function load() {
      try {
        const response = await fetch('/api/control-center/overview', {
          credentials: 'same-origin',
          cache: 'no-store',
          signal: controller.signal,
        })

        if (!response.ok) {
          if (response.status === 401 || response.status === 403) {
            if (active) {
              setData(null)
              setError('Session expired or access denied.')
            }
            return
          }
          throw new Error(`Collection unavailable (${response.status})`)
        }

        const next = await response.json() as Overview
        if (active) {
          setData(next)
          setError('')
        }
      } catch (e) {
        if (active) setError(
          e instanceof Error ? e.message : 'Connection unavailable'
        )
      } finally {
        if (active && !paused) timer = setTimeout(load,5000)
      }
    }

    void load()

    return () => {
      active = false
      controller.abort()
      clearTimeout(timer)
    }
  },[paused,refresh])

  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if (e.key === 'Escape') close()
    }
    document.addEventListener('keydown',handler)
    return () => document.removeEventListener('keydown',handler)
  },[close])

  const d = data?.status === 'available' ? data : null
  const scope = (n: number) =>
    d?.emissions.find(e => e.scope === n)?.tco2e

  const knownTotal = d?.emissions.length
    ? d.emissions.reduce((sum,e) => sum+Number(e.tco2e),0)
    : null

  const sync = d && d.statistics.events > 0
    ? d.statistics.synchronized/d.statistics.events*100
    : null

  return (
    <main className="cc-screen" aria-label="ESG Control Center">
      <header className="cc-header">
        <div className="cc-brand">
          <div className="cc-brand-symbol">V</div>
          <div>
            <strong>VERIDIAN</strong>
            <small>CLIMATE EVIDENCE INTELLIGENCE</small>
          </div>
        </div>

        <div className="cc-header-actions">
          <span className={`cc-status ${error ? 'failed' : ''}`}>
            <i/>
            {error ? 'Connection issue'
              : paused ? 'Paused'
              : d ? 'Auto-refresh' : 'Connecting'}
          </span>
          <button onClick={() => setPaused(p => !p)}>
            {paused ? 'Resume' : 'Pause'}
          </button>
          <button onClick={() => setRefresh(n => n+1)}>
            Refresh
          </button>
          <button onClick={close}>Back to workspace ↗</button>
        </div>
      </header>

      <div className="cc-content">
        <section className="cc-title">
          <div>
            <span className="cc-eyebrow">01 / PLATFORM OBSERVABILITY</span>
            <h1>ESG Control Center</h1>
            <p>Industrial emissions, collection integrity and operational monitoring.</p>
          </div>
          <div className="cc-period">
            <span>REPORTING PERIOD</span>
            <strong>{d?.period.id ?? '—'}</strong>
            <small>{d?.company_id ?? 'APEX'} · {d?.period.status ?? 'Connecting'}</small>
          </div>
        </section>

        <div className="cc-notice">
          SIMULATED INDUSTRIAL DATA
          <span>Not independently assured · No legal compliance determination</span>
        </div>

        {error && <div className="cc-error" role="alert">
          {error}{d ? ' — showing last successful snapshot.' : ''}
        </div>}

        {!d && !error && <div className="cc-empty">
          {data?.status === 'no_data'
            ? 'No collection data available.'
            : 'Retrieving collection evidence…'}
        </div>}

        {d && <>
          <section className="cc-metrics">
            <Metric label="Known emissions"
              value={fmt(knownTotal,2)} unit="tCO₂e"
              note="Recorded scopes only"/>
            <Metric label="Accepted events"
              value={fmt(d.statistics.events)}
              note="PostgreSQL telemetry"/>
            <Metric label="InfluxDB synchronization"
              value={fmt(sync,1)} unit="%"
              note={`${fmt(d.statistics.pending)} pending delivery`}/>
            <Metric label="Open anomalies"
              value={fmt(d.alerts.open)}
              note="Recorded open alerts"
              warning={d.alerts.open > 0}/>
          </section>


          <section className="cc-radial-grid">

            <article className="cc-panel">
              <span className="cc-eyebrow">
                CARBON ACCOUNTING
              </span>
              <h3>Emissions composition</h3>

              <Donut
                segments={d.emissions.flatMap(e=>{
                  const value=numeric(e.tco2e)
                  return value===null || value<0 ? [] : [{
                    label:`Scope ${e.scope}`,
                    value,
                    color:({
                      1:'#a6bbae',
                      2:'#397c58',
                      3:'#7b92ad'
                    } as Record<number,string>)[e.scope]
                      ?? '#9ca6a0'
                  }]
                })}
                center={fmt(knownTotal,2)}
                caption="tCO₂e"
              />

              <div className="cc-radial-legend">
                {[1,2,3].map(n=>
                  <div key={n}>
                    <i style={{background:
                      ['','#a6bbae','#397c58','#7b92ad'][n]
                    }}/>
                    Scope {n}
                    <strong>{scope(n)==null
                      ? 'No records'
                      : `${fmt(scope(n),2)} tCO₂e`}
                    </strong>
                  </div>
                )}
              </div>
            </article>

            <article className="cc-panel">
              <span className="cc-eyebrow">
                COLLECTION INTEGRITY
              </span>
              <h3>Delivery synchronization</h3>

              <RadialGauge
                value={sync}
                label="Marked synchronized"
                color="#397c58"
              />

              <div className="cc-radial-legend">
                <div>
                  <i style={{background:'#397c58'}}/>
                  Synchronized
                  <strong>{fmt(d.statistics.synchronized)}</strong>
                </div>
                <div>
                  <i style={{background:'#b98539'}}/>
                  Pending
                  <strong>{fmt(d.statistics.pending)}</strong>
                </div>
              </div>

              <p className="cc-muted">
                Recorded delivery flags, not an independent
                InfluxDB availability check.
              </p>
            </article>

            <article className="cc-panel">
              <span className="cc-eyebrow">
                ANOMALY MONITORING
              </span>
              <h3>Alert distribution</h3>

              <Donut
                segments={[
                  {
                    label:'Open',
                    value:d.alerts.open,
                    color:'#c49a51'
                  },
                  {
                    label:'Not open',
                    value:Math.max(
                      0,d.alerts.total-d.alerts.open
                    ),
                    color:'#8ca99a'
                  }
                ]}
                center={fmt(d.alerts.total)}
                caption="ALERTS"
              />

              <div className="cc-radial-legend">
                <div>
                  <i style={{background:'#c49a51'}}/>
                  Open alerts
                  <strong>{fmt(d.alerts.open)}</strong>
                </div>
                <div>
                  <i style={{background:'#8ca99a'}}/>
                  Not open
                  <strong>{fmt(
                    d.alerts.total-d.alerts.open
                  )}</strong>
                </div>
              </div>

              <p className="cc-muted">
                Alerts indicate investigation requirements,
                not confirmed reporting violations.
              </p>
            </article>

          </section>

    <section className="cc-charts">
            {d.meters.map(m => (
              <MeterChart key={m.meter_id}
                name={m.meter_id === 'ELECTRICITY-001'
                  ? 'Electricity'
                  : m.meter_id === 'FUEL-001'
                    ? 'Natural gas' : m.meter_id}
                readings={d.series.filter(r =>
                  r.meter_id === m.meter_id)}/>
            ))}
          </section>

          <section className="cc-bottom">
            <article className="cc-panel">
              <span className="cc-eyebrow">CARBON ACCOUNTING</span>
              <h3>Emissions inventory</h3>

              {[1,2,3].map(n => {
                const value = scope(n)
                const ratio = knownTotal && value != null
                  ? Number(value)/knownTotal*100 : 0
                return (
                  <div className="cc-scope" key={n}>
                    <div>
                      <span>Scope {n} · {
                        ['','Direct emissions','Purchased energy',
                        'Value chain'][n]
                      }</span>
                      <strong>{value == null
                        ? 'No records'
                        : `${fmt(value,2)} tCO₂e`}</strong>
                    </div>
                    <div className="cc-track">
                      <i style={{width:`${Math.max(0,Math.min(100,ratio))}%`}}/>
                    </div>
                  </div>
                )
              })}
              <p className="cc-muted">
                Gross recorded emissions. No carbon-credit deductions.
              </p>
            </article>

            <article className="cc-panel">
              <span className="cc-eyebrow">COLLECTION NETWORK</span>
              <h3>Meter registry</h3>

              {d.meters.map(m => (
                <div className="cc-meter" key={m.meter_id}>
                  <strong>{m.meter_id}</strong>
                  <span>{fmt(m.consumption_kwh,2)} kWh</span>
                  <small>{fmt(m.readings)} readings</small>
                  <small>Last reading: {timestamp(m.last_reading)}</small>
                </div>
              ))}
            </article>

            <article className="cc-panel">
              <span className="cc-eyebrow">DATA QUALITY</span>
              <h3>Assessment pipeline</h3>
              <div className="cc-quality-row">
                Recorded assessments
                <strong>{fmt(d.assessments.assessed)}</strong>
              </div>
              <div className="cc-quality-row">
                Total alerts
                <strong>{fmt(d.alerts.total)}</strong>
              </div>
              <div className="cc-quality-row">
                Open alerts
                <strong className="cc-alert">{fmt(d.alerts.open)}</strong>
              </div>
              <div className="cc-quality-row">
                Pending synchronization
                <strong>{fmt(d.statistics.pending)}</strong>
              </div>
              <p className="cc-muted">
                Anomaly alerts require investigation; they do not
                independently establish reporting errors.
              </p>
            </article>
          </section>

          <section className="cc-panel cc-engines">
            <span className="cc-eyebrow">VERIDIAN / INTELLIGENCE ARCHITECTURE</span>
            <h3>Verification domains</h3>
            <div className="cc-engine-grid">
              {[
                ['01','Carbon credit verification','Hyperledger Fabric'],
                ['02','Automated emissions tracking','MQTT · PostgreSQL · InfluxDB'],
                ['03','Third-party audit integration','Evidence · Cryptographic proofs'],
                ['04','ESG analytics','TensorFlow · NLP · Anomaly detection'],
                ['05','Secure software delivery','DevSecOps · Quality gates'],
                ['06','Regulatory reporting','Standards · Disclosure · Audit trail'],
              ].map(([id,title,detail]) => (
                <div key={id}>
                  <span>{id}</span>
                  <strong>{title}</strong>
                  <small>{detail}</small>
                </div>
              ))}
            </div>
            <p className="cc-muted">
              Domain directory. Individual verification outcomes
              remain available in the verification workspace.
            </p>
          </section>

          <footer className="cc-footer">
            <span>Source: Collection PostgreSQL · InfluxDB delivery records</span>
            <span>Snapshot: {timestamp(d.retrieved_at)}</span>
            <span>Developed by Haziq</span>
          </footer>
        </>}
      </div>
    </main>
  )
}

export default function ControlCenter() {
  const [open,setOpen] = useState(false)

  return <>
    <button type="button" onClick={() => setOpen(true)}>
      Control Center
    </button>
    {open && createPortal(
      <Dashboard close={() => setOpen(false)}/>,
      document.body
    )}
  </>
}
