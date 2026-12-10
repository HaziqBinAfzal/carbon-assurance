from fastapi.testclient import TestClient
from app.main import app



def test_workspace_html(authorized_client):
    response = authorized_client.get("/")
    assert response.status_code == 200
    assert "Reporting workspace" in response.text
    assert 'id="period"' in response.text
    assert 'id="finding-list"' in response.text


def test_stylesheet(authorized_client):
    response = authorized_client.get("/static/css/workspace.css")
    assert response.status_code == 200
    assert "text/css" in response.headers["content-type"]


def test_javascript(authorized_client):
    response = authorized_client.get("/static/js/workspace.js")
    assert response.status_code == 200
    assert "loadPeriod" in response.text
    assert "renderFindings" in response.text


def test_workspace_data_dependencies(authorized_client):
    for path in [
        "/api/companies",
        "/api/periods",
        "/api/factors",
        "/api/periods/2026-11/inventory",
        "/api/periods/2026-11/evidence",
        "/api/periods/2026-11/findings",
    ]:
        assert authorized_client.get(path).status_code == 200
