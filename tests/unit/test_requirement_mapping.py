import json

import pytest

from app.services.intelligence.requirement_mapping import (
    build_requirement_mapping,
    fingerprint,
)

from app.services.intelligence.standards_knowledge import (
    KNOWLEDGE_VERSION,
    passage_digest,
)

from app.services.compliance.standards import (
    STANDARDS,
    CATALOG_VERSION,
)


def repository(tmp_path, status="PENDING"):
    passage = {
        "passage_id": "GHG-S2-001",
        "source_id": "GHG-SCOPE2",
        "source_url": STANDARDS["GHG-SCOPE2"]["url"],
        "document_version": "TEST VERSION",
        "section": "TEST SECTION",
        "text": "Synthetic test passage.",
        "review_status": status,
        "reviewed_by": (
            "Test reviewer"
            if status == "REVIEWED" else ""
        ),
        "reviewed_at": (
            "2026-12-15T00:00:00+00:00"
            if status == "REVIEWED" else ""
        ),
    }

    passage["sha256"] = passage_digest(passage)

    path = tmp_path / "knowledge.json"

    path.write_text(json.dumps({
        "knowledge_version": KNOWLEDGE_VERSION,
        "catalog_version": CATALOG_VERSION,
        "passages": [passage],
    }))

    return path


def inputs():
    workflow = "scope2_electricity_verification"

    result = {
        "workflow": workflow,
        "calculated_tco2e": "4.00",
    }

    assessment = {
        "workflow": workflow,
        "standards_context": {
            "references": [
                {"source_id": "GHG-SCOPE2"}
            ],
        },
        "controls": [{
            "control_id": "ENERGY-001",
            "name": "Activity evidence",
            "status": "PASSED",
            "detail": "Activity data available.",
            "reference_ids": ["GHG-SCOPE2"],
        }],
    }

    return result, assessment


def test_pending_passage_is_candidate(tmp_path):
    result, assessment = inputs()

    mapped = build_requirement_mapping(
        result,
        assessment,
        repository(tmp_path),
    )

    assert mapped["candidate_mapped_control_count"] == 1
    assert mapped["reviewed_passage_count"] == 0
    assert mapped["clause_assessments_performed"] == 0
    assert mapped["legal_compliance"] == "NOT_DETERMINED"

    reference = mapped["mappings"][0]["references"][0]

    assert reference["passage_review_status"] == "PENDING"
    assert reference["relationship_review_status"] == "PENDING"


def test_reviewed_passage_does_not_approve_mapping(tmp_path):
    result, assessment = inputs()

    mapped = build_requirement_mapping(
        result,
        assessment,
        repository(tmp_path, "REVIEWED"),
    )

    assert mapped["reviewed_passage_count"] == 1
    assert mapped["reviewed_relationship_count"] == 0
    assert mapped["clause_assessments_performed"] == 0


def test_source_boundary(tmp_path):
    result, assessment = inputs()

    assessment["controls"][0]["reference_ids"] = []

    mapped = build_requirement_mapping(
        result,
        assessment,
        repository(tmp_path),
    )

    assert mapped["candidate_mapped_control_count"] == 0
    assert mapped["unmapped_control_count"] == 1


def test_invalid_repository_fails_closed(tmp_path):
    result, assessment = inputs()

    path = repository(tmp_path)

    data = json.loads(path.read_text())
    data["passages"][0]["text"] = "Modified passage"
    path.write_text(json.dumps(data))

    mapped = build_requirement_mapping(
        result,
        assessment,
        path,
    )

    assert mapped["repository_status"] == (
        "UNAVAILABLE_OR_INVALID"
    )

    assert mapped["candidate_mapped_control_count"] == 0


def test_workflow_mismatch(tmp_path):
    result, assessment = inputs()

    result["workflow"] = "unexpected"

    with pytest.raises(ValueError):
        build_requirement_mapping(
            result,
            assessment,
            repository(tmp_path),
        )


def test_mapping_integrity(tmp_path):
    result, assessment = inputs()

    mapped = build_requirement_mapping(
        result,
        assessment,
        repository(tmp_path),
    )

    digest = mapped.pop("mapping_sha256")

    assert fingerprint(mapped) == digest


def test_result_fingerprint_changes(tmp_path):
    result, assessment = inputs()
    path = repository(tmp_path)

    first = build_requirement_mapping(
        result, assessment, path
    )

    result["calculated_tco2e"] = "5.00"

    second = build_requirement_mapping(
        result, assessment, path
    )

    assert first["result_sha256"] != second["result_sha256"]
