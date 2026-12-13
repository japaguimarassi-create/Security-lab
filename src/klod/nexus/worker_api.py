from __future__ import annotations

import hmac
import json
import os
import uuid
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from klod.engine import InferenceEngine


MODEL_ID = os.getenv("NEXUS_MODEL_ID", "Qwen/Qwen3-4B-Base")
DEVICE_MAP = os.getenv("NEXUS_DEVICE_MAP", "auto")
MAX_INPUT_TOKENS = int(os.getenv("NEXUS_MAX_INPUT_TOKENS", "8192"))
MAX_NEW_TOKENS = int(os.getenv("NEXUS_MAX_NEW_TOKENS", "1024"))
WORKER_API_KEY = os.getenv("NEXUS_WORKER_API_KEY", "")
STATE_PATH = Path(os.getenv("NEXUS_CONTROLLER_STATE_PATH", "outputs/nexus/controller-state.json"))
engine = InferenceEngine(MODEL_ID, DEVICE_MAP, None, MAX_INPUT_TOKENS)
app = FastAPI(title="NEXUS GPU Inference Worker")


class Message(BaseModel):
    role: str = Field(pattern=r"^(system|user|assistant)$")
    content: str = Field(min_length=1, max_length=50000)


class ChatRequest(BaseModel):
    messages: list[Message] = Field(min_length=1, max_length=64)
    max_tokens: int = Field(default=512, ge=1, le=MAX_NEW_TOKENS)
    temperature: float = Field(default=0.7, ge=0, le=2)
    top_p: float = Field(default=0.9, gt=0, le=1)


def require_worker_key(x_api_key: str | None = Header(default=None)) -> None:
    if not WORKER_API_KEY or not x_api_key or not hmac.compare_digest(x_api_key, WORKER_API_KEY):
        raise HTTPException(status_code=401, detail="Invalid or missing worker API key")


def stable_model() -> tuple[str, str]:
    try:
        state = json.loads(STATE_PATH.read_text(encoding="utf-8"))
        checkpoint = state.get("stable_checkpoint")
        if checkpoint and Path(checkpoint).is_dir():
            return str(Path(checkpoint).resolve()), "stable"
    except (OSError, json.JSONDecodeError, AttributeError):
        pass
    return MODEL_ID, "base"


def controller_state() -> dict[str, Any]:
    try:
        value = json.loads(STATE_PATH.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def status_payload() -> dict[str, Any]:
    target, stage = stable_model()
    state = controller_state()
    metrics = state.get("stable_metrics") or {}
    return {
        "loaded": engine.loaded,
        "loading": engine.status["loading"],
        "model_id": engine.model_id,
        "model_stage": "stable" if engine.model_id == target and stage == "stable" else "base",
        "stable_available": stage == "stable",
        "update_available": engine.model_id != target,
        "target_model_id": target,
        "state": state.get("state", "idle"),
        "cycle_index": int(state.get("cycle_index", 0)),
        "cycle_seconds": int(state.get("cycle_seconds", 3600)),
        "stable_score": metrics.get("overall_score"),
        "non_improving_cycles": int(state.get("non_improving_cycles", 0)),
    }


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.get("/v1/nexus-worker/status", dependencies=[Depends(require_worker_key)])
def worker_status():
    payload = status_payload()
    payload.pop("target_model_id", None)
    return payload



@app.get("/v1/nexus-worker/cycles", dependencies=[Depends(require_worker_key)])
def worker_cycles():
    state = controller_state()
    history = state.get("history", [])
    if not isinstance(history, list):
        history = []
    safe_history = []
    for item in history[-30:]:
        if not isinstance(item, dict):
            continue
        safe_history.append({
            "cycle_id": item.get("cycle_id"),
            "decision": item.get("decision"),
            "elapsed_seconds": item.get("elapsed_seconds"),
            "learning_rate_next": item.get("learning_rate_next"),
            "error": item.get("error"),
            "evaluation": item.get("evaluation"),
        })
    return {
        "state": state.get("state", "idle"),
        "cycle_index": int(state.get("cycle_index", 0)),
        "history": safe_history,
    }

@app.post("/v1/nexus-worker/load", dependencies=[Depends(require_worker_key)])
async def load_model():
    global engine
    target, stage = stable_model()
    if engine.model_id != target:
        engine = InferenceEngine(target, DEVICE_MAP, None, MAX_INPUT_TOKENS)
    if not engine.loaded:
        try:
            await run_in_threadpool(engine.load)
        except Exception as exc:
            raise HTTPException(
                status_code=503,
                detail=f"GPU worker model loading failed: {type(exc).__name__}",
            ) from exc
    return {"loaded": engine.loaded, "model": engine.model_id, "model_stage": stage}


@app.post("/v1/nexus-worker/chat/completions", dependencies=[Depends(require_worker_key)])
async def chat_completions(request: ChatRequest):
    if not engine.loaded:
        raise HTTPException(status_code=503, detail="GPU worker model is not loaded")
    messages = [item.model_dump() for item in request.messages]
    if messages[-1]["role"] != "user":
        raise HTTPException(status_code=422, detail="Last message must be from user")
    try:
        answer, prompt_tokens, completion_tokens = await run_in_threadpool(
            engine.generate,
            messages,
            request.max_tokens,
            request.temperature,
            request.top_p,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="GPU worker inference is unavailable") from exc
    return {
        "id": "nexus-worker-" + uuid.uuid4().hex,
        "object": "chat.completion",
        "model": engine.model_id,
        "choices": [{
            "index": 0,
            "message": {"role": "assistant", "content": answer},
            "finish_reason": "stop",
        }],
        "usage": {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
        },
    }
