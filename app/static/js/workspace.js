const $ = id => document.getElementById(id);

const number = value =>
    value === null || value === undefined
        ? "Not collected"
        : Number(value).toLocaleString("en-US", {
            maximumFractionDigits: 2
        });

const tonnes = value =>
    value === null || value === undefined
        ? "Not collected"
        : `${number(value)} t`;

const percentage = value =>
    value === null || value === undefined
        ? "Unavailable"
        : `${Number(value) > 0 ? "+" : ""}${number(value)}%`;

let periods = [];
let generation = 0;
let identity = null;

async function api(path, options = {}) {
    const response = await fetch(path, {
        credentials: "same-origin",
        ...options
    });

    if (response.status === 401) {
        window.location.replace("/login");
        throw new Error("Authentication required");
    }
    if (!response.ok) {
        throw new Error(`${path}: HTTP ${response.status}`);
    }
    return response.json();
}

function element(tag, text, className) {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    if (className) node.className = className;
    return node;
}

function notify(text) {
    $("message").hidden = false;
    $("message").textContent = text;
}

function tableRows(target, rows) {
    const body = $(target);
    body.replaceChildren();

    for (const row of rows) {
        const tr = element("tr");
        for (const cell of row) {
            tr.append(element("td", cell));
        }
        body.append(tr);
    }
}

function renderInventory(data) {
    $("scope1").textContent = tonnes(data.scope1_tco2e);
    $("scope2").textContent = tonnes(data.scope2_tco2e);
    $("scope3").textContent = tonnes(data.scope3_tco2e);
    $("total").textContent = tonnes(data.known_total_tco2e);

    const coverage = $("coverage");
    coverage.replaceChildren();

    for (let scope = 1; scope <= 3; scope++) {
        const value = data[`scope${scope}_tco2e`];
        const row = element("div", undefined, "coverage-row");

        row.append(element("span", `Scope ${scope}`));
        row.append(element(
            "span",
            value === null ? "Missing records" : "Records available",
            value === null ? "missing" : "available"
        ));

        coverage.append(row);
    }

    tableRows("evidence-body", data.calculations.map(record => [
        record.id,
        record.meter_id,
        `Scope ${record.scope}`,
        `${number(record.quantity)} ${record.unit}`,
        record.version,
        tonnes(record.emissions_tco2e)
    ]));
}

function renderComparison(current, baseline, claims) {
    const container = $("comparison");
    container.replaceChildren();
    $("change-summary").replaceChildren();

    if (claims.some(c =>
        c.scope === 2 && c.baseline_accessible === false
    )) {
        container.append(element(
            "p",
            "Baseline comparison restricted by your assigned permissions."
        ));
        return;
    }

    if (!baseline ||
        baseline.scope2_tco2e === null ||
        current.scope2_tco2e === null ||
        Number(baseline.scope2_tco2e) <= 0) {
        container.append(element(
            "p", "A comparable baseline is not available."
        ));
        return;
    }

    const previous = Number(baseline.scope2_tco2e);
    const actual = Number(current.scope2_tco2e);

    const claim = claims.find(c =>
        c.scope === 2 &&
        c.baseline_period_id === baseline.period.id
    );

    const rows = [
        {
            label: `${baseline.period.id} baseline`,
            value: previous,
            color: "#84958b"
        }
    ];

    if (claim) {
        const implied = previous *
            (1 + Number(claim.claimed_change_pct) / 100);

        if (implied >= 0) {
            rows.push({
                label: "Claimed emissions",
                value: implied,
                color: "#329573"
            });
        }
    }

    rows.push({
        label: `${current.period.id} calculated`,
        value: actual,
        color: actual > previous ? "#b84a50" : "#12664c"
    });

    const max = Math.max(...rows.map(r => r.value), 1);

    for (const row of rows) {
        const wrapper = element("div", undefined, "bar-row");
        const label = element("div", undefined, "bar-label");

        label.append(element("span", row.label));
        label.append(element("strong", tonnes(row.value)));

        const track = element("div", undefined, "bar-track");
        const bar = element("div", undefined, "bar");

        bar.style.width = `${row.value / max * 100}%`;
        bar.style.backgroundColor = row.color;

        track.append(bar);
        wrapper.append(label, track);
        container.append(wrapper);
    }

    const change = (actual - previous) / previous * 100;

    $("change-summary").append(element(
        "div",
        `Calculated Scope 2 change: ${percentage(change)}`,
        "change"
    ));
}

function evidenceRecord(record, title) {
    const box = element("div", undefined, "evidence-record");

    box.append(element("strong", title));

    const lines = [
        `Record: ${record.id}`,
        `Meter: ${record.meter_id}`,
        `Activity: ${number(record.quantity)} ${record.unit}`,
        `Factor: ${number(record.kg_co2e_per_unit)} kgCO₂e/${record.unit}`,
        `Factor ID: ${record.factor_id}`,
        `Version: ${record.version}`,
        `Source: ${record.source}`,
        `Factor source: ${record.factor_source}`,
        `Calculation: ${record.formula}`,
        `Result: ${tonnes(record.emissions_tco2e)} CO₂e`
    ];

    for (const line of lines) {
        box.append(element("div", line));
    }

    return box;
}

function reviewPanel(finding) {
    const panel = element("details");
    panel.append(element("summary", "Investigation history"));

    const history = element("div", undefined, "review-history");
    panel.append(history);

    const endpoint =
        `/api/findings/${encodeURIComponent(finding.id)}/notes`;

    async function refresh() {
        const notes = await api(endpoint);
        history.replaceChildren();

        if (!notes.length) {
            history.append(element("p", "No investigation notes yet."));
        }

        for (const note of notes) {
            const item = element("div", undefined, "review-note");

            item.append(
                element(
                    "small",
                    `${note.actor_id} · ${new Date(note.created_at).toLocaleString()}`
                ),
                element("p", note.note)
            );

            history.append(item);
        }
    }

    panel.addEventListener("toggle", async () => {
        if (panel.open) {
            try {
                await refresh();
            } catch (error) {
                notify(error.message);
            }
        }
    });

    if (identity.role === "sustainability" &&
        finding.status === "open") {

        const input = element("textarea", undefined, "review-input");
        input.placeholder = "Record investigation observations...";
        input.maxLength = 2000;

        const save = element("button", "Save investigation note");

        save.addEventListener("click", async () => {
            if (input.value.trim().length < 10) {
                notify("Enter at least 10 characters.");
                return;
            }

            save.disabled = true;

            try {
                await api(endpoint, {
                    method: "POST",
                    headers: {"Content-Type": "application/json"},
                    body: JSON.stringify({note: input.value})
                });

                input.value = "";
                await refresh();
                notify("Investigation note saved.");

            } catch (error) {
                notify(error.message);
            } finally {
                save.disabled = false;
            }
        });

        panel.append(input, save);
    }

    return panel;
}


function renderFindings(findings) {
    const container = $("finding-list");
    container.replaceChildren();

    const open = findings.filter(f => f.status === "open");

    $("finding-count").textContent = `${open.length} open`;

    if (!findings.length) {
        container.append(element(
            "p",
            "No recorded findings for this period. " +
            "Run claim analysis to evaluate available claims."
        ));
        return;
    }

    for (const finding of findings) {
        const d = finding.details;
        const card = element("article", undefined, "finding");

        card.append(element(
            "span",
            `${finding.severity.toUpperCase()} SEVERITY · ${finding.status.toUpperCase()}`,
            "eyebrow danger"
        ));

        card.append(element("h3", finding.title));
        card.append(element("p", d.claim_text));

        const metrics = element(
            "div", undefined, "finding-metrics"
        );

        const values = [
            ["Claimed change", percentage(d.claimed_change_pct)],
            ["Calculated change", percentage(d.actual_change_pct)],
            ["Discrepancy", d.discrepancy_pp === null
                ? "Unavailable"
                : `${number(d.discrepancy_pp)} pp`]
        ];

        for (const [label, value] of values) {
            const box = element("div");
            box.append(
                element("span", label),
                element("strong", value)
            );
            metrics.append(box);
        }

        card.append(metrics);

        card.append(element(
            "p",
            "Next action: investigate the supporting records. " +
            "Independent assurance decisions remain a separate process."
        ));

        const details = element("details");
        details.append(element("summary", "Inspect underlying evidence"));

        for (const record of d.baseline_evidence || []) {
            details.append(evidenceRecord(record, "Baseline evidence"));
        }

        for (const record of d.current_evidence || []) {
            details.append(evidenceRecord(record, "Current evidence"));
        }

        details.append(element(
            "p",
            `Analysis method: ${d.method}. ` +
            `Finding ID: ${finding.id}`
        ));

        if (d.baseline_restricted) {
            details.append(element(
                "p",
                "Baseline evidence is restricted to authorized reporting periods."
            ));
        }

        card.append(details);

        if (["sustainability", "verifier"].includes(identity.role)) {
            card.append(reviewPanel(finding));
        }

        container.append(card);
    }
}

function renderReadiness(inventory, findings) {
    const open = findings.filter(f => f.status === "open").length;
    const blockers = [];

    if (inventory.missing_scopes.length) {
        blockers.push(
            `Missing Scope ${inventory.missing_scopes.join(", ")} records`
        );
    }

    if (open) blockers.push(`${open} unresolved finding(s)`);

    blockers.push("Independent assurance not completed");

    $("readiness-title").textContent = "Disclosure not ready";
    $("readiness-text").textContent = blockers.join(" · ");
}

async function loadPeriod(periodId) {
    const request = ++generation;

    $("analyze").disabled = true;

    try {
        const [inventory, evidence, findings] = await Promise.all([
            api(`/api/periods/${periodId}/inventory`),
            api(`/api/periods/${periodId}/evidence`),
            api(`/api/periods/${periodId}/findings`)
        ]);

        const previous = periods.filter(p =>
            p.company_id === inventory.period.company_id &&
            p.end_date < inventory.period.start_date
        ).at(-1);

        const claim = evidence.claims.find(c => c.scope === 2);
        const baselineId = claim
            ? (claim.baseline_accessible
                ? claim.baseline_period_id
                : null)
            : previous?.id;

        const baseline = baselineId
            ? await api(`/api/periods/${baselineId}/inventory`)
            : null;

        if (request !== generation) return;

        renderInventory(inventory);
        renderComparison(inventory, baseline, evidence.claims);
        renderFindings(findings);
        renderReadiness(inventory, findings);

    } catch (error) {
        if (request === generation) {
            notify(`Unable to load reporting data: ${error.message}`);
        }
        throw error;
    } finally {
        if (request === generation) {
            $("analyze").disabled = identity?.role !== "sustainability";
        }
    }
}

async function checkHealth() {
    try {
        const status = await api("/ready");
        const connected = status.database === "connected";
        $("system-status").textContent = connected
            ? "System operational"
            : "System unavailable";
        $("health-dot").className =
            `status-dot ${connected ? "online" : "offline"}`;
    } catch {
        $("system-status").textContent = "System unavailable";
        $("health-dot").className = "status-dot offline";
    }
}

async function initialize() {
    identity = await api("/api/auth/me");

    $("user-name").textContent = identity.display_name;
    $("user-role").textContent = identity.role;

    $("analyze").hidden =
        identity.role !== "sustainability";

    $("logout").addEventListener("click", async () => {
        try {
            await api("/api/auth/logout", {method: "POST"});
            window.location.replace("/login");
        } catch (error) {
            notify(`Sign out failed: ${error.message}`);
        }
    });

    checkHealth();
    setInterval(checkHealth, 15000);

    const [companies, allPeriods, factors] = await Promise.all([
        api("/api/companies"),
        api("/api/periods"),
        api("/api/factors")
    ]);

    periods = allPeriods;

    $("company").textContent =
        companies[0]?.name || "No company configured";

    tableRows("factor-body", factors.map(f => [
        f.id,
        f.activity_type,
        f.version,
        `${number(f.kg_co2e_per_unit)} / ${f.unit}`,
        f.source
    ]));

    for (const period of periods) {
        const option = element("option", period.id);
        option.value = period.id;
        $("period").append(option);
    }

    if (!periods.length) {
        notify("No reporting periods are available.");
        $("analyze").disabled = true;
        return;
    }

    $("period").value = periods.some(p => p.id === "2026-11")
        ? "2026-11"
        : periods.at(-1).id;

    $("period").addEventListener("change", async () => {
        $("message").hidden = true;
        try {
            await loadPeriod($("period").value);
        } catch {}
    });

    $("analyze").addEventListener("click", async () => {
        const periodId = $("period").value;

        $("analyze").disabled = true;
        $("period").disabled = true;
        $("analyze").textContent = "Analyzing...";

        try {
            const result = await api(
                `/api/periods/${periodId}/analyze`,
                {method: "POST"}
            );

            await loadPeriod(periodId);

            notify(
                `Analysis complete. ${result.results.length} claim(s) evaluated.`
            );

        } catch (error) {
            notify(`Analysis failed: ${error.message}`);
        } finally {
            $("analyze").disabled = identity?.role !== "sustainability";
            $("period").disabled = false;
            $("analyze").textContent = "Run claim analysis";
        }
    });

    await loadPeriod($("period").value);
}

initialize().catch(error => {
    notify(`Workspace initialization failed: ${error.message}`);
});
