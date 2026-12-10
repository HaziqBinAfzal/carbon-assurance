(() => {
    "use strict";

    const byId = id => document.getElementById(id);

    let busy = false;
    let selectedPeriod = null;

    const format = value =>
        Number(value).toLocaleString("en-US", {
            maximumFractionDigits: 4
        });

    function create(tag, text, className) {
        const node = document.createElement(tag);

        if (text !== undefined) node.textContent = text;
        if (className) node.className = className;

        return node;
    }

    function metric(label, value, description) {

        const card = create("article", undefined, "telemetry-card");

        card.append(
            create("span", label),
            create("strong", value),
            create("small", description)
        );

        return card;
    }

    function renderMeters(data) {

        const container = byId("telemetry-meters");

        container.replaceChildren();

        for (const meter of data.meters) {

            const card = create(
                "article", undefined, "telemetry-card"
            );

            const header = create(
                "div", undefined, "meter-heading"
            );

            header.append(
                create("span", meter.meter_id),
                create(
                    "span",
                    meter.activity_status === "recent"
                        ? "RECENT DATA"
                        : "STALE DATA",
                    `meter-state ${meter.activity_status}`
                )
            );

            card.append(
                header,
                create(
                    "strong",
                    `${format(meter.latest.quantity_kwh)} kWh`
                ),
                create(
                    "small",
                    `Latest ${meter.latest.interval_seconds}-second reading`
                ),
                create(
                    "small",
                    `Period consumption: ${format(
                        meter.consumption_kwh
                    )} kWh`
                ),
                create(
                    "small",
                    `Last reading: ${new Date(
                        meter.latest.event_timestamp
                    ).toLocaleString()}`
                ),
                create(
                    "small",
                    `${meter.readings} accepted events`
                )
            );

            container.append(card);
        }

        if (!data.meters.length) {

            container.append(create(
                "p",
                "No automated telemetry exists for this reporting period."
            ));
        }
    }

    function renderStatistics(data) {

        const container = byId("telemetry-statistics");

        container.replaceChildren();

        const stats = data.statistics;

        container.append(
            metric(
                "Accepted events",
                format(stats.events),
                "Persistent PostgreSQL records"
            ),
            metric(
                "Synchronized",
                format(stats.synchronized),
                "Successful InfluxDB deliveries"
            ),
            metric(
                "Pending delivery",
                format(stats.pending),
                "Persistent synchronization queue"
            )
        );

        if (data.rejections_last_24h !== null) {

            container.append(metric(
                "Rejected submissions",
                format(data.rejections_last_24h),
                "Platform-wide, last 24 hours; includes test events"
            ));
        }
    }

    const NS = "http://www.w3.org/2000/svg";

    function svgNode(tag, attributes) {

        const node = document.createElementNS(NS, tag);

        for (const [key, value] of Object.entries(attributes)) {
            node.setAttribute(key, String(value));
        }

        return node;
    }

    function renderCharts(data) {

        const container = byId("telemetry-charts");

        container.replaceChildren();

        for (const meter of data.meters) {

            const rows = data.series.filter(
                row => row.meter_id === meter.meter_id
            );

            if (!rows.length) continue;

            const panel = create(
                "div", undefined, "telemetry-chart"
            );

            panel.append(create(
                "h3",
                `${meter.meter_id} — recent consumption readings`
            ));

            const svg = svgNode("svg", {
                viewBox: "0 0 720 190",
                role: "img",
                "aria-label":
                    `Recent energy consumption for ${meter.meter_id}`
            });

            const values = rows.map(
                row => Number(row.quantity_kwh)
            );

            const times = rows.map(
                row => new Date(row.event_timestamp).getTime()
            );

            const minTime = Math.min(...times);
            const maxTime = Math.max(...times);
            const timeRange = Math.max(maxTime - minTime, 1);

            const maximum = Math.max(...values, 0.001);

            for (let i = 0; i <= 4; i++) {

                const y = 15 + i * 36;

                svg.append(svgNode("line", {
                    x1: 65,
                    y1: y,
                    x2: 705,
                    y2: y,
                    stroke: "#dce5df",
                    "stroke-width": 1
                }));

                const label = svgNode("text", {
                    x: 55,
                    y: y + 4,
                    "text-anchor": "end",
                    "font-size": 11,
                    fill: "#687971"
                });

                label.textContent = format(
                    maximum * (1 - i / 4)
                );

                svg.append(label);
            }

            const points = values.map((value, i) => [
                65 + ((times[i] - minTime) / timeRange) * 640,
                159 - value / maximum * 144
            ]);

            const color =
                meter.meter_id === "ELECTRICITY-001"
                    ? "#12664c"
                    : "#527a9b";

            svg.append(svgNode("polyline", {
                points: points.map(p => p.join(",")).join(" "),
                stroke: color,
                "stroke-width": 2.5,
                fill: "none",
                "stroke-linejoin": "round"
            }));

            for (const [x, y] of points) {

                svg.append(svgNode("circle", {
                    cx: x,
                    cy: y,
                    r: 3,
                    fill: color
                }));
            }

            panel.append(svg);

            panel.append(create(
                "p",
                `${rows.length} recent readings · ` +
                "Energy per interval (kWh) · Time ordered",
                "note"
            ));

            container.append(panel);
        }
    }

    async function refresh() {

        const period = byId("period").value;

        if (!period || busy) return;

        busy = true;

        try {

            const response = await fetch(
                `/api/periods/${encodeURIComponent(period)}/telemetry`,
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

            selectedPeriod = period;

            renderMeters(data);
            renderStatistics(data);
            renderCharts(data);

            byId("telemetry-refresh").textContent =
                `Updated ${new Date().toLocaleTimeString()}`;

            byId("telemetry-message").textContent =
                "Automatic refresh every five seconds.";

            if (data.meters.length) {

                const inventoryResponse = await fetch(
                    `/api/periods/${encodeURIComponent(period)}/inventory`,
                    {
                        credentials: "same-origin",
                        cache: "no-store"
                    }
                );

                if (inventoryResponse.status === 401) {

                    window.location.replace("/login");

                    return;
                }

                if (inventoryResponse.ok) {

                    const inventory = await inventoryResponse.json();

                    if (byId("period").value === period) {

                        for (const scope of [1, 2, 3]) {

                            const value = inventory[
                                `scope${scope}_tco2e`
                            ];

                            byId(`scope${scope}`).textContent =
                                value === null
                                    ? "Not collected"
                                    : `${format(value)} t`;
                        }

                        const total = inventory.known_total_tco2e;

                        byId("total").textContent =
                            total === null
                                ? "Not collected"
                                : `${format(total)} t`;
                    }
                }
            }

        } catch (error) {

            if (byId("period").value === period) {

                byId("telemetry-refresh").textContent =
                    "Refresh failed";

                byId("telemetry-message").textContent =
                    `Telemetry unavailable: ${error.message}. ` +
                    "Displayed readings may be outdated.";
            }

        } finally {
            busy = false;
        }
    }

    byId("period").addEventListener("change", () => {

        selectedPeriod = null;

        for (const id of [
            "telemetry-meters",
            "telemetry-statistics",
            "telemetry-charts"
        ]) {
            byId(id).replaceChildren();
        }

        byId("telemetry-refresh").textContent =
            "Loading selected period";

        refresh();
    });

    refresh();

    setInterval(refresh, 5000);

})();
