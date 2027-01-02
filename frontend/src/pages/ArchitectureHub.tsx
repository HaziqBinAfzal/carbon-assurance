import { useState } from 'react'
import { Link } from 'react-router-dom'
import Architecture from './Architecture'
import type { Obj } from '../lib/workflow'
import {
  Heading,
  Panel,
  Tabs,
  Notice,
  useLive,
  QueryState,
  Details,
} from '../components/UI'
const flows = [
  {
    name: 'Evidence to ESG assessment',
    steps: [
      [
        'Register file',
        'Preserve the original bytes and SHA-256 digest.',
        '/evidence',
      ],
      [
        'Collect telemetry',
        'Record Scope 1 & 2 reference evidence.',
        '/evidence',
      ],
      [
        'Verify ledger anchor',
        'Confirm the stored evidence against Fabric.',
        '/evidence',
      ],
      [
        'Analyze disclosure',
        'Qwen extracts supported claims; deterministic comparison flags discrepancies.',
        '/esg',
      ],
      [
        'Review and export',
        'Review limitations and export actual results.',
        '/reports',
      ],
    ],
  },
  {
    name: 'Carbon credit lifecycle',
    steps: [
      ['Verification', 'Authorized verifier records the decision.', '/credits'],
      [
        'Issuance',
        'An enabled operator submits an issuance request.',
        '/credits',
      ],
      ['Transfer', 'Inspect ownership and transaction history.', '/credits'],
      ['Retirement', 'Retire a credit and inspect its lifecycle.', '/credits'],
    ],
  },
  {
    name: 'Regulatory reporting',
    steps: [
      ['Monitor', 'Check regulatory source history.', '/regulatory'],
      ['Collect', 'Select recorded telemetry evidence.', '/evidence'],
      ['Generate', 'Generate GHG Protocol or TCFD report.', '/reports'],
      ['Review', 'Record internal submission and export PDF.', '/reports'],
    ],
  },
]
export default function ArchitectureHub() {
  const identities = useLive<Obj>('/api/administration/identity-summary', 30000)
  const [tab, setTab] = useState('Live topology'),
    [flow, setFlow] = useState(0),
    [step, setStep] = useState(0)
  return (
    <div className="ca-workspace">
      <Heading
        title="Architecture & workflows"
        subtitle="Inspect the deployed system and explore end-to-end assurance processes."
      />
      <Tabs
        items={['Live topology', 'System diagrams', 'Workflows']}
        value={tab}
        onChange={setTab}
      />
      {tab === 'Live topology' ? (
        <>
          <Architecture />
          <Panel title="Identity and access controls">
            <QueryState query={identities} />
            {identities.data && <Details value={identities.data} />}
            <Notice>
              Role enforcement and session validation are performed by the
              backend. CI verification is recorded separately in the repository.
            </Notice>
          </Panel>
        </>
      ) : tab === 'System diagrams' ? (
        <Panel title="System design">
          <Notice>
            Design diagrams describe intended component relationships. See live
            topology for runtime observations.
          </Notice>
          <iframe
            title="Architecture design diagrams"
            src="/architecture.html"
            sandbox="allow-scripts"
            className="ca-architecture-frame"
          />
        </Panel>
      ) : (
        <div className="ca-grid split">
          <Panel title="Workflow library">
            {flows.map((f, i) => (
              <button
                className={'ca-record ' + (flow === i ? 'selected' : '')}
                key={f.name}
                onClick={() => {
                  setFlow(i)
                  setStep(0)
                }}
              >
                {f.name}
              </button>
            ))}
          </Panel>
          <Panel title={flows[flow].name}>
            <div className="ca-workflow">
              {flows[flow].steps.map(([s], i) => (
                <button
                  className={i === step ? 'selected' : ''}
                  key={s}
                  onClick={() => setStep(i)}
                >
                  {s}
                </button>
              ))}
            </div>
            <h2>{flows[flow].steps[step][0]}</h2>
            <p>{flows[flow].steps[step][1]}</p>
            <div className="ca-actions">
              <button
                disabled={step === 0}
                onClick={() => setStep((s) => s - 1)}
              >
                Previous
              </button>
              <Link className="ca-button" to={flows[flow].steps[step][2]}>
                Open workspace →
              </Link>
              <button
                disabled={step === flows[flow].steps.length - 1}
                onClick={() => setStep((s) => s + 1)}
              >
                Next
              </button>
            </div>
            <Notice>
              Workflow guide only; clicking a step does not mark a backend
              operation complete.
            </Notice>
          </Panel>
        </div>
      )}
    </div>
  )
}
