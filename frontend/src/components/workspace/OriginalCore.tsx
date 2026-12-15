const engines = [
  ['ledger','Carbon credits','Hyperledger Fabric'],
  ['emissions','Emissions','Calculation / TensorFlow'],
  ['assurance','Evidence assurance','SHA-256 / Ed25519'],
  ['greenwashing','Claim analysis','spaCy / Random Forest'],
  ['quality','DevSecOps','Quality gate / SBOM'],
  ['compliance','Regulatory readiness','Disclosure register']
]

type Props = {
  engine: string
  phase: string
  locked: boolean
  onSelect: (id: string) => void
}

export default function OriginalCore({
  engine, phase, locked, onSelect
}: Props) {
  return <>
    <section className="original-intro">
      <small>EVIDENCE INTELLIGENCE / 01</small>
      <h1>From evidence to confidence.</h1>
      <p>Inspect, calculate and verify sustainability data.</p>
    </section>

    <section className="original-core" data-phase={phase}>
      <div className="original-sources">
        <small>01 / EVIDENCE</small>
        {[
          ['Industrial data','IoT · MQTT · InfluxDB'],
          ['Evidence files','CSV / demonstration'],
          ['Records','PostgreSQL']
        ].map(([name,detail])=>
          <div key={name}>
            <b>{name}</b>
            <span>{detail}</span>
          </div>
        )}
      </div>

      <div className="original-center">
        <small>02 / CONTROL</small>
        <svg viewBox="0 0 340 250" aria-label="Local AI control">
          <defs>
            <radialGradient id="core-tone">
              <stop stopColor="#32634e"/>
              <stop offset="1" stopColor="#10382b"/>
            </radialGradient>
          </defs>

          <path d="M0 125 H340"
            stroke="#b4c7bc" fill="none"/>

          <circle cx="170" cy="125" r="112"
            fill="none" stroke="#9aafa2"
            strokeDasharray="2 7"/>

          <g className="original-orbit"
            fill="none" stroke="#628c76" strokeWidth="1.2">
            {[0,45,90,135].map(angle=>
              <ellipse key={angle}
                cx="170" cy="125" rx="110" ry="43"
                transform={`rotate(${angle} 170 125)`}/>
            )}
            <circle cx="280" cy="125" r="4"
              fill="#47765c" stroke="none"/>
          </g>

          <circle cx="170" cy="125" r="55"
            fill="url(#core-tone)"/>

          <text x="170" y="121" textAnchor="middle"
            fill="white" fontSize="18" fontWeight="600">
            Qwen 3.5
          </text>
          <text x="170" y="141" textAnchor="middle"
            fill="white" fontSize="10" letterSpacing="2">
            LOCAL AI
          </text>
        </svg>

        <b aria-live="polite">{phase}</b>
        <span>FastAPI → AI plan → explicit approval</span>
      </div>

      <div className="original-engines">
        <small>03 / VERIFICATION</small>
        {engines.map(([id,name,detail])=>
          <button key={id} type="button"
            disabled={locked}
            aria-pressed={id===engine}
            className={id===engine?'chosen':''}
            onClick={()=>onSelect(id)}>
            <i/>
            <div>
              <b>{name}</b>
              <span>{detail}</span>
            </div>
          </button>
        )}
      </div>

      <div className="original-note">
        Conceptual architecture · application state shown,
        not live telemetry
      </div>
    </section>
  </>
}
