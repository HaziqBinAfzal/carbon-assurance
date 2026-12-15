import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import './style.css';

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
            throw new Error('Sign in with an authorized auditor account.');

        if (response.status === 403)
            throw new Error('Access denied. An assigned auditor account is required.');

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
    return new Date(value).toLocaleString();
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

function App() {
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

    const base = `/api/auditor/periods/${encodeURIComponent(period)}/packages`;
    const detail = `${base}/${encodeURIComponent(selected)}`;

    useEffect(() => {
        let active = true;

        request<Period[]>('/api/auditor/periods')
            .then(rows => {
                if (active) setPeriods(rows);
            })
            .catch(e => {
                if (active) setError(e.message);
            });

        return () => { active = false; };
    }, []);

    useEffect(() => {
        let active = true;

        setPackages([]);
        setSelected('');
        setInspection(null);
        setRationale('');
        setMessage('');

        if (!period) return;

        request<Package[]>(base)
            .then(rows => {
                if (active) setPackages(rows);
            })
            .catch(e => {
                if (active) setError(e.message);
            });

        return () => { active = false; };
    }, [period, base]);

    useEffect(() => {
        let active = true;

        setInspection(null);
        setError('');

        if (!selected || !period) return;

        request<Inspection>(detail)
            .then(data => {
                if (active) setInspection(data);
            })
            .catch(e => {
                if (active) setError(e.message);
            });

        return () => { active = false; };
    }, [period, selected, detail, reload]);

    async function submit() {
        if (!inspection?.verification.verified || busy) return;

        if (rationale.trim().length < 20) {
            setError('Enter at least 20 characters explaining your decision.');
            return;
        }

        if (!window.confirm(
            'Record this review decision permanently against the selected evidence digest?'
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

    return <>
        <header>
            <a className="brand" href="/">VERIDIAN<span> / ASSURANCE</span></a>
            <nav>
                <a href="/">Workspace</a>
                <button onClick={() => window.location.reload()}>Refresh</button>
            </nav>
        </header>

        <main>
            <section className="hero">
                <span className="eyebrow">INDEPENDENT REVIEW ENVIRONMENT</span>
                <h1>Trust through evidence.</h1>
                <p>Inspect signed evidence, evaluate its integrity and record traceable human review decisions.</p>
            </section>

            <div className="metrics">
                <Metric label="Assigned periods"
                    value={periods.length}
                    detail="Authorized reporting scope"/>
                <Metric label="Signed packages"
                    value={packages.length}
                    detail="Selected reporting period"/>
                <Metric label="Review history"
                    value={inspection?.review_history.length ?? '—'}
                    detail="Selected evidence package"/>
                <Metric label="Evidence integrity"
                    value={inspection
                        ? inspection.verification.verified ? 'Verified' : 'Failed'
                        : 'Pending'}
                    detail="Cryptographic verification only"/>
            </div>

            {error && <div role="alert" className="notice error">{error}</div>}
            {message && <div role="status" className="notice success">{message}</div>}

            <section className="panel selectors">
                <label>Reporting period
                    <select disabled={busy} value={period}
                        onChange={e => {
                            setError('');
                            setPeriod(e.target.value);
                        }}>
                        <option value="">Select assigned period</option>
                        {periods.map(p =>
                            <option key={p.id} value={p.id}>
                                {p.id} · {p.start_date} — {p.end_date}
                            </option>
                        )}
                    </select>
                </label>

                <label>Signed evidence package
                    <select disabled={!period || busy}
                        value={selected}
                        onChange={e => {
                            setSelected(e.target.value);
                            setRationale('');
                            setMessage('');
                        }}>
                        <option value="">Select signed evidence</option>
                        {packages.map(p =>
                            <option key={p.id} value={p.id}>
                                {p.id.slice(0, 20)}… · {date(p.signed_at)}
                            </option>
                        )}
                    </select>
                </label>
            </section>

            {inspection ? <>
                <div className="columns">
                    <section className="panel">
                        <span className="eyebrow">01 / CRYPTOGRAPHIC TRUST</span>
                        <h2>Integrity verification</h2>

                        {Object.entries(inspection.verification).map(([name, valid]) =>
                            <div className="check" key={name}>
                                <span>{readable(name)}</span>
                                <b className={valid ? 'pass' : 'fail'}>
                                    {valid ? 'Verified' : 'Failed'}
                                </b>
                            </div>
                        )}

                        <h3>Evidence fingerprint</h3>
                        <code>{inspection.content_sha256}</code>

                        <h3>Signing identity</h3>
                        <code>{inspection.key_id}</code>

                        <p className="muted">Signed by {inspection.signed_by} · {date(inspection.signed_at)}</p>

                        <button className="primary"
                            disabled={!inspection.verification.verified}
                            onClick={download}>
                            Export integrity-checked evidence
                        </button>
                    </section>

                    <section className="panel">
                        <span className="eyebrow">02 / EVIDENCE COMPOSITION</span>
                        <h2>Collected records</h2>

                        {Object.entries(inspection.evidence_counts).map(([name, count]) =>
                            <div className="composition" key={name}>
                                <div>
                                    <span>{readable(name)}</span>
                                    <strong>{count.toLocaleString()}</strong>
                                </div>
                                <div className="track">
                                    <div style={{
                                        width: `${100 * count / Math.max(
                                            1, ...Object.values(inspection.evidence_counts)
                                        )}%`
                                    }}/>
                                </div>
                            </div>
                        )}

                        <h3>Recorded emissions</h3>
                        {Object.entries(inspection.emissions).map(([name, value]) =>
                            <div className="check" key={name}>
                                <span>{readable(name)}</span>
                                <b>{Array.isArray(value)
                                    ? value.join(', ') || 'None'
                                    : String(value ?? 'Unavailable')}</b>
                            </div>
                        )}
                    </section>
                </div>

                <div className="columns">
                    <section className="panel">
                        <span className="eyebrow">03 / HUMAN REVIEW</span>
                        <h2>Record a decision</h2>

                        <label>Review outcome
                            <select disabled={busy}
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

                    <section className="panel">
                        <span className="eyebrow">04 / AUDIT HISTORY</span>
                        <h2>Recorded decisions</h2>

                        {!inspection.review_history.length &&
                            <p className="muted">No review decisions recorded.</p>}

                        {inspection.review_history.map(review =>
                            <article className="history" key={review.id}>
                                <strong>{readable(review.decision)}</strong>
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
                <h2>Select an authorized evidence package.</h2>
                <p>Review controls become available after evidence retrieval and integrity inspection.</p>
            </section>}

            <footer>VERIDIAN · Developed by Haziq Shahzad</footer>
        </main>
    </>;
}

createRoot(document.getElementById('root')!).render(
    <React.StrictMode><App/></React.StrictMode>
);
