(() => {

    const byId = id => document.getElementById(id);

    let running = false;

    function node(tag, text, className) {

        const item = document.createElement(tag);

        if (text !== undefined) item.textContent = text;
        if (className) item.className = className;

        return item;
    }

    const fmt = value => Number(value).toFixed(4);

    function metric(label, value, description) {

        const card = node(
            "article", undefined, "telemetry-card"
        );

        card.append(
            node("span", label),
            node("strong", String(value)),
            node("small", description)
        );

        return card;
    }

    function clear() {

        for (const id of [
            "benchmark-metrics",
            "benchmark-chart",
            "benchmark-finding"
        ]) {
            byId(id).replaceChildren();
        }
    }

    function render(data) {

        clear();

        if (data.status !== "assessed") {

            byId("benchmark-status").textContent =
                data.reasons.join(" · ");

            return;
        }

        const a = data.assessment;

        byId("benchmark-metrics").append(
            metric(
                "Company intensity",
                fmt(a.company_intensity),
                a.unit
            ),
            metric(
                "Peer median",
                fmt(a.peer_median),
                `${a.peer_count} simulated peers`
            ),
            metric(
                "Intensity percentile",
                `${a.intensity_percentile.toFixed(1)}%`,
                "Higher percentile means higher intensity"
            ),
            metric(
                "Deviation from median",
                a.deviation_from_median_pct === null
                    ? "Unavailable"
                    : `${a.deviation_from_median_pct.toFixed(2)}%`,
                "Relative difference"
            )
        );

        const rows = [
            ["Peer lower quartile", a.peer_q1],
            ["Peer median", a.peer_median],
            ["Peer upper quartile", a.peer_q3],
            ["Apex Manufacturing", a.company_intensity],
        ];

        const maximum = Math.max(
            ...rows.map(row => Number(row[1])),
            0.001
        );

        const chart = byId("benchmark-chart");

        chart.append(node(
            "h3",
            "Comparative emissions intensity"
        ));

        for (const [label, value] of rows) {

            const line = node(
                "div", undefined, "benchmark-row"
            );

            const track = node(
                "div", undefined, "benchmark-track"
            );

            const bar = node(
                "div", undefined, "benchmark-bar"
            );

            bar.style.width =
                `${Number(value) / maximum * 100}%`;

            if (label === "Apex Manufacturing") {
                bar.classList.add("benchmark-company");
            }

            track.append(bar);

            line.append(
                node("span", label),
                track,
                node("strong", fmt(value))
            );

            chart.append(line);
        }

        if (data.finding) {

            const finding = node(
                "article", undefined, "finding"
            );

            finding.append(
                node(
                    "span",
                    data.finding.severity.toUpperCase() + " SEVERITY",
                    "eyebrow"
                ),
                node(
                    "h3",
                    a.classification.replaceAll("_", " ")
                ),
                node("p", data.finding.recommendation),
                node("p", "Human review required.")
            );

            byId("benchmark-finding").append(finding);

        } else {

            byId("benchmark-finding").append(node(
                "p",
                "Company intensity is at or below the simulated peer median."
            ));
        }

        const details = node("details");

        details.append(
            node("summary", "Inspect benchmark evidence"),
            node("p", `Dataset: ${data.dataset_version}`),
            node("p", `Evidence SHA-256: ${data.evidence_hash}`)
        );

        const evidence = node(
            "pre",
            JSON.stringify(data.evidence, null, 2)
        );

        evidence.style.whiteSpace = "pre-wrap";
        evidence.style.overflowWrap = "anywhere";

        details.append(evidence);

        byId("benchmark-finding").append(details);

        byId("benchmark-status").textContent =
            `Updated ${new Date().toLocaleTimeString()}`;
    }

    async function refresh() {

        const period = byId("period").value;

        if (!period || running) return;

        running = true;

        try {

            const response = await fetch(
                `/api/periods/${encodeURIComponent(period)}/benchmarks`,
                {
                    credentials: "same-origin",
                    cache: "no-store"
                }
            );

            if (byId("period").value !== period) return;

            if (response.status === 401) {

                window.location.replace("/login");

                return;
            }

            if (!response.ok) {

                throw new Error(
                    `HTTP ${response.status}`
                );
            }

            const data = await response.json();

            if (byId("period").value === period) {

                render(data);
            }

        } catch (error) {

            if (byId("period").value === period) {

                clear();

                byId("benchmark-status").textContent =
                    `Benchmark unavailable: ${error.message}`;
            }

        } finally {

            running = false;
        }
    }

    byId("period").addEventListener("change", () => {

        clear();

        byId("benchmark-status").textContent =
            "Loading benchmark";

        refresh();
    });

    refresh();

    setInterval(refresh, 15000);

})();
