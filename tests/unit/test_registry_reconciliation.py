import pytest

from app.services.blockchain.registry_reconciliation import reconcile


def record(project, status="ACTIVE", vintage=2026):
    return {
        "project_id": project,
        "vintage": vintage,
        "status": status,
    }


def test_duplicate_origin():
    result = reconcile({
        "REGISTRY-A": [record("PROJECT-001")],
        "REGISTRY-B": [record("PROJECT-001")],
    })
    assert result["decision"] == "BLOCK"
    assert result["conflict_count"] == 1


def test_distinct_origins():
    result = reconcile({
        "REGISTRY-A": [record("PROJECT-001")],
        "REGISTRY-B": [record("PROJECT-002")],
    })
    assert result["decision"] == "NO_CONFLICT_FOUND"


def test_retired_origin_cannot_be_reissued():
    result = reconcile({
        "REGISTRY-A": [record("PROJECT-001", "RETIRED")],
        "REGISTRY-B": [record("PROJECT-001")],
    })
    assert result["decision"] == "BLOCK"


def test_different_vintages():
    result = reconcile({
        "REGISTRY-A": [record("PROJECT-001", vintage=2025)],
        "REGISTRY-B": [record("PROJECT-001", vintage=2026)],
    })
    assert result["conflict_count"] == 0


def test_missing_registry():
    with pytest.raises(ValueError):
        reconcile({"REGISTRY-A": []})


def test_invalid_record():
    with pytest.raises(ValueError):
        reconcile({
            "REGISTRY-A": [record("PROJECT-001", "UNKNOWN")],
            "REGISTRY-B": [],
        })
