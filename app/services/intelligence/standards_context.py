"""Deterministic standards reference selection.

References provide technical context, not legal certification.
Catalog metadata is not equivalent to reviewed standards text.
"""

from copy import deepcopy
from types import MappingProxyType

from app.services.compliance.standards import (
    CATALOG_VERSION,
    STANDARDS,
)

CONTEXT_VERSION = "veridian-standards-context-v1"

WORKFLOW_STANDARDS = MappingProxyType({
    "scope1_natural_gas_verification": (
        "GHG-CORPORATE",
    ),
    "scope2_electricity_verification": (
        "GHG-CORPORATE",
        "GHG-SCOPE2",
    ),
    "regulatory_readiness_review": (
        "GHG-CORPORATE",
        "GHG-SCOPE2",
        "GHG-SCOPE3",
        "TCFD",
        "SEC-CLIMATE",
        "EU-CSRD",
        "EU-ESRS-2026",
    ),
})

ENGINE_STANDARDS = MappingProxyType({
    "emissions": ("GHG-CORPORATE",),
    "greenwashing": ("GHG-CORPORATE",),
    "ledger": (),
    "assurance": (),
    "compliance": (),
    "devsecops": (),
})


def build_standards_context(workflow_id: str) -> dict:
    """Resolve catalog references for a registered workflow."""

    from app.services.intelligence.workflow_registry import (
        WORKFLOWS,
    )
    from app.services.intelligence.planner import Intent

    workflow = next(
        (
            item for item in WORKFLOWS.values()
            if item.workflow_id == workflow_id
        ),
        None,
    )

    if workflow is None:
        raise ValueError("Unknown verification workflow")

    source_ids = WORKFLOW_STANDARDS.get(
        workflow_id,
        ENGINE_STANDARDS.get(workflow.engine, ()),
    )

    if workflow.intent is Intent.SCOPE3:
        source_ids = (
            "GHG-CORPORATE",
            "GHG-SCOPE3",
        )

    references = [
        {
            "source_id": source_id,
            **deepcopy(STANDARDS[source_id]),
            "relationship": "technical_reference_candidate",
            "full_text_reviewed": False,
            "mandatory_applicability": "NOT_DETERMINED",
        }
        for source_id in source_ids
    ]

    return {
        "context_version": CONTEXT_VERSION,
        "catalog_version": CATALOG_VERSION,
        "workflow": workflow_id,
        "engine": workflow.engine,
        "references": references,
        "reference_count": len(references),
        "knowledge_status": (
            "CATALOG_METADATA_ONLY"
            if references
            else "NO_MAPPED_REFERENCES"
        ),
        "live_regulatory_status_verified": False,
        "legal_compliance": "NOT_DETERMINED",
        "independent_assurance": "NOT_GRANTED",
        "human_review_required": True,
        "limitations": [
            "References do not establish mandatory applicability.",
            "Catalog metadata is not reviewed standards text.",
            "Technical verification does not certify compliance.",
        ],
    }
