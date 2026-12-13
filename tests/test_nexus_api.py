import json

from fastapi import FastAPI
from fastapi.testclient import TestClient

from klod.nexus import api as nexus_api


def client(monkeypatch, tmp_path):
    monkeypatch.setenv("KLOD_API_KEY", "test-key")
    monkeypatch.setattr(nexus_api, "NEXUS_INFERENCE_URL", "")
    monkeypatch.setattr(nexus_api, "NEXUS_LOCAL_INFERENCE", True)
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



class FakeNexusEngine:
    def __init__(self, loaded=False):
        self.model_id = nexus_api.NEXUS_MODEL_ID
        self.loaded = loaded
        self.status = {"loading": False}

    def load(self):
        self.loaded = True

    def generate(self, messages, max_tokens, temperature, top_p):
        return "NEXUS test response", 12, 4


def test_status_reports_actual_nexus_model_state(monkeypatch, tmp_path):
    api_client = client(monkeypatch, tmp_path)
    monkeypatch.setattr(nexus_api, "nexus_engine", FakeNexusEngine(loaded=False))
    response = api_client.get("/v1/nexus/status", headers={"X-API-Key": "test-key"})
    assert response.status_code == 200
    assert response.json()["model_ready"] is False
    assert response.json()["training_mode"] == "full_parameters"


def test_nexus_chat_requires_loaded_model(monkeypatch, tmp_path):
    api_client = client(monkeypatch, tmp_path)
    monkeypatch.setattr(nexus_api, "nexus_engine", FakeNexusEngine(loaded=False))
    response = api_client.post(
        "/v1/nexus/chat/completions",
        headers={"X-API-Key": "test-key"},
        json={"messages": [{"role": "user", "content": "Hello"}]},
    )
    assert response.status_code == 503


def test_nexus_chat_uses_dedicated_engine(monkeypatch, tmp_path):
    api_client = client(monkeypatch, tmp_path)
    monkeypatch.setattr(nexus_api, "nexus_engine", FakeNexusEngine(loaded=True))
    response = api_client.post(
        "/v1/nexus/chat/completions",
        headers={"X-API-Key": "test-key"},
        json={"messages": [{"role": "user", "content": "Hello"}]},
    )
    assert response.status_code == 200
    assert response.json()["choices"][0]["message"]["content"] == "NEXUS test response"
    assert response.json()["model"] == nexus_api.NEXUS_MODEL_ID



def test_teacher_endpoint_includes_configured_chromium_teachers(monkeypatch, tmp_path):
    api_client = client(monkeypatch, tmp_path)
    monkeypatch.setenv(
        "NEXUS_BROWSER_TEACHERS_JSON",
        '[{"teacher_id":"browser-a","model":"web-chat","url":"https://chat.example.com","enabled":true}]',
    )
    response = api_client.get("/v1/nexus/teachers", headers={"X-API-Key": "test-key"})
    assert response.status_code == 200
    teachers = response.json()["teachers"]
    browser = next(item for item in teachers if item["teacher_id"] == "browser-a")
    assert browser["provider"] == "chromium-authorized"
    assert browser["available"] is None



def test_api_reports_remote_gpu_worker_state(monkeypatch, tmp_path):
    api_client = client(monkeypatch, tmp_path)
    monkeypatch.setattr(nexus_api, "NEXUS_INFERENCE_URL", "https://gpu.example")
    monkeypatch.setattr(nexus_api, "NEXUS_WORKER_API_KEY", "worker-secret")
    monkeypatch.setattr(nexus_api, "NEXUS_LOCAL_INFERENCE", False)
    monkeypatch.setattr(nexus_api, "_worker_request", lambda path, method="GET", payload=None: {
        "loaded": True,
        "loading": False,
        "model_id": "stable-checkpoint",
        "model_stage": "stable",
        "stable_available": True,
        "update_available": False,
        "state": "training",
        "cycle_index": 7,
        "cycle_seconds": 3600,
        "stable_score": 72.5,
        "non_improving_cycles": 1,
    })
    response = api_client.get("/v1/nexus/status", headers={"X-API-Key": "test-key"})
    assert response.status_code == 200
    assert response.json()["worker_online"] is True
    assert response.json()["model_stage"] == "stable"
    assert response.json()["model_ready"] is True
    assert response.json()["state"] == "training"
    assert response.json()["cycle_index"] == 7
    assert response.json()["stable_score"] == 72.5


def test_api_forwards_chat_to_remote_gpu_worker(monkeypatch, tmp_path):
    api_client = client(monkeypatch, tmp_path)
    monkeypatch.setattr(nexus_api, "NEXUS_INFERENCE_URL", "https://gpu.example")
    monkeypatch.setattr(nexus_api, "NEXUS_WORKER_API_KEY", "worker-secret")
    monkeypatch.setattr(nexus_api, "NEXUS_LOCAL_INFERENCE", False)
    captured = {}
    def fake_worker(path, method="GET", payload=None):
        captured["path"] = path
        captured["method"] = method
        captured["payload"] = payload
        return {"choices": [{"message": {"role": "assistant", "content": "remote answer"}}]}
    monkeypatch.setattr(nexus_api, "_worker_request", fake_worker)
    response = api_client.post(
        "/v1/nexus/chat/completions",
        headers={"X-API-Key": "test-key"},
        json={"messages": [{"role": "user", "content": "Hello"}]},
    )
    assert response.status_code == 200
    assert captured["path"] == "/v1/nexus-worker/chat/completions"
    assert captured["method"] == "POST"
    assert captured["payload"]["messages"][0]["content"] == "Hello"
    assert response.json()["choices"][0]["message"]["content"] == "remote answer"



def test_api_proxies_remote_cycle_history(monkeypatch, tmp_path):
    api_client = client(monkeypatch, tmp_path)
    monkeypatch.setattr(nexus_api, "NEXUS_INFERENCE_URL", "https://gpu.example")
    monkeypatch.setattr(nexus_api, "NEXUS_WORKER_API_KEY", "worker-secret")
    monkeypatch.setattr(nexus_api, "_worker_request", lambda path, method="GET", payload=None: {
        "state": "stable",
        "cycle_index": 2,
        "history": [{"cycle_id": "cycle-2", "decision": "promoted"}],
    })
    response = api_client.get("/v1/nexus/cycles", headers={"X-API-Key": "test-key"})
    assert response.status_code == 200
    assert response.json()["history"][0]["cycle_id"] == "cycle-2"
