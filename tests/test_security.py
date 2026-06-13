"""API security tests."""

from __future__ import annotations

import os

from fastapi.testclient import TestClient

import backend.main as main_module
from backend.config import ShellOpsConfig, load_config


def test_api_key_required_when_configured(monkeypatch):
    config = load_config()
    config.api_key = "test-secret"
    monkeypatch.setattr(main_module, "config", config)
    monkeypatch.setattr(main_module.engine, "config", config)

    client = TestClient(main_module.app)
    denied = client.get("/api/workflows")
    assert denied.status_code == 401

    allowed = client.get("/api/workflows", headers={"X-ShellOps-Key": "test-secret"})
    assert allowed.status_code == 200


def test_health_without_api_key_when_configured(monkeypatch):
    config = load_config()
    config.api_key = "test-secret"
    monkeypatch.setattr(main_module, "config", config)

    client = TestClient(main_module.app)
    response = client.get("/api/health")
    assert response.status_code == 200
