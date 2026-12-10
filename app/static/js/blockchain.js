(() => {
    "use strict";

    const byId = id => document.getElementById(id);
    const root = byId("blockchain-workspace");

    if (!root) return;

    const prefix = "/api/blockchain";

    let currentRole = null;
    let submitting = false;
    let pendingRequest = null;

    function make(tag, value, className) {
        const node = document.createElement(tag);

        if (value !== undefined) {
            node.textContent = String(value);
        }

        if (className) node.className = className;

        return node;
    }

    async function request(path, options = {}) {
        const response = await fetch(path, {
            credentials: "same-origin",
            cache: "no-store",
            ...options
        });

        const body = await response.json();

        if (!response.ok) {
            const error = new Error(
                typeof body.detail === "string"
                    ? body.detail
                    : `Request failed (${response.status})`
            );

            error.status = response.status;
            error.body = body;

            throw error;
        }

        return body;
    }

    function showResult(message, failed = false) {
        const target = byId("bc-result");

        target.textContent = message;
        target.className = failed ? "bc-error" : "";
    }

    function receiptText(record) {
        const item = make("div", undefined, "bc-receipt");

        item.append(make(
            "strong",
            `${record.operation || "Transaction"} — ${record.status || "UNKNOWN"}`
        ));

        item.append(make(
            "div",
            record.created_at || ""
        ));

        if (record.transaction_id) {
            item.append(make(
                "code",
                `Transaction: ${record.transaction_id}`
            ));
        }

        if (record.request_id) {
            item.append(make(
                "code",
                `Request: ${record.request_id}`
            ));
        }

        return item;
    }

    async function loadReceipts() {
        const target = byId("bc-receipts");

        try {
            const data = await request(`${prefix}/transactions`);

            const records = Array.isArray(data)
                ? data
                : data.receipts || [];

            target.replaceChildren();

            if (!records.length) {
                target.append(make("p", "No transactions recorded."));
                return;
            }

            for (const record of records) {
                target.append(receiptText(record));
            }
        } catch (error) {
            target.textContent = "Transaction receipts unavailable.";
        }
    }

    async function history(creditId) {
        const panel = byId("bc-history");
        const target = byId("bc-history-body");

        panel.hidden = false;

        byId("bc-history-title").textContent =
            `Ledger history: ${creditId}`;

        target.textContent = "Loading immutable transaction history...";

        try {
            const records = await request(
                `${prefix}/credits/${encodeURIComponent(creditId)}/history`
            );

            target.replaceChildren();

            for (const entry of records) {
                const item = make("div", undefined, "bc-receipt");
                const credit = entry.credit || {};

                item.append(make(
                    "strong",
                    `${credit.status || "Ledger record"} — ${credit.ownerMSP || ""}`
                ));

                item.append(make("div", entry.timestamp || ""));

                item.append(make(
                    "code",
                    `Transaction: ${entry.transactionId || ""}`
                ));

                target.append(item);
            }

            if (!records.length) {
                target.textContent = "No history available.";
            }
        } catch (error) {
            target.textContent = error.message;
        }
    }

    function renderCredits(records) {
        const body = byId("bc-credit-body");

        body.replaceChildren();

        for (const credit of records) {
            const row = make("tr");

            const values = [
                credit.id,
                credit.projectId,
                `${Number(credit.quantityKgCO2e / 1000).toFixed(3)} tCO2e`,
                credit.ownerMSP,
                credit.verificationPolicyId
                    ? "Policy approved"
                    : "Legacy demo",
                credit.status
            ];

            values.forEach((value, index) => {
                const cell = make("td", value);

                if (index === 5) {
                    cell.className = credit.status === "ACTIVE"
                        ? "bc-active"
                        : "bc-retired";
                }

                row.append(cell);
            });

            const action = make("td");
            const button = make("button", "View history");

            button.type = "button";

            button.addEventListener("click", () => history(credit.id));

            action.append(button);
            row.append(action);
            body.append(row);
        }
    }

    async function refresh() {
        const health = byId("bc-health");

        try {
            const [status, summary, credits] = await Promise.all([
                request(`${prefix}/status`),
                request(`${prefix}/summary`),
                request(`${prefix}/credits`)
            ]);

            health.textContent = status.status === "ready"
                ? "Ledger connected"
                : status.status || "Gateway responding";

            byId("bc-total").textContent = summary.total_credits;
            byId("bc-active").textContent = summary.active_credits;
            byId("bc-retired").textContent = summary.retired_credits;
            byId("bc-verified").textContent = summary.verified_credits;

            byId("bc-quantity").textContent =
                (summary.active_quantity_kg / 1000).toFixed(3);

            renderCredits(credits);

            await loadReceipts();

        } catch (error) {
            health.textContent = "Ledger unavailable";
        }
    }

    function field(name, label, type = "text", options = {}) {
        const wrapper = make("label", label);
        const input = document.createElement("input");

        input.name = name;
        input.type = type;
        input.required = true;

        Object.assign(input, options);

        wrapper.append(input);

        byId("bc-fields").append(wrapper);
    }

    function fixedField(name, label, value) {
        field(name, label, "text", {
            value,
            readOnly: true
        });
    }

    function evidenceFields() {
        field("projectId", "Project identifier", "text", {
            pattern: "[A-Z0-9][A-Z0-9_-]{2,79}"
        });

        field("quantityKg", "Quantity (kgCO2e)", "number", {
            min: 1,
            max: 1000000000,
            step: 1
        });

        field("vintage", "Vintage year", "number", {
            min: 2000,
            max: 2100,
            step: 1,
            value: 2026
        });

        field("evidenceHash", "SHA-256 evidence hash", "text", {
            pattern: "[a-f0-9]{64}",
            maxLength: 64
        });
    }

    function renderFields() {
        const operation = byId("bc-operation").value;

        byId("bc-fields").replaceChildren();
        byId("bc-confirm").checked = false;

        if (operation === "approve") {
            fixedField(
                "issuerMSP",
                "Issuing registry",
                "Org1MSP"
            );

            evidenceFields();
        }

        if (operation === "issue") {
            field("creditId", "New credit identifier");
            evidenceFields();
        }

        if (operation === "transfer") {
            field("creditId", "Existing active credit");

            fixedField(
                "destinationMSP",
                "Destination registry",
                "Org2MSP"
            );
        }

        if (operation === "retire") {
            field("creditId", "Existing active credit");

            field("reason", "Retirement reason", "text", {
                minLength: 5,
                maxLength: 500
            });
        }
    }

    async function submit(event) {
        event.preventDefault();

        if (submitting || pendingRequest) return;

        const form = byId("bc-form");

        if (!form.reportValidity()) return;

        const payload = {
            request_id: crypto.randomUUID(),
            operation: byId("bc-operation").value
        };

        for (const input of byId("bc-fields").querySelectorAll("input")) {
            payload[input.name] = input.type === "number"
                ? Number(input.value)
                : input.value.trim();
        }

        submitting = true;
        pendingRequest = payload.request_id;

        byId("bc-submit").disabled = true;
        byId("bc-operation").disabled = true;

        showResult(
            `Submitting authorized transaction...\nRequest: ${pendingRequest}`
        );

        try {
            const data = await request(`${prefix}/transactions`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify(payload)
            });

            const receipt = data.receipt;

            if (receipt.status === "COMMITTED") {
                showResult(
                    `COMMITTED — Valid ledger transaction\n` +
                    `Transaction: ${receipt.transaction_id}\n` +
                    `Request: ${pendingRequest}`
                );

                pendingRequest = null;
                byId("bc-confirm").checked = false;

            } else {
                showResult(
                    `Outcome: ${receipt.status}\n` +
                    `Request: ${pendingRequest}\n` +
                    "Check the recorded receipt before resubmitting.",
                    true
                );
            }

        } catch (error) {
            const receipt = error.body && error.body.receipt;

            if (
                receipt &&
                ["NOT_SUBMITTED", "INVALID"].includes(receipt.status)
            ) {
                showResult(
                    `${receipt.status}\n` +
                    `Request: ${pendingRequest}`,
                    true
                );

                pendingRequest = null;

            } else if (
                !receipt &&
                [400, 401, 403, 422].includes(error.status)
            ) {
                showResult(error.message, true);
                pendingRequest = null;

            } else {
                showResult(
                    `Transaction outcome uncertain.\n` +
                    `Request: ${pendingRequest}\n` +
                    "Do not submit another transaction until this request is reviewed.",
                    true
                );
            }

        } finally {
            submitting = false;

            byId("bc-submit").disabled = Boolean(pendingRequest);
            byId("bc-operation").disabled = Boolean(pendingRequest);

            await refresh();
        }
    }

    async function initialize() {
        try {
            const session = await request("/api/auth/me");

            currentRole = session.role || session.user?.role;

            if (!["sustainability", "verifier"].includes(currentRole)) {
                return;
            }

            root.hidden = false;

            const select = byId("bc-operation");

            const operations = currentRole === "verifier"
                ? [
                    ["approve", "Approve verification"]
                  ]
                : [
                    ["issue", "Issue carbon credit"],
                    ["transfer", "Transfer carbon credit"],
                    ["retire", "Retire carbon credit"]
                  ];

            for (const [value, label] of operations) {
                const option = make("option", label);

                option.value = value;
                select.append(option);
            }

            byId("bc-role-description").textContent =
                currentRole === "verifier"
                    ? "Registry 2: independent verification authority."
                    : "Registry 1: authorized issuance and credit operations.";

            renderFields();

            select.addEventListener("change", renderFields);

            byId("bc-form").addEventListener("submit", submit);

            byId("bc-refresh").addEventListener("click", refresh);

            byId("bc-close-history").addEventListener("click", () => {
                byId("bc-history").hidden = true;
            });

            await refresh();

        } catch (error) {
            root.hidden = true;
        }
    }

    initialize();
})();
