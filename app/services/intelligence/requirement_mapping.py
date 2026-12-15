"""Explicit technical-control to standards-passage mappings.

Candidate relationships are not legal clause assessments.
"""

import hashlib
import json

from pathlib import Path
from types import MappingProxyType

from app.services.intelligence.standards_knowledge import (
    load_repository,
)

MAPPING_VERSION = "veridian-requirement-mapping-v1"

KNOWLEDGE_PATH = (
    Path(__file__).resolve().parent
    / "knowledge"
    / "standards.json"
)

# Explicit candidate relationships.
# Never infer clause relationships from source IDs alone.

CANDIDATES = MappingProxyType({
    "ENERGY-003": ("GHG-CORP-003",),
    "ENERGY-004": ("GHG-CORP-004",),
    "ENERGY-006": ("GHG-CORP-005",),
    "FREIGHT-005": ("GHG-S3-001",),
    "CLAIM-002": ("GHG-CORP-003",),
})


WORKFLOW_CANDIDATES = MappingProxyType({
    "scope1_natural_gas_verification": {
        "ENERGY-001": ("GHG-CORP-005",),
        "ENERGY-002": ("GHG-CORP-003",),
        "ENERGY-005": ("GHG-CORP-005",),
        "ENERGY-007": (
            "GHG-CORP-001",
            "GHG-CORP-002",
        ),
    },
    "scope2_electricity_verification": {
        "ENERGY-001": ("GHG-S2-001",),
        "ENERGY-002": ("GHG-S2-004",),
        "ENERGY-005": ("GHG-S2-001",),
        "ENERGY-007": (
            "GHG-S2-002",
            "GHG-S2-003",
        ),
    },
})


def fingerprint(value):
    encoded = json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")

    return hashlib.sha256(encoded).hexdigest()


def build_requirement_mapping(
    result,
    assessment,
    repository_path=KNOWLEDGE_PATH,
):
    workflow = assessment["workflow"]

    if result.get("workflow") != workflow:
        raise ValueError("Assessment workflow mismatch")

    controls = assessment.get("controls", [])

    if not isinstance(controls, list):
        raise ValueError("Invalid control collection")

    control_ids = [
        control["control_id"]
        for control in controls
    ]

    if len(control_ids) != len(set(control_ids)):
        raise ValueError("Duplicate control ID")

    repository_status = "AVAILABLE"

    try:
        passages = load_repository(repository_path)
    except (OSError, ValueError, TypeError):
        passages = []
        repository_status = "UNAVAILABLE_OR_INVALID"

    by_id = {
        passage["passage_id"]: passage
        for passage in passages
    }

    source_ids = {
        item["source_id"]
        for item in assessment.get(
            "standards_context", {}
        ).get("references", [])
    }

    result_digest = fingerprint(result)

    mappings = []

    for control in controls:
        control_id = control["control_id"]

        candidates = WORKFLOW_CANDIDATES.get(
            workflow, {}
        ).get(
            control_id,
            CANDIDATES.get(control_id, ()),
        )

        references = []

        for passage_id in candidates:
            passage = by_id.get(passage_id)

            if passage is None:
                continue

            if passage["source_id"] not in source_ids:
                continue

            if passage["source_id"] not in control.get(
                "reference_ids", []
            ):
                continue

            references.append({
                "passage_id": passage_id,
                "source_id": passage["source_id"],
                "source_url": passage["source_url"],
                "document_version": passage[
                    "document_version"
                ],
                "section": passage["section"],
                "passage_sha256": passage["sha256"],
                "passage_review_status": passage[
                    "review_status"
                ],
                "reviewed_by": passage["reviewed_by"],
                "reviewed_at": passage["reviewed_at"],
                "relationship": (
                    "CANDIDATE_TECHNICAL_RELATIONSHIP"
                ),
                "relationship_review_status": (
                    "PENDING"
                ),
                "clause_assessment": "NOT_PERFORMED",
            })

        mappings.append({
            "control_id": control_id,
            "control_name": control["name"],
            "technical_status": control["status"],
            "technical_finding": control["detail"],
            "corrective_action": control.get(
                "corrective_action"
            ),
            "result_sha256": result_digest,
            "control_sha256": fingerprint(control),
            "mapping_status": (
                "CANDIDATE_REFERENCES_AVAILABLE"
                if references
                else "NO_EXPLICIT_PASSAGE_MAPPING"
            ),
            "references": references,
            "mandatory_applicability": (
                "NOT_DETERMINED"
            ),
            "clause_assessment": "NOT_PERFORMED",
        })

    mapped_count = sum(
        bool(item["references"])
        for item in mappings
    )

    reviewed_passage_count = len({
        reference["passage_id"]
        for item in mappings
        for reference in item["references"]
        if reference["passage_review_status"]
        == "REVIEWED"
    })

    output = {
        "mapping_version": MAPPING_VERSION,
        "workflow": workflow,
        "repository_status": repository_status,
        "result_sha256": result_digest,
        "control_count": len(controls),
        "candidate_mapped_control_count": mapped_count,
        "unmapped_control_count": (
            len(controls) - mapped_count
        ),
        "reviewed_passage_count": (
            reviewed_passage_count
        ),
        "reviewed_relationship_count": 0,
        "clause_assessments_performed": 0,
        "mappings": mappings,
        "legal_compliance": "NOT_DETERMINED",
        "independent_assurance": "NOT_GRANTED",
        "human_review_required": True,
        "limitations": [
            "Candidate mapping coverage is not compliance.",
            "Passage review does not approve a mapping.",
            "Technical findings do not establish legal applicability.",
            "Result fingerprints do not authenticate original evidence.",
        ],
    }

    output["mapping_sha256"] = fingerprint(output)

    return output
