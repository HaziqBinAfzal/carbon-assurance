from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app


ROOT = Path(__file__).resolve().parents[2]


def test_blockchain_template_exists():
    template = (
        ROOT / "app/templates/workspace.html"
    ).read_text()

    assert 'id="blockchain-workspace"' in template
    assert 'id="bc-credit-body"' in template
    assert 'id="bc-history-body"' in template
    assert 'id="bc-operation"' in template
    assert 'id="bc-receipts"' in template


def test_blockchain_script_served():
    client = TestClient(app)

    response = client.get("/static/js/blockchain.js")

    assert response.status_code == 200


def test_blockchain_operations_connected():
    source = (
        ROOT / "app/static/js/blockchain.js"
    ).read_text()

    for operation in (
        "approve", "issue", "transfer", "retire"
    ):
        assert f'"{operation}"' in source

    assert "/api/blockchain" in source
    assert "request_id" in source
    assert "/transactions" in source
    assert "/history" in source


def test_blockchain_role_controls_present():
    source = (
        ROOT / "app/static/js/blockchain.js"
    ).read_text()

    assert '"sustainability"' in source
    assert '"verifier"' in source
    assert "currentRole" in source


def test_uncertain_transactions_are_blocked():
    source = (
        ROOT / "app/static/js/blockchain.js"
    ).read_text()

    assert "pendingRequest" in source
    assert "Transaction outcome uncertain" in source


def test_simulation_disclaimer_present():
    template = (
        ROOT / "app/templates/workspace.html"
    ).read_text()

    assert "Ledger transactions are genuine" in template
    assert "Credits do not reduce reported gross emissions" in template
