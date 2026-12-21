"""Translate recorded disclosure screening into evidence comparisons."""

from app.services.compliance.register import REQUIREMENTS


EXPECTATIONS = {
    "TCFD-01": (
        "Document board oversight and management responsibility "
        "for climate-related risks and opportunities."
    ),
    "TCFD-02": (
        "Document climate-related risks, opportunities, "
        "strategic impacts and resilience assessments."
    ),
    "TCFD-03": (
        "Document processes for identifying, assessing "
        "and managing climate-related risks."
    ),
    "TCFD-04": (
        "Document relevant climate metrics, emissions, "
        "targets and performance against those targets."
    ),
    "SEC-01": (
        "Maintain supporting Scope 1 emissions records "
        "where relevant to applicable disclosure obligations."
    ),
    "SEC-02": (
        "Maintain supporting Scope 2 emissions records "
        "where relevant to applicable disclosure obligations."
    ),
    "SEC-03": (
        "Document material climate-related risks and "
        "their potential business impacts."
    ),
    "SEC-04": (
        "Document relevant climate-related financial impacts."
    ),
    "SEC-05": (
        "Document relevant governance and oversight arrangements."
    ),
    "CSRD-01": (
        "Maintain traceable Scope 1 emissions evidence."
    ),
    "CSRD-02": (
        "Maintain traceable Scope 2 emissions evidence."
    ),
    "CSRD-03": (
        "Document relevant Scope 3 categories, boundaries, "
        "methodologies and value-chain evidence."
    ),
    "CSRD-04": (
        "Document impact materiality and financial "
        "materiality assessments."
    ),
    "CSRD-05": (
        "Document climate transition planning, actions, "
        "resources and relevant targets."
    ),
    "CSRD-06": (
        "Provide independent assurance evidence "
        "where applicable."
    ),
}


def build_disclosure_comparisons(recorded):
    integrity = recorded["snapshot_integrity_valid"]

    if type(integrity) is not bool:
        raise ValueError("Invalid snapshot integrity")

    checks = recorded.get("checks", [])

    if not isinstance(checks, list):
        raise ValueError("Invalid disclosure checks")

    indexed = {}

    if integrity:
        for check in checks:
            if not isinstance(check, dict):
                raise ValueError("Invalid disclosure check")

            key = check["id"]

            if key in indexed:
                raise ValueError("Duplicate disclosure check")

            indexed[key] = check

    comparisons = []

    for requirement in REQUIREMENTS:
        cid = requirement["id"]
        check = indexed.get(cid)

        framework = requirement["framework"]

        if framework == "CSRD/ESRS":
            framework = "EU CSRD"

        if not integrity:
            status = "NOT_ASSESSED"
            actual = (
                "Snapshot integrity was not established. "
                "Evidence cannot be relied upon."
            )
            action = "Collect and verify a new evidence snapshot."

        elif check is None:
            status = "NOT_ASSESSED"
            actual = (
                "No recorded screening result for this topic."
            )
            action = "Run the updated disclosure readiness assessment."

        else:
            status = check["status"]
            actual = check["detail"]

            if status == "MISSING_EVIDENCE":
                action = "Collect the missing supporting evidence."

            elif status == "PARTIAL_EVIDENCE":
                action = "Review completeness and reporting boundaries."

            elif status == "EVIDENCE_AVAILABLE":
                action = (
                    "Review authenticity, completeness "
                    "and applicable disclosure requirements."
                )

            else:
                action = (
                    "Review supporting documentation "
                    "and resolve outstanding technical controls."
                )

        comparisons.append({
            "control_id": cid,
            "framework": framework,
            "title": requirement["requirement"],
            "expected": EXPECTATIONS[cid],
            "actual": actual,
            "status": status,
            "corrective_action": action,
            "supporting_controls": (
                check.get("supporting_controls", [])
                if check else []
            ),
            "blocking_controls": (
                check.get("blocking_controls", [])
                if check else []
            ),
            "references": [],
            "requirement_review_status": "PENDING",
            "formal_clause_assessment": "NOT_PERFORMED",
            "mandatory_applicability": "NOT_DETERMINED",
            "legal_compliance": "NOT_DETERMINED",
        })

    return comparisons
