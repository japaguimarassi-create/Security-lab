import json

from fastapi import FastAPI
from fastapi.testclient import TestClient

from klod.nexus import api as nexus_api


def client(monkeypatch, tmp_path):
    monkeypatch.setenv("KLOD_API_KEY", "test-key")
    monkeypatch.setenv("NEXUS_TEACHERS_JSON", json.dumps([
        {
            "teacher_id": "local-1", "model": "test-model",
            "base_url": "http://127.0.0.1:11434", "api_key_env": "DO_NOT_RETURN",
            "provider": "ollama", "capabilities": ["general"], "local": True,
        }
    ]))
    monkeypatch.setattr(nexus_api, "STATE_PATH", tmp_path / "state.json")
    app = FastAPI()
    app.include_router(nexus_api.router, prefix="/v1/nexus")
    return TestClient(app)


def test_status_requires_api_key(monkeypatch, tmp_path):
    response = client(monkeypatch, tmp_path).get("/v1/nexus/status")
    assert response.status_code == 401


def test_status_returns_neutral_idle_state(monkeypatch, tmp_path):
    response = client(monkeypatch, tmp_path).get(
        "/v1/nexus/status", headers={"X-API-Key": "test-key"}
    )
    assert response.status_code == 200
    assert response.json()["training_mode"] == "full_parameters"
    assert response.json()["cycle_seconds"] == 3600
    assert response.json()["state"] == "idle"


def test_teacher_endpoint_never_returns_credentials_or_urls(monkeypatch, tmp_path):
    response = client(monkeypatch, tmp_path).get(
        "/v1/nexus/teachers", headers={"X-API-Key": "test-key"}
    )
    assert response.status_code == 200
    text = response.text
    assert "base_url" not in text
    assert "api_key_env" not in text
    assert "127.0.0.1" not in text


def test_cycle_history_is_filtered(monkeypatch, tmp_path):
    api_client = client(monkeypatch, tmp_path)
    nexus_api.STATE_PATH.write_text(json.dumps({
        "schema_version": 1,
        "status": "stable",
        "cycle_index": 2,
        "stable_checkpoint": "/private/path/model",
        "stable_metrics": {"overall_score": 70},
        "non_improving_cycles": 0,
        "history": [{
            "cycle_id": "nexus-1", "decision": "promoted",
            "candidate_checkpoint": "/private/path/candidate",
            "elapsed_seconds": 3600, "evaluation": {"overall_score": 70},
        }],
    }), encoding="utf-8")
    response = api_client.get("/v1/nexus/cycles", headers={"X-API-Key": "test-key"})
    assert response.status_code == 200
    assert "candidate_checkpoint" not in response.text
    assert "/private/path" not in response.text
