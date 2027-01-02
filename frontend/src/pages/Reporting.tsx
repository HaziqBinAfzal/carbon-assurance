import { useState } from 'react'

import { Preview } from './Evidence'
import { Download, FileText } from 'lucide-react'
import {
  Heading,
  Panel,
  Notice,
  Details,
  Records,
  QueryState,
  useLive,
  human,
  display,
} from '../components/UI'
import { api } from '../lib/api'
import { post, message } from '../lib/workflow'
import type { Obj, Evidence } from '../lib/workflow'
async function makePdf(title: string, record: Obj) {
  const { jsPDF } = await import('jspdf')
  const pdf = new jsPDF()
  let y = 28
  const safe = (s: string) =>
    s.replaceAll('₂', '2').replaceAll('—', '-').replaceAll('→', '>')
  function line(s: string, depth = 0, bold = false) {
    pdf.setFont('helvetica', bold ? 'bold' : 'normal')
    pdf.setFontSize(bold ? 11 : 9)
    pdf.setTextColor(29, 54, 40)
    const x = 15 + Math.min(depth, 5) * 4
    for (const l of pdf.splitTextToSize(safe(s), 195 - x)) {
      if (y > 278) {
        pdf.addPage()
        y = 20
      }
      pdf.text(l, x, y)
      y += 5
    }
  }
  function walk(v: unknown, depth = 0) {
    if (Array.isArray(v)) {
      v.forEach((a, i) => {
        line('Entry ' + (i + 1), depth, true)
        walk(a, depth + 1)
      })
      if (!v.length) line('No entries', depth)
    } else if (v && typeof v === 'object') {
      Object.entries(v).forEach(([k, a]) => {
        if (a && typeof a === 'object') {
          line(human(k), depth, true)
          walk(a, depth + 1)
        } else line(human(k) + ': ' + display(a), depth)
      })
    } else line(display(v), depth)
  }
  pdf.setFontSize(18)
  pdf.setTextColor(15, 80, 48)
  pdf.text('CARBON ASSURANCE', 15, 18)
  line(title, 0, true)
  line('Exported ' + new Date().toISOString())
  line('Backend record export. Not an external assurance opinion.')
  y += 4
  walk(record)
  const count = pdf.getNumberOfPages()
  for (let i = 1; i <= count; i++) {
    pdf.setPage(i)
    pdf.setFontSize(8)
    pdf.text('Carbon Assurance | ' + i + ' / ' + count, 15, 290)
  }
  return pdf
}
export default function Reporting() {
  const reports = useLive<Obj[]>('/api/regulatory/reports'),
    evidence = useLive<Evidence[]>('/api/audit/evidence'),
    submissions = useLive<Obj[]>('/api/regulatory/submissions')
  const [pdfBytes, setPdfBytes] = useState<Uint8Array | null>(null)
  const [framework, setFramework] = useState('GHG_PROTOCOL'),
    [id, setId] = useState(''),
    [selected, setSelected] = useState<Obj | null>(null),
    [title, setTitle] = useState(''),
    [error, setError] = useState(''),
    [busy, setBusy] = useState(false),
    [destination, setDestination] = useState(''),
    [reportId, setReportId] = useState(''),
    [kind, setKind] = useState('ESG analysis'),
    [recordId, setRecordId] = useState('')
  const history = useLive<unknown>(
    '/api/regulatory/reports/' + reportId + '/history',
    0,
    !!reportId,
  )
  async function run(fn: () => Promise<void>) {
    setError('')
    setBusy(true)
    try {
      await fn()
    } catch (e) {
      setError(message(e))
    } finally {
      setBusy(false)
    }
  }
  async function open(id: string) {
    setSelected(null)
    setPdfBytes(null)
    setReportId('')
    const r = await api<Obj>('/api/regulatory/reports/' + id)
    setTitle(String(r.framework))
    setSelected(r)
    setReportId(id)
  }
  return (
    <div className="ca-workspace">
      <Heading
        title="Reporting studio"
        subtitle="Generate and export verifiable sustainability records."
        action={
          <button
            className="ca-primary"
            disabled={!selected || busy}
            onClick={() =>
              selected &&
              void run(async () => {
                const pdf = await makePdf(title, selected)
                pdf.save(
                  'carbon-assurance-' +
                    title.toLowerCase().replace(/[^a-z0-9]+/g, '-') +
                    '.pdf',
                )
              })
            }
          >
            <Download size={17} /> Download PDF
          </button>
        }
      />
      {error && <Notice error>{error}</Notice>}
      <div className="ca-grid two">
        <Panel title="Generate sustainability report">
          <div className="ca-actions">
            {['GHG_PROTOCOL', 'TCFD'].map((f) => (
              <button
                className={f === framework ? 'selected' : ''}
                key={f}
                onClick={() => setFramework(f)}
              >
                <FileText size={17} />
                {f.replace('_', ' ')}
              </button>
            ))}
          </div>
          <QueryState query={evidence} />
          <label>
            Recorded telemetry evidence
            <select value={id} onChange={(e) => setId(e.target.value)}>
              <option value="">Select reference</option>
              {evidence.data
                ?.filter((e) => e.source === 'influxdb_collection')
                .map((e) => (
                  <option key={e.id} value={e.id}>
                    {e.title}
                  </option>
                ))}
            </select>
          </label>
          <button
            className="ca-primary"
            disabled={busy || !id}
            onClick={() =>
              void run(async () => {
                const r = await post<Obj>('/api/regulatory/reports', {
                  framework,
                  evidence_id: id,
                })
                await open(String(r.id))
                await reports.refetch()
              })
            }
          >
            Generate report
          </button>
        </Panel>
        <Panel title="Additional record exports">
          <label>
            Record type
            <select
              value={kind}
              onChange={(e) => {
                setKind(e.target.value)
                setRecordId('')
              }}
            >
              {[
                'ESG analysis',
                'Evidence verification',
                'Credit history',
                'Regulatory sources',
              ].map((s) => (
                <option key={s}>{s}</option>
              ))}
            </select>
          </label>
          {kind !== 'Regulatory sources' && (
            <label>
              Record identifier
              <input
                value={recordId}
                onChange={(e) => setRecordId(e.target.value)}
              />
            </label>
          )}
          <button
            disabled={
              busy || (kind !== 'Regulatory sources' && !recordId.trim())
            }
            onClick={() =>
              void run(async () => {
                setSelected(null)
                setPdfBytes(null)
                setReportId('')
                const x = encodeURIComponent(recordId.trim())
                const r =
                  kind === 'ESG analysis'
                    ? await api<Obj>('/api/intelligence/analyses/' + x)
                    : kind === 'Evidence verification'
                      ? await post<Obj>('/api/audit/evidence/' + x + '/verify')
                      : kind === 'Credit history'
                        ? await api<Obj>(
                            '/api/blockchain/credits/' + x + '/history',
                          )
                        : {
                            sources: await api<Obj[]>(
                              '/api/regulatory/sources',
                            ),
                          }
                setTitle(kind)
                setSelected(r)
              })
            }
          >
            Prepare export
          </button>
          <p className="ca-small">
            These are client-side exports of backend records, not newly
            persisted regulatory reports.
          </p>
        </Panel>
      </div>
      <div className="ca-grid split">
        <Panel title="Saved reports">
          <QueryState query={reports} empty={!reports.data?.length} />
          <Records
            rows={reports.data ?? []}
            fields={['framework', 'generated_at', 'id']}
            onPick={(r) => void run(() => open(String(r.id)))}
          />
        </Panel>
        <Panel title="Report preview">
          {selected ? (
            <div className="ca-paper">
              <h2>{title.replaceAll('_', ' ')}</h2>
              <p>Carbon Assurance · Backend record preview</p>
              <button
                disabled={busy}
                onClick={() =>
                  void run(async () =>
                    setPdfBytes(
                      new Uint8Array(
                        (await makePdf(title, selected)).output('arraybuffer'),
                      ),
                    ),
                  )
                }
              >
                Preview PDF pages
              </button>
              {pdfBytes && <Preview bytes={pdfBytes} />}
              <Details value={selected} />
              {reportId && (
                <>
                  <h3>Internal review</h3>
                  <label>
                    Review destination
                    <input
                      maxLength={100}
                      value={destination}
                      onChange={(e) => setDestination(e.target.value)}
                    />
                  </label>
                  <button
                    disabled={busy || !destination.trim()}
                    onClick={() => {
                      if (confirm('Record internal review submission?'))
                        void run(async () => {
                          const r = await post<Obj>(
                            '/api/regulatory/reports/' + reportId + '/submit',
                            { destination },
                          )
                          setSelected((s) => ({ ...s, submission: r }))
                          await submissions.refetch()
                          await history.refetch()
                        })
                    }}
                  >
                    Record internal submission
                  </button>
                  <p className="ca-small">
                    Does not submit to external regulators.
                  </p>
                  <h3>Report history</h3>
                  <QueryState query={history} />
                  {history.data !== undefined && (
                    <Details value={history.data} />
                  )}
                </>
              )}
            </div>
          ) : (
            <Notice>Generate a report or select a saved record.</Notice>
          )}
        </Panel>
      </div>
      <Panel title="Submission history">
        <QueryState query={submissions} />
        <Records
          rows={submissions.data ?? []}
          fields={['report_id', 'destination', 'status', 'submitted_at']}
        />
      </Panel>
    </div>
  )
}
