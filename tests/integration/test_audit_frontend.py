from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app


ROOT = Path(__file__).resolve().parents[2]


def template():
    return (
        ROOT / "app/templates/workspace.html"
    ).read_text()


def script():
    return (
        ROOT / "app/static/js/audit.js"
    ).read_text()


def test_audit_workspace_registered():
    assert 'id="audit-workspace"' in template()
    assert "/static/js/audit.js" in template()


def test_audit_script_served():
    response = TestClient(app).get(
        "/static/js/audit.js"
    )

    assert response.status_code == 200


def test_evidence_actions_connected():
    source = script()

    for value in (
        "/evidence",
        "/signed",
        "/sign",
        "/download",
        "/api/audit/public-key",
    ):
        assert value in source


def test_role_controls_present():
    source = script()

    assert 'role === "auditor"' in source
    assert 'role !== "sustainability"' in source


def test_browser_crypto_verification_present():
    source = script()

    assert "crypto.subtle.digest" in source
    assert "crypto.subtle.verify" in source
    assert "Ed25519" in source
    assert "SHA-256" in source


def test_audit_limitations_displayed():
    assert "independent regulatory assurance" in template()
    assert "Missing evidence" in script()
