(() => {
    const byId = id => document.getElementById(id);

    let running = false;

    function node(tag, text, className) {

        const item = document.createElement(tag);

        if (text !== undefined) item.textContent = text;
        if (className) item.className = className;

        return item;
    }

    function metric(label, value) {

        const card = node(
            "article", undefined, "telemetry-card"
        );

        card.append(
            node("span", label),
            node("strong", String(value))
        );

        return card;
    }

    async function refresh() {

        const period = byId("period").value;

        if (!period || running) return;

        running = true;

        try {

            const response = await fetch(
                `/api/periods/${encodeURIComponent(period)}/anomalies`,
                {
                    credentials: "same-origin",
                    cache: "no-store"
                }
            );

            if (response.status === 401) {
                window.location.replace("/login");
                return;
            }

            if (!response.ok) {
                throw new Error(`HTTP ${response.status}`);
            }

            const data = await response.json();

            if (byId("period").value !== period) return;

            byId("anomaly-summary").replaceChildren(
                metric("Assessed readings", data.assessed_events),
                metric("Pending assessment", data.pending_assessment),
                metric("Open alerts", data.open_alerts)
            );

            const alerts = byId("anomaly-alerts");

            alerts.replaceChildren();

            for (const alert of data.alerts) {

                const card = node(
                    "article", undefined, "finding"
                );

                const evidence = alert.evidence;

                card.append(
                    node(
                        "span",
                        alert.severity.toUpperCase() + " SEVERITY",
                        "eyebrow danger"
                    ),
                    node(
                        "h3",
                        alert.category.replaceAll("_", " ")
                    ),
                    node(
                        "p",
                        `${evidence.meter_id} · ${evidence.event_timestamp}`
                    )
                );

                const details = node("details");

                details.append(
                    node("summary", "Inspect detection evidence")
                );

                if (evidence.discrepancies) {

                    for (const issue of evidence.discrepancies) {
                        details.append(node("p", issue));
                    }

                } else {

                    const result = evidence.detection;

                    details.append(
                        node("p", `Decision score: ${result.decision_score}`),
                        node("p", `Estimated power: ${result.estimated_power_kw} kW`),
                        node("p", `Nominal power: ${result.nominal_power_kw} kW`),
                        node("p", `Deviation: ${result.deviation_pct}%`)
                    );
                }

                details.append(
                    node("p", `Source event: ${alert.event_id}`),
                    node("p", `Payload SHA-256: ${evidence.payload_hash}`),
                    node("p", "Requires human investigation.")
                );

                card.append(details);

                alerts.append(card);
            }

            if (!data.alerts.length) {

                alerts.append(node(
                    "p",
                    data.assessed_events
                        ? "No recorded anomaly alerts."
                        : "No telemetry has been assessed for this period."
                ));
            }

            byId("anomaly-status").textContent =
                `Updated ${new Date().toLocaleTimeString()}`;

        } catch (error) {

            if (byId("period").value === period) {
                byId("anomaly-status").textContent =
                    `Refresh failed: ${error.message}. Data may be outdated.`;
            }

        } finally {

            running = false;
        }
    }

    byId("period").addEventListener("change", () => {

        byId("anomaly-summary").replaceChildren();
        byId("anomaly-alerts").replaceChildren();

        byId("anomaly-status").textContent =
            "Loading selected period";

        refresh();
    });

    refresh();

    setInterval(refresh, 10000);
})();
