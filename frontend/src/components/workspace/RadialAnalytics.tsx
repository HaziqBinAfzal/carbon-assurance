import './RadialAnalytics.css'

type Segment = {
  label: string
  value: number
  color: string
}

export function numeric(value: unknown): number | null {
  if (
    typeof value !== 'number' &&
    typeof value !== 'string'
  ) return null

  if (String(value).trim() === '') return null

  const n = Number(value)
  return Number.isFinite(n) ? n : null
}

const format = (value: number, digits = 2) =>
  value.toLocaleString('en-US', {
    maximumFractionDigits: digits,
  })

export function Donut({
  segments,
  center,
  caption,
}: {
  segments: Segment[]
  center: string
  caption: string
}) {
  const valid = segments.filter(
    s => Number.isFinite(s.value) && s.value >= 0
  )

  const total = valid.reduce((sum,s) => sum+s.value,0)
  const circumference = 2*Math.PI*76

  return (
    <div className="ra-donut">
      <svg viewBox="0 0 220 220"
        role="img"
        aria-label={
          `${caption}: ` +
          valid.map(s => `${s.label}: ${s.value}`).join(', ')
        }>

        <circle cx="110" cy="110" r="94"
          fill="none"
          stroke="#dce6de"
          strokeWidth="1"
          strokeDasharray="2 6"/>

        <circle cx="110" cy="110" r="76"
          fill="none"
          stroke="#e8eee9"
          strokeWidth="21"/>

        {total > 0 && valid.map((s,i) => {
          if (s.value === 0) return null

          const previous = valid.slice(0,i)
            .reduce((sum,v) => sum+v.value,0)

          const length = s.value/total*circumference

          return (
            <circle key={s.label}
              className="ra-segment"
              cx="110" cy="110" r="76"
              fill="none"
              stroke={s.color}
              strokeWidth="21"
              strokeDasharray={
                `${Math.max(0,length-(length>5?3:0))}
                 ${circumference}`
              }
              strokeDashoffset={
                -previous/total*circumference
              }
              transform="rotate(-90 110 110)">
              <title>
                {s.label}: {format(s.value,4)}
                {' · '}{format(s.value/total*100,1)}%
              </title>
            </circle>
          )
        })}

        <circle cx="110" cy="110" r="58"
          fill="none"
          stroke="#e5ece6"
          strokeWidth="1"/>

        <text x="110" y="108"
          textAnchor="middle"
          fontSize="29"
          fontWeight="600"
          fill="#173d2c">
          {center}
        </text>

        <text x="110" y="129"
          textAnchor="middle"
          fontSize="10"
          letterSpacing="1"
          fill="#718477">
          {caption}
        </text>
      </svg>
    </div>
  )
}

export function RadialGauge({
  value,
  minimum = 0,
  maximum = 100,
  label,
  unit = '%',
  color = '#397c58',
}: {
  value: number | null
  minimum?: number
  maximum?: number
  label: string
  unit?: string
  color?: string
}) {
  const valid = value !== null &&
    Number.isFinite(value) &&
    maximum > minimum

  const ratio = valid
    ? Math.max(0,Math.min(
        1,(value-minimum)/(maximum-minimum)
      ))
    : 0

  return (
    <div className="ra-gauge">
      <svg viewBox="0 0 240 195"
        role="img"
        aria-label={`${label}: ${
          valid ? `${value}${unit}` : 'Unavailable'
        }`}>

        <path
          d="M49 151 A88 88 0 1 1 191 151"
          stroke="#e3ebe5"
          strokeWidth="16"
          strokeLinecap="round"
          fill="none"/>

        {valid && <path
          className="ra-progress"
          d="M49 151 A88 88 0 1 1 191 151"
          pathLength="100"
          stroke={color}
          strokeWidth="16"
          strokeLinecap="round"
          strokeDasharray={`${ratio*100} 100`}
          fill="none">
          <title>{label}: {format(value)}{unit}</title>
        </path>}

        {Array.from({length:21},(_,i) => {
          const angle = (144+i*252/20)*Math.PI/180
          const r1 = i%5===0 ? 99 : 103
          return <line key={i}
            x1={120+r1*Math.cos(angle)}
            y1={99+r1*Math.sin(angle)}
            x2={120+108*Math.cos(angle)}
            y2={99+108*Math.sin(angle)}
            stroke="#8ca496"
            strokeWidth={i%5===0?1.5:.7}/>
        })}

        <text x="120" y="103"
          textAnchor="middle"
          fontSize="32"
          fontWeight="600"
          fill={color}>
          {valid ? `${format(value)}${unit}` : 'N/A'}
        </text>

        <text x="120" y="123"
          textAnchor="middle"
          fontSize="10"
          fill="#6d8274">
          {label}
        </text>

        <text x="43" y="176"
          fontSize="10"
          fill="#6d8274">
          {format(minimum)}{unit}
        </text>

        <text x="197" y="176"
          textAnchor="end"
          fontSize="10"
          fill="#6d8274">
          {format(maximum)}{unit}
        </text>
      </svg>
    </div>
  )
}

export function FreightAnalytics({
  baseline,
  estimate,
  lower,
  upper,
}: {
  baseline: unknown
  estimate: unknown
  lower: unknown
  upper: unknown
}) {
  const b = numeric(baseline)
  const e = numeric(estimate)
  const lo = numeric(lower)
  const hi = numeric(upper)

  const change = b !== null && b > 0 && e !== null
    ? (e-b)/b*100 : null

  const scale = Math.max(
    25,
    Math.ceil(Math.abs(change ?? 0)/25)*25
  )

  const available = b !== null &&
    e !== null &&
    lo !== null &&
    hi !== null &&
    b >= 0 && lo >= 0 &&
    lo <= e && e <= hi

  const max = Math.max(b ?? 0,hi ?? 0,e ?? 0,0.01)*1.15
  const x = (n:number) => 42+n/max*496

  return (
    <section className="ra-freight-grid">

      <article className="ra-panel">
        <small>RELATIVE EMISSIONS CHANGE</small>
        <h4>Baseline deviation</h4>

        <RadialGauge
          value={change === null ? null : Math.abs(change)}
          maximum={scale}
          label={
            change === null ? 'Unavailable'
            : change > 0 ? 'Estimated increase'
            : change < 0 ? 'Estimated decrease'
            : 'No estimated change'
          }
          color={
            change !== null && change > 0
              ? '#b98539' : '#397c58'
          }/>

        <p>Relative change against the recorded baseline.
          The gauge scale is a display range, not a regulatory limit.</p>
      </article>

      <article className="ra-panel">
        <small>MODEL UNCERTAINTY</small>
        <h4>Prediction interval</h4>

        {available ? (
          <svg viewBox="0 0 580 205"
            role="img"
            aria-label={
              `Baseline ${b}, estimate ${e},
               lower bound ${lo}, upper bound ${hi} tonnes CO2e`
            }>

            {Array.from({length:5},(_,i) => {
              const v=max*i/4
              return <g key={i}>
                <line x1={x(v)} x2={x(v)}
                  y1="30" y2="161"
                  stroke="#e1e9e3"
                  strokeDasharray="3 4"/>
                <text x={x(v)} y="181"
                  textAnchor="middle"
                  fontSize="11" fill="#657b6d">
                  {format(v)}
                </text>
              </g>
            })}

            <text x="42" y="22"
              fontSize="11" fill="#657b6d">
              Emissions · tCO₂e
            </text>

            <rect x="42" y="48"
              width={x(b)-42} height="27"
              rx="4" fill="#a6bbae"/>

            <text x="42" y="43"
              fontSize="12" fill="#173d2c">
              Baseline · {format(b,4)}
            </text>

            <rect x="42" y="107"
              width={x(e)-42} height="27"
              rx="4" fill="#397c58"/>

            <text x="42" y="102"
              fontSize="12" fill="#173d2c">
              ML estimate · {format(e,4)}
            </text>

            <line x1={x(lo)} x2={x(hi)}
              y1="120.5" y2="120.5"
              stroke="#173d2c"
              strokeWidth="3"/>

            {[lo,hi].map((v,i) => (
              <line key={i}
                x1={x(v)} x2={x(v)}
                y1="112" y2="129"
                stroke="#173d2c"
                strokeWidth="2"/>
            ))}

            <circle cx={x(e)} cy="120.5"
              r="5" fill="#fff"
              stroke="#173d2c"
              strokeWidth="2"/>

            <text x={x(lo)} y="151"
              textAnchor="end"
              fontSize="11" fill="#526d5c">
              {format(lo,4)}
            </text>

            <text x={x(hi)} y="151"
              textAnchor="start"
              fontSize="11" fill="#526d5c">
              {format(hi,4)}
            </text>
          </svg>
        ) : <p>Prediction interval unavailable.</p>}

        <p>Recorded model prediction bounds.
          Statistical coverage has not been independently validated.</p>
      </article>
    </section>
  )
}
