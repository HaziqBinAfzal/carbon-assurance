(() => {

    const byId = id => document.getElementById(id);
    let running = false;

    function node(tag, text, className) {

        const item = document.createElement(tag);

        if (text !== undefined) item.textContent = text;
        if (className) item.className = className;

        return item;
    }

    const percent = value =>
        `${(Number(value) * 100).toFixed(2)}%`;

    async function refresh() {

        const period = byId("period").value;

        if (!period || running) return;

        running = true;

        try {

            const response = await fetch(
                `/api/periods/${encodeURIComponent(period)}/esg-assessments`,
                {
                    credentials: "same-origin",
                    cache: "no-store"
                }
            );

            if (response.status === 401) {
                window.location.replace("/login");
                return;
            }

            if (response.status === 403) {
                byId("esg-intelligence").hidden = true;
                byId("esg-results").replaceChildren();
                byId("esg-model-metrics").replaceChildren();
                return;
            }

            if (!response.ok) {
                throw new Error(`HTTP ${response.status}`);
            }

            const data = await response.json();

            if (byId("period").value !== period) return;

            byId("esg-intelligence").hidden = false;

            const results = byId("esg-results");
            results.replaceChildren();

            for (const assessment of data.assessments) {

                const result = assessment.result;

                const card = node(
                    "article", undefined, "finding"
                );

                card.append(
                    node(
                        "span",
                        result.classification.replaceAll("_", " ").toUpperCase(),
                        "eyebrow"
                    ),
                    node(
                        "h3",
                        assessment.evidence.claim.claim_text
                    ),
                    node(
                        "p",
                        result.risk_score === null
                            ? "Model abstained: additional evidence required."
                            : `Model class score: ${percent(result.risk_score)}`
                    )
                );

                if (result.inputs) {

                    const input = result.inputs;

                    card.append(
                        node("p",
                            `Claimed change: ${input.claimed_change_pct.toFixed(2)}%`
                        ),
                        node("p",
                            `Calculated change: ${input.actual_change_pct.toFixed(2)}%`
                        ),
                        node("p",
                            `Discrepancy: ${input.discrepancy_pp.toFixed(2)} percentage points`
                        ),
                        node("p",
                            `Numerical contradiction: ${result.numerical_contradiction ? "Yes" : "No"}`
                        )
                    );
                }

                card.append(
                    node("p", result.recommendation)
                );

                const details = node("details");

                details.append(
                    node("summary", "Inspect supporting evidence"),
                    node("p", `Model: ${assessment.model_id}`),
                    node("p", `Evidence SHA-256: ${assessment.evidence_hash}`),
                    node("pre",
                        JSON.stringify(
                            assessment.evidence, null, 2
                        )
                    )
                );

                details.lastChild.style.whiteSpace = "pre-wrap";
                details.lastChild.style.overflowWrap = "anywhere";

                card.append(details);
                results.append(card);
            }

            if (!data.assessments.length) {
                results.append(node(
                    "p",
                    "No ESG claim assessments recorded for this period."
                ));
            }

            const metrics = byId("esg-model-metrics");

            metrics.replaceChildren();

            for (const model of data.models) {

                const m = model.metrics;

                const box = node(
                    "article", undefined, "telemetry-card"
                );

                box.append(
                    node("h3", "Held-out synthetic evaluation"),
                    node("p", `Accuracy: ${percent(m.accuracy)}`),
                    node("p", `Precision: ${percent(m.precision)}`),
                    node("p", `Recall: ${percent(m.recall)}`),
                    node("p", `F1 score: ${percent(m.f1)}`),
                    node("p", `ROC-AUC: ${m.roc_auc.toFixed(4)}`),
                    node("small",
                        `${m.training_size} training / ${m.testing_size} test scenarios`
                    )
                );

                metrics.append(box);
            }

            byId("esg-status").textContent =
                `Updated ${new Date().toLocaleTimeString()}`;

        } catch (error) {

            if (byId("period").value === period) {
                byId("esg-status").textContent =
                    `Refresh failed: ${error.message}. Results may be outdated.`;
            }

        } finally {

            running = false;
        }
    }

    byId("period").addEventListener("change", () => {

        byId("esg-intelligence").hidden = true;
        byId("esg-results").replaceChildren();
        byId("esg-model-metrics").replaceChildren();

        refresh();
    });

    refresh();

    setInterval(refresh, 10000);

})();
