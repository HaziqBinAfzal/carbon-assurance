"""Unified advisory intelligence for completed verification."""

import hashlib
import json
import time

from copy import deepcopy

from app.services.intelligence.evidence_assessment import (
    assess_verified_result,
)

from app.services.intelligence.grounded_analysis import (
    ENERGY_WORKFLOWS,
    analyze_energy_result,
)

from app.services.intelligence.standards_knowledge import (
    KNOWLEDGE_VERSION,
)

PIPELINE_VERSION = "veridian-unified-intelligence-v1"


def result_digest(result):
    encoded = json.dumps(
        result,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")

    return hashlib.sha256(encoded).hexdigest()



def analyze_specialized_result(assessment):
    """Generate advisory analysis from verified controls."""

    from app.services.intelligence.grounded_analysis import (
        select_actions,
    )

    workflow = assessment["workflow"]
    controls = assessment["controls"]

    priorities = {
        "FAILED": 0,
        "MISSING_EVIDENCE": 1,
        "REVIEW_REQUIRED": 2,
        "NOT_ASSESSED": 3,
        "PASSED": 4,
    }

    ordered = sorted(
        controls,
        key=lambda item: priorities[item["status"]],
    )

    findings = [
        {
            "control_id": item["control_id"],
            "status": item["status"],
            "detail": item["detail"],
        }
        for item in ordered
    ]

    actions = {
        item["control_id"]: item["corrective_action"]
        for item in ordered
        if item.get("corrective_action")
    }

    references = [
        item["source_id"]
        for item in assessment[
            "standards_context"
        ]["references"]
    ]

    facts = {
        "workflow": workflow,
        "control_counts": assessment["counts"],
        "findings": findings,
    }

    permitted = list(actions)
    selected = permitted
    model = None
    status = "deterministic_fallback"

    if permitted:
        try:
            proposed = select_actions(
                facts,
                references,
                permitted,
            )

            if (
                not isinstance(proposed, list)
                or len(proposed) != len(permitted)
                or set(proposed) != set(permitted)
            ):
                raise ValueError("Invalid action selection")

            selected = proposed
            model = "qwen3.5:4b"
            status = "model_assisted"

        except Exception:
            selected = permitted

    paragraphs = [
        f"The verification assessed {len(controls)} "
        "workflow-specific technical controls."
    ]

    for item in ordered:
        paragraphs.append(
            f"{item['name']}: "
            f"{item['status'].replace('_', ' ').lower()}. "
            f"{item['detail']}"
        )

    if selected:
        paragraphs.append("Recommended next steps:")

        paragraphs.extend(
            actions[action_id]
            for action_id in selected
        )

    paragraphs.append(
        "Legal compliance has not been determined. "
        "Independent assurance has not been granted. "
        "Human review remains necessary."
    )

    return {
        "analysis_version": "veridian-specialized-analysis-v1",
        "workflow": workflow,
        "status": status,
        "model": model,
        "analysis": " ".join(paragraphs),
        "facts": assessment.get("facts", {}),
        "findings": findings,
        "recommended_actions": [
            {
                "id": action_id,
                "text": actions[action_id],
            }
            for action_id in selected
        ],
        "reference_ids": references,
        "reference_status": "metadata_only",
        "advisory": True,
        "execution_authorized": False,
        "legal_compliance": "not_determined",
        "independent_assurance": "not_granted",
        "human_review_required": True,
    }



def retrieve_workflow_knowledge(standards):
    """Retrieve relevant candidate guidance without granting authority."""

    from pathlib import Path

    from app.services.intelligence.standards_knowledge import (
        load_repository,
    )

    path = (
        Path(__file__).resolve().parent
        / "knowledge"
        / "standards.json"
    )

    source_ids = {
        item["source_id"]
        for item in standards["references"]
    }

    output = {
        "knowledge_version": KNOWLEDGE_VERSION,
        "status": "NO_TRUSTED_REVIEWED_CONTEXT",
        "repository_status": "UNAVAILABLE",
        "passages": [],
        "passage_count": 0,
        "candidate_passages": [],
        "candidate_count": 0,
        "legal_compliance": "NOT_DETERMINED",
        "human_review_required": True,
    }

    try:
        passages = load_repository(path)

    except (OSError, ValueError):
        return output

    candidates = []

    for passage in passages:
        if passage["source_id"] not in source_ids:
            continue

        candidates.append({
            "passage_id": passage["passage_id"],
            "source_id": passage["source_id"],
            "source_url": passage["source_url"],
            "document_version": passage["document_version"],
            "section": passage["section"],
            "text": passage["text"],
            "sha256": passage["sha256"],
            "review_status": passage["review_status"],
            "authoritative": False,
        })

    output.update({
        "repository_status": "VALIDATED",
        "candidate_passages": candidates,
        "candidate_count": len(candidates),
    })

    return output



def interpret_standards_guidance(assessment, knowledge):
    """Prioritize candidate guidance using verified findings."""

    from app.services.intelligence.grounded_analysis import (
        MODEL,
        select_actions,
    )

    candidates = [
        item
        for item in knowledge["candidate_passages"]
        if item["passage_id"] != "GHG-S3-001"
    ]

    # GHG-S3-001 is excluded until its document URL
    # and version are reconciled.

    output = {
        "version": "veridian-standards-interpretation-v1",
        "status": "NO_USABLE_GUIDANCE",
        "model": None,
        "analysis": "",
        "citations": [],
        "authoritative": False,
        "human_review_required": True,
        "legal_compliance": "NOT_DETERMINED",
        "standards_clause_assessment": "NOT_PERFORMED",
    }

    if not candidates:
        return output

    candidates = candidates[:8]

    references = {
        item["passage_id"]: item
        for item in candidates
    }

    permitted = list(references)

    context = {
        "task": (
            "Prioritize candidate guidance for human review. "
            "Do not determine legal compliance."
        ),
        "workflow": assessment["workflow"],
        "verified_facts": assessment.get("facts", {}),
        "technical_findings": [
            {
                "id": item["control_id"],
                "status": item["status"],
                "detail": item["detail"],
            }
            for item in assessment["controls"]
        ],
        "candidate_guidance": [
            {
                "id": item["passage_id"],
                "section": item["section"],
                "text": item["text"][:1200],
                "authoritative": False,
            }
            for item in candidates
        ],
    }

    selected = permitted
    status = "deterministic_fallback"
    model = None

    try:
        proposed = select_actions(
            context,
            permitted,
            permitted,
        )

        if (
            not isinstance(proposed, list)
            or not all(
                isinstance(item, str)
                for item in proposed
            )
            or len(proposed) != len(permitted)
            or set(proposed) != set(permitted)
        ):
            raise ValueError("Invalid guidance selection")

        selected = proposed
        status = "model_assisted"
        model = MODEL

    except Exception:
        selected = permitted

    paragraphs = [
        "The following candidate accounting or disclosure "
        "guidance is relevant for further human review."
    ]

    citations = []

    for passage_id in selected:
        passage = references[passage_id]

        paragraphs.append(
            f"{passage['text']} [{passage_id}]"
        )

        citations.append({
            "passage_id": passage_id,
            "source_id": passage["source_id"],
            "source_url": passage["source_url"],
            "document_version": passage["document_version"],
            "section": passage["section"],
            "review_status": passage["review_status"],
            "sha256": passage["sha256"],
            "authoritative": False,
        })

    paragraphs.append(
        "These references are candidate guidance, not "
        "confirmed mandatory requirements. No clause-level "
        "compliance or independent assurance determination "
        "has been made."
    )

    output.update({
        "status": status,
        "model": model,
        "analysis": " ".join(paragraphs),
        "citations": citations,
    })

    return output


def build_intelligence(result):
    """Analyze a trusted, completed verification result.

    Call only after authorized verification has committed.
    This function does not authorize or execute workflows.
    """

    started = time.monotonic()

    if not isinstance(result, dict):
        raise ValueError("Invalid verification result")

    original_digest = result_digest(result)
    snapshot = deepcopy(result)

    assessment = assess_verified_result(snapshot)
    standards = assessment["standards_context"]

    knowledge = retrieve_workflow_knowledge(
        standards
    )

    if snapshot["workflow"] in ENERGY_WORKFLOWS:
        controls = {
            item["control_id"]: item
            for item in assessment["controls"]
        }

        if controls["ENERGY-002"]["status"] != "PASSED":
            analysis = {
                "status": "WITHHELD",
                "model": None,
                "analysis": (
                    "An inconsistent calculation was detected. "
                    "Resolve the calculation before interpreting "
                    "the reported emissions."
                ),
                "advisory": True,
                "execution_authorized": False,
            }
        else:
            analysis = analyze_energy_result(
                snapshot, standards
            )

        status = "TECHNICAL_ANALYSIS_AVAILABLE"

    else:
        analysis = analyze_specialized_result(
            assessment
        )

        status = "TECHNICAL_ANALYSIS_AVAILABLE"


    analysis["knowledge_candidate_ids"] = [
        item["passage_id"]
        for item in knowledge["candidate_passages"]
    ]

    analysis["standards_knowledge_status"] = (
        knowledge["status"]
    )

    if (
        knowledge["candidate_count"]
        and analysis.get("status") != "WITHHELD"
    ):
        analysis["analysis"] += (
            f" {knowledge['candidate_count']} relevant "
            "candidate standards references are available "
            "for review. They have not been authorized "
            "as authoritative assessment criteria."
        )


    if analysis.get("status") == "WITHHELD":
        standards_interpretation = {
            "status": "WITHHELD",
            "model": None,
            "analysis": "",
            "citations": [],
            "authoritative": False,
            "human_review_required": True,
        }
    else:
        standards_interpretation = (
            interpret_standards_guidance(
                assessment,
                knowledge,
            )
        )

    analysis["standards_interpretation"] = (
        standards_interpretation
    )

    if result_digest(result) != original_digest:
        raise RuntimeError("Original verification result changed")

    return {
        "pipeline_version": PIPELINE_VERSION,
        "workflow": snapshot["workflow"],
        "verification_result_sha256": original_digest,
        "status": status,
        "assessment": assessment,
        "standards": standards,
        "knowledge": knowledge,
        "intelligence": analysis,
        "standards_clause_assessment": "NOT_PERFORMED",
        "legal_compliance": "NOT_DETERMINED",
        "independent_assurance": "NOT_GRANTED",
        "human_review_required": True,
        "advisory": True,
        "execution_authorized": False,
        "duration_ms": round(
            (time.monotonic() - started) * 1000, 2
        ),
    }
