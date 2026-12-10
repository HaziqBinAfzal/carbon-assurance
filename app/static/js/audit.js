(() => {
    "use strict";

    const el = id => document.getElementById(id);

    const root = el("audit-workspace");

    if (!root) return;

    let role = null;
    let activePeriod = null;
    let selectedSnapshot = null;
    let generation = 0;
    let busy = false;

    async function request(path, options = {}) {
        const response = await fetch(path, {
            credentials: "same-origin",
            cache: "no-store",
            ...options
        });

        if (!response.ok) {
            const error = new Error(
                `Request failed (${response.status})`
            );

            error.status = response.status;

            throw error;
        }

        return response;
    }

    async function api(path, options = {}) {
        return (await request(path, options)).json();
    }

    function message(value, failed = false) {
        const target = el("audit-message");

        target.textContent = value;

        target.className = failed
            ? "audit-bad"
            : "audit-good";
    }

    function status(target, value, good) {
        target.textContent = value;

        target.className = good
            ? "audit-good"
            : "audit-bad";
    }

    function dataRow(parent, label, value) {
        const row = document.createElement("div");

        row.className = "audit-data-row";

        const name = document.createElement("span");
        name.textContent = label;

        const content = document.createElement("strong");
        content.textContent = String(value);

        row.append(name, content);

        parent.append(row);
    }

    function basePath(period = activePeriod) {
        return `/api/periods/${encodeURIComponent(period)}/evidence`;
    }

    function snapshotPath() {
        return `${basePath()}/${encodeURIComponent(selectedSnapshot)}`;
    }

    function clearDetails() {
        selectedSnapshot = null;

        el("audit-details").hidden = true;
        el("audit-download").hidden = true;
        el("audit-sign").hidden = true;

        for (const id of [
            "audit-activities",
            "audit-estimates",
            "audit-integrity"
        ]) {
            el(id).textContent = "--";
        }
    }

    function renderVerification(data) {
        const result = data.verification || {};

        status(
            el("audit-signature-status"),
            result.verified
                ? "Verified digital signature"
                : "Evidence verification failed",
            Boolean(result.verified)
        );

        const details = el("audit-signature-details");

        details.replaceChildren();

        dataRow(
            details,
            "SHA-256 content integrity",
            result.hash_valid ? "Valid" : "Invalid"
        );

        dataRow(
            details,
            "Ed25519 signature",
            result.signature_valid ? "Valid" : "Invalid"
        );

        dataRow(
            details,
            "Trusted key",
            result.trusted_key_valid ? "Matched" : "Untrusted"
        );

        const signature = data.package?.signature;

        if (signature) {
            dataRow(details, "Algorithm", signature.algorithm);
            dataRow(details, "Signed by", signature.signed_by);
            dataRow(details, "Signed at", signature.signed_at);
            dataRow(details, "Key fingerprint", signature.key_id);
        }

        const download = el("audit-download");

        download.hidden = !result.verified;

        if (result.verified) {
            download.href = `${snapshotPath()}/download`;
            download.download = `${selectedSnapshot}.json`;
        }

        el("audit-sign").hidden = true;
    }

    async function checkSignature(token) {
        const path = snapshotPath();

        try {
            const data = await api(`${path}/signed`);

            if (token !== generation) return;

            renderVerification(data);

        } catch (error) {
            if (token !== generation) return;

            el("audit-download").hidden = true;

            if (error.status === 404) {
                el("audit-signature-status").textContent =
                    "Evidence has not been signed.";

                el("audit-signature-details").replaceChildren();

                el("audit-sign").hidden =
                    role !== "sustainability";

            } else {
                status(
                    el("audit-signature-status"),
                    "Unable to verify signature",
                    false
                );
            }
        }
    }

    async function loadSnapshot(id) {
        const token = ++generation;

        clearDetails();

        if (!id) return;

        selectedSnapshot = id;

        try {
            const snapshot = await api(snapshotPath());

            if (token !== generation) return;

            const evidence = snapshot.evidence;
            const emissions = evidence.emissions;

            el("audit-details").hidden = false;

            el("audit-id").textContent = snapshot.id;

            el("audit-hash").textContent =
                snapshot.content_sha256;

            el("audit-created").textContent =
                snapshot.created_at;

            el("audit-activities").textContent =
                evidence.activity_records.length;

            el("audit-estimates").textContent =
                evidence.scope3_estimates.length;

            status(
                el("audit-integrity"),
                snapshot.hash_matches ? "Matched" : "Failed",
                snapshot.hash_matches
            );

            const totals = el("audit-emissions");

            totals.replaceChildren();

            for (const scope of [1, 2, 3]) {
                const missing =
                    emissions.missing_scopes.includes(scope);

                dataRow(
                    totals,
                    `Scope ${scope}`,
                    missing
                        ? "Missing evidence"
                        : `${Number(
                            emissions[`scope${scope}_tco2e`]
                          ).toFixed(3)} tCO2e`
                );
            }

            dataRow(
                totals,
                "Known gross total",
                `${Number(
                    emissions.known_total_tco2e
                ).toFixed(3)} tCO2e`
            );

            const coverage = el("audit-coverage");

            coverage.replaceChildren();

            dataRow(
                coverage,
                "Activity records",
                evidence.activity_records.length
            );

            dataRow(
                coverage,
                "IoT telemetry events",
                evidence.telemetry_events.length
            );

            dataRow(
                coverage,
                "ML freight estimates",
                evidence.scope3_estimates.length
            );

            dataRow(
                coverage,
                "Recorded findings",
                evidence.findings.length
            );

            for (const limitation of evidence.limitations || []) {
                const p = document.createElement("p");

                p.textContent = limitation;

                coverage.append(p);
            }

            await checkSignature(token);

        } catch (error) {
            if (token === generation) {
                message("Unable to load evidence snapshot.", true);
            }
        }
    }

    async function refresh(preferredId = null) {
        const period = el("period").value;

        const token = ++generation;

        activePeriod = period;

        clearDetails();

        const selector = el("audit-snapshot");

        selector.replaceChildren();

        el("audit-count").textContent = "--";

        if (!period) return;

        try {
            const records = await api(basePath(period));

            if (token !== generation) return;

            el("audit-status").textContent =
                "Evidence service connected";

            el("audit-count").textContent = records.length;

            if (!records.length) {
                message("No snapshots for this reporting period.");
                return;
            }

            for (const record of records) {
                const option = document.createElement("option");

                option.value = record.id;

                option.textContent =
                    `${record.created_at} | ${record.id.slice(0, 16)}...`;

                selector.append(option);
            }

            if (records.some(r => r.id === preferredId)) {
                selector.value = preferredId;
            }

            await loadSnapshot(selector.value);

        } catch (error) {
            if (token !== generation) return;

            el("audit-status").textContent = "Evidence unavailable";

            message("Cannot access evidence for this period.", true);
        }
    }

    async function capture() {
        if (busy || role === "auditor" || !activePeriod) return;

        busy = true;

        el("audit-capture").disabled = true;

        const period = activePeriod;

        try {
            const result = await api(basePath(period), {
                method: "POST"
            });

            if (activePeriod !== period) return;

            message(
                result.created
                    ? "Evidence snapshot successfully collected."
                    : "Existing identical snapshot reused."
            );

            await refresh(result.snapshot.id);

        } catch (error) {
            message("Evidence collection failed.", true);

        } finally {
            busy = false;
            el("audit-capture").disabled = false;
        }
    }

    async function sign() {
        if (
            busy ||
            role !== "sustainability" ||
            !selectedSnapshot
        ) return;

        busy = true;

        el("audit-sign").disabled = true;

        const token = generation;

        try {
            const result = await api(
                `${snapshotPath()}/sign`,
                {method: "POST"}
            );

            if (token !== generation) return;

            renderVerification(result);

            message("Evidence signed and verified successfully.");

        } catch (error) {
            message("Evidence signing failed.", true);

        } finally {
            busy = false;
            el("audit-sign").disabled = false;
        }
    }

    function canonical(value) {
        if (Array.isArray(value)) {
            return "[" + value.map(canonical).join(",") + "]";
        }

        if (value !== null && typeof value === "object") {
            return "{" + Object.keys(value).sort().map(
                key => JSON.stringify(key) + ":" + canonical(value[key])
            ).join(",") + "}";
        }

        return JSON.stringify(value);
    }

    function bytes(value) {
        return new TextEncoder().encode(value);
    }

    function hex(value) {
        return Array.from(new Uint8Array(value))
            .map(x => x.toString(16).padStart(2, "0"))
            .join("");
    }

    function decodeBase64(value) {
        return Uint8Array.from(
            atob(value),
            char => char.charCodeAt(0)
        );
    }

    async function verifyLocalFile() {
        const output = el("audit-file-result");

        const file = el("audit-file").files[0];

        if (!file) {
            status(output, "Select a signed JSON evidence file.", false);
            return;
        }

        if (file.size > 20 * 1024 * 1024) {
            status(output, "File exceeds the 20 MB limit.", false);
            return;
        }

        if (!crypto.subtle) {
            status(output, "Browser cryptography unavailable. Use the offline CLI verifier.", false);
            return;
        }

        el("audit-file-check").disabled = true;

        try {
            const packageData = JSON.parse(await file.text());

            const snapshot = packageData.snapshot;
            const metadata = packageData.signature;

            if (metadata.algorithm !== "Ed25519") {
                throw new Error("Unsupported signature algorithm");
            }

            if (snapshot.period_id !== snapshot.evidence.period.id) {
                throw new Error("Reporting period mismatch");
            }

            const pem = await (
                await request("/api/audit/public-key")
            ).text();

            const keyBytes = decodeBase64(
                pem.replace(/-----[^-]+-----/g, "")
                   .replace(/\s/g, "")
            );

            const publicKey = await crypto.subtle.importKey(
                "spki",
                keyBytes,
                {name: "Ed25519"},
                true,
                ["verify"]
            );

            const rawKey = await crypto.subtle.exportKey(
                "raw",
                publicKey
            );

            const fingerprint = hex(
                await crypto.subtle.digest("SHA-256", rawKey)
            );

            if (metadata.key_id !== fingerprint) {
                throw new Error("Untrusted signing key");
            }

            const digest = hex(
                await crypto.subtle.digest(
                    "SHA-256",
                    bytes(canonical(snapshot.evidence))
                )
            );

            if (digest !== snapshot.content_sha256) {
                throw new Error(
                    "Evidence hash mismatch or unsupported JSON canonicalization"
                );
            }

            const signedMessage = canonical({
                domain: "CARBON-ASSURANCE-EVIDENCE-V1",
                snapshot_id: snapshot.id,
                period_id: snapshot.period_id,
                content_sha256: snapshot.content_sha256,
                algorithm: metadata.algorithm,
                key_id: metadata.key_id,
                signed_by: metadata.signed_by,
                signed_at: metadata.signed_at
            });

            const valid = await crypto.subtle.verify(
                {name: "Ed25519"},
                publicKey,
                decodeBase64(metadata.signature),
                bytes(signedMessage)
            );

            if (!valid) {
                throw new Error("Digital signature invalid");
            }

            status(
                output,
                "VERIFIED: Evidence matches the trusted platform key.",
                true
            );

        } catch (error) {
            status(
                output,
                `Verification unsuccessful: ${error.message}. Use the offline CLI for confirmation.`,
                false
            );

        } finally {
            el("audit-file-check").disabled = false;
        }
    }

    async function initialize() {
        try {
            const session = await api("/api/auth/me");

            role = session.role || session.user?.role;

            if (![
                "sustainability",
                "verifier",
                "auditor"
            ].includes(role)) return;

            root.hidden = false;

            el("audit-role").textContent =
                role === "auditor"
                    ? "Read-only access to assigned reporting evidence."
                    : role === "verifier"
                        ? "Evidence collection and verification access."
                        : "Evidence collection, signing and export access.";

            el("audit-capture").hidden = role === "auditor";

            el("audit-refresh").addEventListener(
                "click", () => refresh()
            );

            el("audit-capture").addEventListener("click", capture);

            el("audit-sign").addEventListener("click", sign);

            el("audit-verify").addEventListener(
                "click",
                () => checkSignature(generation)
            );

            el("audit-file-check").addEventListener(
                "click",
                verifyLocalFile
            );

            el("audit-snapshot").addEventListener(
                "change",
                event => loadSnapshot(event.target.value)
            );

            el("period").addEventListener(
                "change", () => refresh()
            );

            const observer = new MutationObserver(() => {
                if (el("period").value !== activePeriod) {
                    refresh();
                }
            });

            observer.observe(el("period"), {
                childList: true,
                subtree: true
            });

            await refresh();

        } catch (error) {
            root.hidden = true;
        }
    }

    initialize();
})();
