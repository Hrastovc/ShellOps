"""API smoke tests."""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)


def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_workflows_list_includes_hello_world():
    response = client.get("/api/workflows")
    assert response.status_code == 200
    ids = [item["namespace_id"] for item in response.json()["workflows"]]
    assert "hello_world" in ids
