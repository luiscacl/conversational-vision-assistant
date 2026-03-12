from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_root_returns_ok() -> None:
    """GET / returns app info."""
    resp = client.get("/")
    assert resp.status_code == 200
    data = resp.json()
    assert "name" in data
    assert "status" in data
    assert data["status"] == "ok"
    assert "health" in data


def test_health_live_returns_alive() -> None:
    """GET /health/live returns liveness."""
    resp = client.get("/health/live")
    assert resp.status_code == 200
    data = resp.json()
    assert data.get("status") == "alive"
    assert "timestamp" in data


def test_health_ready_returns_components() -> None:
    """GET /health/ready returns readiness with components."""
    resp = client.get("/health/ready")
    assert resp.status_code in (200, 503)
    data = resp.json()
    assert "status" in data
    assert "components" in data
    assert "api" in data["components"]
    assert "transcription_provider" in data["components"]
    assert "vision_provider" in data["components"]
