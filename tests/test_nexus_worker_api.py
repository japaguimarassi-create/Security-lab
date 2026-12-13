from fastapi import FastAPI
from fastapi.testclient import TestClient

from klod.nexus import worker_api


class FakeEngine:
    def __init__(self, model_id, device_map="auto", adapter_path=None, max_input_tokens=8192):
        self.model_id = model_id
        self.loaded = False
        self.status = {"loading": False}

    def load(self):
        self.loaded = True

    def generate(self, messages, max_tokens, temperature, top_p):
        return "worker answer", 10, 3


def make_client(monkeypatch, tmp_path):
    monkeypatch.setattr(worker_api, "WORKER_API_KEY", "worker-test")
    monkeypatch.setattr(worker_api, "STATE_PATH", tmp_path / "state.json")
    monkeypatch.setattr(worker_api, "InferenceEngine", FakeEngine)
    monkeypatch.setattr(worker_api, "engine", FakeEngine("Qwen/Qwen3-4B-Base"))
    return TestClient(worker_api.app)


def test_worker_requires_private_api_key(monkeypatch, tmp_path):
    client = make_client(monkeypatch, tmp_path)
    response = client.get("/v1/nexus-worker/status")
    assert response.status_code == 401


def test_worker_loads_base_model_when_no_stable_checkpoint(monkeypatch, tmp_path):
    client = make_client(monkeypatch, tmp_path)
    response = client.post("/v1/nexus-worker/load", headers={"X-API-Key": "worker-test"})
    assert response.status_code == 200
    assert response.json()["model_stage"] == "base"


def test_worker_serves_chat_after_loading(monkeypatch, tmp_path):
    client = make_client(monkeypatch, tmp_path)
    headers = {"X-API-Key": "worker-test"}
    client.post("/v1/nexus-worker/load", headers=headers)
    response = client.post(
        "/v1/nexus-worker/chat/completions",
        headers=headers,
        json={"messages": [{"role": "user", "content": "Hello"}]},
    )
    assert response.status_code == 200
    assert response.json()["choices"][0]["message"]["content"] == "worker answer"


def test_worker_selects_promoted_checkpoint(monkeypatch, tmp_path):
    client = make_client(monkeypatch, tmp_path)
    checkpoint = tmp_path / "stable"
    checkpoint.mkdir()
    (tmp_path / "state.json").write_text(
        __import__("json").dumps({"stable_checkpoint": str(checkpoint)}),
        encoding="utf-8",
    )
    monkeypatch.setattr(worker_api, "engine", FakeEngine(str(checkpoint.resolve())))
    response = client.post("/v1/nexus-worker/load", headers={"X-API-Key": "worker-test"})
    assert response.status_code == 200, response.text
    assert response.json()["model_stage"] == "stable"
    assert response.json()["model"] == str(checkpoint.resolve())



def test_worker_status_includes_controller_cycle_state(monkeypatch, tmp_path):
    client = make_client(monkeypatch, tmp_path)
    worker_api.STATE_PATH.write_text(
        __import__("json").dumps({
            "schema_version": 1,
            "state": "training",
            "cycle_index": 4,
            "cycle_seconds": 3600,
            "stable_metrics": {"overall_score": 72.5},
            "non_improving_cycles": 1,
        }),
        encoding="utf-8",
    )
    response = client.get("/v1/nexus-worker/status", headers={"X-API-Key": "worker-test"})
    assert response.status_code == 200
    assert response.json()["state"] == "training"
    assert response.json()["cycle_index"] == 4
    assert response.json()["stable_score"] == 72.5


def test_worker_cycles_exposes_only_safe_history_fields(monkeypatch, tmp_path):
    client = make_client(monkeypatch, tmp_path)
    worker_api.STATE_PATH.write_text(
        __import__("json").dumps({
            "schema_version": 1,
            "state": "stable",
            "cycle_index": 1,
            "history": [{
                "cycle_id": "cycle-1",
                "decision": "promoted",
                "elapsed_seconds": 3600,
                "candidate_checkpoint": "/private/model/path",
                "evaluation": {"overall_score": 75.0},
            }],
        }),
        encoding="utf-8",
    )
    response = client.get("/v1/nexus-worker/cycles", headers={"X-API-Key": "worker-test"})
    assert response.status_code == 200
    assert "candidate_checkpoint" not in response.text
    assert "/private/model/path" not in response.text
