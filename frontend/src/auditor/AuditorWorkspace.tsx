import { useEffect, useState } from 'react';
import './style.css';
import ReadableEvidence from '../components/workspace/ReadableEvidence';

type Period = {
    id: string;
    company_id: string;
    start_date: string;
    end_date: string;
    status: string;
};

type Package = {
    id: string;
    content_sha256: string;
    key_id: string;
    signed_at: string;
};

type Review = {
    id: number;
    reviewer_id: string;
    review_kind?: string;
    decision: string;
    rationale: string;
    created_at: string;
};

type Inspection = {
    snapshot_id: string;
    period_id: string;
    content_sha256: string;
    signed_by: string;
    signed_at: string;
    key_id: string;
    verification: {
        hash_valid: boolean;
        signature_valid: boolean;
        trusted_key_valid: boolean;
        verified: boolean;
    };
    emissions: Record<string, unknown>;
    evidence_counts: Record<string, number>;
    limitations: string[];
    review_history: Review[];
};

async function request<T>(
    path: string,
    options?: RequestInit
): Promise<T> {
    const response = await fetch(path, {
        ...options,
        credentials: 'same-origin',
        cache: 'no-store',
        headers: {
            'Content-Type': 'application/json',
            ...options?.headers,
        },
    });

    if (!response.ok) {
        const body = await response.json().catch(() => ({}));

        if (response.status === 401)
            throw new Error('Your session has expired. Sign in again.');

        if (response.status === 403)
            throw new Error('Access denied for this evidence or operation.');

        throw new Error(
            typeof body.detail === 'string'
                ? body.detail
                : `Request failed (${response.status})`
        );
    }

    return response.json();
}

function readable(value: string) {
    return value.replaceAll('_', ' ').toLowerCase();
}

function date(value: string) {
    const parsed = new Date(value);
    return Number.isNaN(parsed.getTime()) ? value : parsed.toLocaleString();
}

function Metric({
    label, value, detail
}: {
    label: string;
    value: string | number;
    detail: string;
}) {
    return <article className="metric">
        <span>{label}</span>
        <strong>{value}</strong>
        <small>{detail}</small>
    </article>;
}

export default function AuditorWorkspace({
    canRecordDecision = true,
    reviewKind = "EXTERNAL_AUDITOR"
}: {
    canRecordDecision?: boolean;
    reviewKind?: "EXTERNAL_AUDITOR" | "INTERNAL_REVIEW";
}) {
    const [periods, setPeriods] = useState<Period[]>([]);
    const [packages, setPackages] = useState<Package[]>([]);
    const [period, setPeriod] = useState('');
    const [selected, setSelected] = useState('');
    const [inspection, setInspection] = useState<Inspection | null>(null);
    const [decision, setDecision] = useState('REVIEWED');
    const [rationale, setRationale] = useState('');
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState('');
    const [message, setMessage] = useState('');
    const [reload, setReload] = useState(0);
    const [periodLoading,setPeriodLoading] = useState(true);
    const [packageLoading,setPackageLoading] = useState(false);
    const [inspectionLoading,setInspectionLoading] = useState(false);
    const [periodReload,setPeriodReload] = useState(0);
    const [packageReload,setPackageReload] = useState(0);

    const base = `/api/auditor/periods/${encodeURIComponent(period)}/packages`;
    const detail = `${base}/${encodeURIComponent(selected)}`;

    useEffect(() => {
        let active = true;

        setPeriodLoading(true);
        setError('');
        request<Period[]>('/api/auditor/periods')
            .then(rows => {
                if (active) setPeriods(rows);
            })
            .catch(e => {
                if (active) {setPeriods([]);setPeriod('');setError(e.message);}
            }).finally(()=>{if(active)setPeriodLoading(false);});

        return () => { active = false; };
    }, [periodReload]);

    useEffect(() => {
        let active = true;

        setPackages([]);
        setSelected('');
        setInspection(null);
        setRationale('');
        setMessage('');

        if (!period) {setPackageLoading(false);return;}
        setPackageLoading(true);
        setError('');
        request<Package[]>(base)
            .then(rows => {
                if (active) setPackages(rows);
            })
            .catch(e => {
                if (active) setError(e.message);
            }).finally(()=>{if(active)setPackageLoading(false);});

        return () => { active = false; };
    }, [period, base, packageReload]);

    useEffect(() => {
        let active = true;

        setInspection(null);

        if (!selected || !period) {setInspectionLoading(false);return;}
        setInspectionLoading(true);
        setError('');

        request<Inspection>(detail)
            .then(data => {
                if (active) setInspection(data);
            })
            .catch(e => {
                if (active) setError(e.message);
            }).finally(()=>{if(active)setInspectionLoading(false);});

        return () => { active = false; };
    }, [period, selected, detail, reload]);

    async function submit() {
        if (!canRecordDecision || !inspection?.verification.verified || busy) return;

        if (rationale.trim().length < 20) {
            setError('Enter at least 20 characters explaining your decision.');
            return;
        }

        if (!window.confirm(
            'Record this review permanently against the selected evidence digest?'
        )) return;

        setBusy(true);
        setError('');
        setMessage('');

        try {
            await request(`${detail}/decisions`, {
                method: 'POST',
                body: JSON.stringify({
                    decision,
                    rationale: rationale.trim(),
                    evidence_sha256: inspection.content_sha256,
                }),
            });

            setRationale('');
            setMessage('Review decision recorded.');
            setReload(value => value + 1);
        } catch (e) {
            setError(e instanceof Error ? e.message : 'Review failed');
        } finally {
            setBusy(false);
        }
    }

    async function download() {
        if (!inspection?.verification.verified) return;

        try {
            const response = await fetch(
                `/api/periods/${encodeURIComponent(period)}/evidence/${encodeURIComponent(selected)}/download`,
                { credentials: 'same-origin', cache: 'no-store' }
            );

            if (!response.ok)
                throw new Error(`Evidence export rejected (${response.status})`);

            const url = URL.createObjectURL(await response.blob());
            const anchor = document.createElement('a');
            anchor.href = url;
            anchor.download = `${selected}.json`;
            anchor.click();
            setTimeout(() => URL.revokeObjectURL(url), 1000);
        } catch (e) {
            setError(e instanceof Error ? e.message : 'Export failed');
        }
    }

    return <section className="veridian-auditor">
        <div className="auditor-content">
            <section className="hero">
                <h1>Evidence review</h1>
                <p>Select a reporting period and evidence package. Check its integrity, then record your review if authorized.</p>
            </section>

            <div className="metrics">
                <Metric label="Reporting periods"
                    value={periodLoading ? "…" : periods.length}
                    detail="Authorized reporting scope"/>
                <Metric label="Signed packages"
                    value={!period ? "—" : packageLoading ? "…" : packages.length}
                    detail="Selected reporting period"/>
                <Metric label="Review history"
                    value={inspection?.review_history.length ?? '—'}
                    detail="Selected evidence package"/>
                <Metric label="Evidence integrity"
                    value={inspection
                        ? inspection.verification.verified
                            ? 'Verified'
                            : !inspection.verification.trusted_key_valid
                                ? 'Untrusted signing key'
                                : 'Not verified'
                        : inspectionLoading ? 'Checking' : 'Not checked'}
                    detail="Cryptographic verification only"/>
            </div>

            {error && <div role="alert" className="notice error">{error}</div>}
            {message && <div role="status" className="notice success">{message}</div>}

            <section className="panel selectors">
                <label>Reporting period
                    <select aria-label="Reporting period" disabled={busy||periodLoading} value={period}
                        onChange={e => {
                            setError('');
                            setInspection(null);setPackages([]);setSelected('');
                            setPackageLoading(!!e.target.value);
                            setPeriod(e.target.value);
                        }}>
                        <option value="">{periodLoading?"Loading periods…":"Select reporting period"}</option>
                        {periods.map(p =>
                            <option key={p.id} value={p.id}>
                                {p.id} · {p.start_date} — {p.end_date}
                            </option>
                        )}
                    </select>
                </label>

                <label>Signed evidence package
                    <select aria-label="Signed evidence package" disabled={!period || busy || packageLoading}
                        value={selected}
                        onChange={e => {
                            setInspection(null);setError('');
                            setInspectionLoading(!!e.target.value);
                            setSelected(e.target.value);
                            setRationale('');
                            setMessage('');
                        }}>
                        <option value="">{packageLoading?"Loading packages…":"Select signed evidence"}</option>
                        {packages.map(p =>
                            <option key={p.id} value={p.id}>
                                {p.id.slice(0, 20)}… · {date(p.signed_at)}
                            </option>
                        )}
                    </select>
                </label>
                <div className="audit-selection-actions">
                    <button disabled={busy||periodLoading} onClick={()=>{setPeriod('');setPackages([]);setSelected('');setInspection(null);setPeriodReload(v=>v+1)}}>Refresh reporting periods</button>
                    <button disabled={!period||busy||packageLoading} onClick={()=>{setSelected('');setInspection(null);setPackageReload(v=>v+1)}}>Refresh packages</button>
                </div>
            </section>

            {inspection ? <>
                <div className="columns">
                    <section className="panel">
                        <h2>Evidence integrity</h2>

                        {Object.entries(inspection.verification).filter(([, value]) => typeof value === 'boolean').map(([name, valid]) =>
                            <div className="check" key={name}>
                                <span>{({hash_valid:"Evidence fingerprint matches",signature_valid:"Digital signature",trusted_key_valid:"Trusted signing identity",verified:"Overall integrity"} as Record<string,string>)[name] || readable(name)}</span>
                                <b className={valid ? 'pass' : 'fail'}>
                                    {name === 'signature_valid'
                                        && !inspection.verification.trusted_key_valid
                                        ? 'Not verified'
                                        : name === 'trusted_key_valid' && !valid
                                            ? 'Untrusted'
                                            : valid ? 'Verified' : 'Failed'}
                                </b>
                            </div>
                        )}


                        {!inspection.verification.trusted_key_valid && (
                            <div className="notice error" role="status">
                                This package was signed by an identity that
                                is not currently trusted. Its evidence
                                fingerprint can still be checked, but the
                                digital signature cannot be accepted until
                                the original public key and its provenance
                                are established. Review approval and
                                integrity-checked export remain unavailable.
                            </div>
                        )}

                        <details className="report-detail">
                            <summary>Fingerprint and signing identity</summary>
                            <h3>Evidence fingerprint</h3>
                            <code>{inspection.content_sha256}</code>
                            <h3>Signing identity</h3>
                            <code>{inspection.key_id}</code>
                            <p className="muted">Signed by {inspection.signed_by} · {date(inspection.signed_at)}</p>
                        </details>

                        <button className="primary"
                            disabled={!inspection.verification.verified}
                            onClick={download}>
                            Export integrity-checked evidence
                        </button>
                    </section>

                    <section className="panel">
                        <h2>Review scope</h2>

                        <h3>Reporting period</h3>
                        <code>{inspection.period_id}</code>

                        <h3>Evidence package</h3>
                        <code>{inspection.snapshot_id}</code>

                        <h3>Included evidence</h3>
                        {Object.entries(inspection.evidence_counts).map(([name, count]) =>
                            <div className="check" key={name}>
                                <span>{readable(name)}</span>
                                <b>{count.toLocaleString()}</b>
                            </div>
                        )}

                        <details className="report-detail">
                            <summary>Recorded emissions summary</summary>
                            <ReadableEvidence value={inspection.emissions}/>
                        </details>
                        <p className="muted">
                            Download the integrity-checked package to examine
                            the underlying emissions records and supporting evidence.
                        </p>
                    </section>
                </div>

                <div className="columns">
                    {canRecordDecision ? (
                    <section className="panel">
                        <h2>{reviewKind === "INTERNAL_REVIEW"
                            ? "Record internal review"
                            : "Record auditor decision"}</h2>
                        {reviewKind === "INTERNAL_REVIEW" &&
                            <p className="muted">
                                Internal review is not independent
                                third-party assurance.
                            </p>}

                        <label>Review outcome
                            <select aria-label="Review outcome" disabled={busy}
                                value={decision}
                                onChange={e => setDecision(e.target.value)}>
                                <option value="REVIEWED">Reviewed</option>
                                <option value="CORRECTIONS_REQUIRED">Corrections required</option>
                                <option value="INSUFFICIENT_EVIDENCE">Insufficient evidence</option>
                            </select>
                        </label>

                        <label>Review rationale
                            <textarea rows={6}
                                maxLength={4000}
                                disabled={busy}
                                value={rationale}
                                onChange={e => setRationale(e.target.value)}
                                placeholder="Document the evidence examined, limitations and required corrective actions."/>
                        </label>

                        <p className="muted">{rationale.length}/4000 characters</p>

                        <button className="primary"
                            disabled={busy ||
                                !inspection.verification.verified ||
                                rationale.trim().length < 20}
                            onClick={submit}>
                            {busy ? 'Recording…' : 'Record review decision'}
                        </button>
                    </section>
                    ) : (
                    <section className="panel">
                        <span className="eyebrow">
                            INTERNAL EVIDENCE REVIEW
                        </span>
                        <h2>Evidence review</h2>
                        <p>
                            Inspect the signed evidence, validate its
                            cryptographic integrity and download the
                            supporting records.
                        </p>
                        <p className="muted">
                            Independent reviewer decisions remain
                            separately authorized.
                        </p>
                        <button className="primary"
                            disabled={!inspection.verification.verified}
                            onClick={download}>
                            Download supporting evidence
                        </button>
                    </section>
                    )}

                    <section className="panel">
                        <h2>Recorded decisions</h2>

                        {!inspection.review_history.length &&
                            <p className="muted">No review decisions recorded.</p>}

                        {inspection.review_history.map(review =>
                            <article className="history" key={review.id}>
                                <strong>{readable(review.decision)}</strong>
                                <p className="muted">
                                    {review.review_kind?readable(review.review_kind):"Review type not recorded"}
                                </p>
                                <p>{review.rationale}</p>
                                <small>{review.reviewer_id} · {date(review.created_at)}</small>
                            </article>
                        )}
                    </section>
                </div>

                <section className="panel boundary">
                    <span className="eyebrow">ASSURANCE BOUNDARY</span>
                    <h2>Integrity is not certification.</h2>
                    <p>Cryptographic verification does not establish original source authenticity, legal compliance or formal independent assurance.</p>
                    {inspection.limitations.map((item, i) =>
                        <p className="muted" key={i}>{item}</p>
                    )}
                </section>
            </> : <section className="panel empty">
                <span className="eyebrow">EVIDENCE REVIEW</span>
                <h2>{inspectionLoading?'Checking evidence integrity…':periodLoading?'Retrieving authorized periods…':packageLoading?'Retrieving signed packages…':!period&&!periods.length?'No reporting periods available':period&&!packages.length?'No signed packages in this period':'Select an authorized evidence package'}</h2>
                <p>Review controls become available after evidence retrieval and integrity inspection.</p>
                {selected&&error&&!inspectionLoading&&<button onClick={()=>setReload(v=>v+1)}>Retry evidence inspection</button>}
            </section>}

        </div>
    </section>;
}
