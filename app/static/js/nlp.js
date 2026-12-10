(() => {

    const $ = id => document.getElementById(id);

    let generation = 0;
    let submitting = false;

    function node(tag, text) {
        const element = document.createElement(tag);
        if (text !== undefined) element.textContent = text;
        return element;
    }

    async function api(path, options = {}) {

        const response = await fetch(path, {
            credentials: "same-origin",
            cache: "no-store",
            ...options
        });

        if (response.status === 401) {
            window.location.replace("/login");
        }

        if (!response.ok) {
            throw new Error(`HTTP ${response.status}`);
        }

        return response.json();
    }

    async function refresh() {

        const period = $("period").value;
        if (!period) return;

        const token = ++generation;

        $("nlp-results").replaceChildren();

        try {

            const user = await api("/api/auth/me");

            if (token !== generation) return;

            if (!["sustainability", "verifier"].includes(user.role)) {
                $("nlp-monitor").hidden = true;
                return;
            }

            $("nlp-monitor").hidden = false;

            $("nlp-form").hidden =
                user.role !== "sustainability";

            if (user.role === "sustainability") {

                const periods = await api("/api/periods");

                if (token !== generation) return;

                $("nlp-baseline").replaceChildren();

                for (const p of periods.filter(p => p.id < period)) {
                    const option = node("option", p.id);
                    option.value = p.id;
                    $("nlp-baseline").append(option);
                }

                $("nlp-submit").disabled =
                    submitting || !$("nlp-baseline").value;
            }

            const data = await api(
                `/api/periods/${encodeURIComponent(period)}/nlp-reports`
            );

            if (token !== generation) return;

            for (const report of data.reports) {

                const panel = node("article");
                panel.className = "finding";

                panel.append(
                    node("h3", report.title),
                    node("p",
                        `${report.result.claim_count} extracted claims · ` +
                        `${report.result.contradictions} contradictions`
                    )
                );

                for (const claim of report.result.claims) {

                    const item = node("div");
                    item.className = "review-note";

                    item.append(
                        node("small", claim.status.replaceAll("_", " ").toUpperCase()),
                        node("h4", claim.sentence),
                        node("p", claim.explanation)
                    );

                    if (claim.actual_change_pct !== undefined) {

                        item.append(node("p",
                            `Claimed: ${claim.claimed_change_pct}% · ` +
                            `Calculated: ${claim.actual_change_pct}% · ` +
                            `Gap: ${claim.discrepancy_pp} percentage points`
                        ));
                    }

                    if (claim.evidence) {

                        const details = node("details");

                        const pre = node(
                            "pre",
                            JSON.stringify(claim.evidence, null, 2)
                        );

                        pre.style.whiteSpace = "pre-wrap";
                        pre.style.overflowWrap = "anywhere";

                        details.append(
                            node("summary", "Inspect evidence"),
                            pre
                        );

                        item.append(details);
                    }

                    panel.append(item);
                }

                panel.append(node(
                    "small",
                    `Evidence SHA-256: ${report.result.evidence_sha256}`
                ));

                $("nlp-results").append(panel);
            }

            if (!data.reports.length) {
                $("nlp-results").append(
                    node("p", "No analyzed reports for this period.")
                );
            }

            $("nlp-status").textContent = "Reports loaded.";

        } catch (error) {

            if (token === generation) {

                $("nlp-results").replaceChildren();
                $("nlp-status").textContent = error.message;
            }
        }
    }

    $("nlp-form").addEventListener("submit", async event => {

        event.preventDefault();

        if (submitting) return;

        submitting = true;

        $("nlp-submit").disabled = true;

        const period = $("period").value;

        try {

            await api(
                `/api/periods/${encodeURIComponent(period)}/nlp-reports`,
                {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify({
                        title: $("nlp-title").value,
                        baseline_period_id: $("nlp-baseline").value,
                        text: $("nlp-text").value
                    })
                }
            );

            await refresh();

        } catch (error) {

            $("nlp-status").textContent = error.message;

        } finally {

            submitting = false;

            $("nlp-submit").disabled =
                !$("nlp-baseline").value;
        }
    });

    $("period").addEventListener("change", refresh);

    const initial = setInterval(() => {

        if ($("period").value) {
            clearInterval(initial);
            refresh();
        }

    }, 500);

})();
