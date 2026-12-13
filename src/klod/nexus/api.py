from __future__ import annotations

import hmac
import json
import os
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from klod.engine import InferenceEngine


router = APIRouter()
STATE_PATH = Path(os.getenv("NEXUS_STATE_PATH", "outputs/nexus/controller-state.json"))
NEXUS_MODEL_ID = os.getenv("NEXUS_MODEL_ID", "Qwen/Qwen3-4B-Base")
NEXUS_MAX_TOKENS = int(os.getenv("NEXUS_MAX_NEW_TOKENS", "1024"))
NEXUS_MAX_INPUT_TOKENS = int(os.getenv("NEXUS_MAX_INPUT_TOKENS", "8192"))
NEXUS_INFERENCE_URL = os.getenv("NEXUS_INFERENCE_URL", "").rstrip("/")
NEXUS_WORKER_API_KEY = os.getenv("NEXUS_WORKER_API_KEY", "")
NEXUS_LOCAL_INFERENCE = os.getenv("NEXUS_LOCAL_INFERENCE", "false").lower() == "true"
NEXUS_WORKER_TIMEOUT = float(os.getenv("NEXUS_WORKER_TIMEOUT_SECONDS", "180"))
nexus_engine = InferenceEngine(
    NEXUS_MODEL_ID,
    os.getenv("NEXUS_DEVICE_MAP", "auto"),
    None,
    NEXUS_MAX_INPUT_TOKENS,
)


class NexusMessage(BaseModel):
    role: str = Field(pattern=r"^(system|user|assistant)$")
    content: str = Field(min_length=1, max_length=50000)


class NexusChatRequest(BaseModel):
    messages: list[NexusMessage] = Field(min_length=1, max_length=64)
    max_tokens: int = Field(default=512, ge=1, le=NEXUS_MAX_TOKENS)
    temperature: float = Field(default=0.7, ge=0, le=2)
    top_p: float = Field(default=0.9, gt=0, le=1)


def require_nexus_key(x_api_key: str | None = Header(default=None)) -> None:
    configured = os.getenv("KLOD_API_KEY", "")
    if not configured or not x_api_key or not hmac.compare_digest(configured, x_api_key):
        raise HTTPException(status_code=401, detail="Invalid or missing API key")


def _state() -> dict[str, Any]:
    if not STATE_PATH.is_file():
        return {
            "state": "idle",
            "cycle_index": 0,
            "cycle_seconds": 3600,
            "stable_checkpoint": None,
            "stable_metrics": None,
            "non_improving_cycles": 0,
            "history": [],
        }
    try:
        value = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        raise HTTPException(status_code=503, detail="NEXUS controller state is unavailable")
    if not isinstance(value, dict) or value.get("schema_version") != 1:
        raise HTTPException(status_code=503, detail="NEXUS controller state has an unsupported schema")
    return value


def _worker_request(
    path: str,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if not NEXUS_INFERENCE_URL or not NEXUS_WORKER_API_KEY:
        raise HTTPException(status_code=503, detail="NEXUS GPU inference worker is not configured")
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = Request(
        NEXUS_INFERENCE_URL + path,
        data=body,
        headers={
            "X-API-Key": NEXUS_WORKER_API_KEY,
            "Content-Type": "application/json",
        },
        method=method,
    )
    try:
        with urlopen(request, timeout=NEXUS_WORKER_TIMEOUT) as response:
            result = json.loads(response.read().decode("utf-8"))
            return result if isinstance(result, dict) else {}
    except HTTPError as exc:
        try:
            detail = json.loads(exc.read().decode("utf-8")).get("detail", "GPU worker request failed")
        except Exception:
            detail = "GPU worker request failed"
        raise HTTPException(status_code=503, detail=str(detail)) from exc
    except (URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=503, detail="NEXUS GPU inference worker is unavailable") from exc


def _teacher_metadata() -> list[dict[str, Any]]:
    rows = []
    for variable, default_provider in (
        ("NEXUS_TEACHERS_JSON", "openai-compatible"),
        ("NEXUS_BROWSER_TEACHERS_JSON", "chromium-authorized"),
    ):
        raw = os.getenv(variable, "[]")
        try:
            entries = json.loads(raw)
        except json.JSONDecodeError:
            raise HTTPException(status_code=503, detail=f"{variable} is invalid")
        if not isinstance(entries, list):
            raise HTTPException(status_code=503, detail=f"{variable} must be a JSON array")
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            rows.append({
                "teacher_id": str(entry.get("teacher_id", "")),
                "model": str(entry.get("model", "")),
                "provider": str(entry.get("provider", default_provider)),
                "capabilities": [str(x) for x in entry.get("capabilities", ["general"])],
                "local": bool(entry.get("local", False)),
                "enabled": bool(entry.get("enabled", True)),
                "available": None,
                "reliability": None,
            })
    return rows


@router.get("/status", dependencies=[Depends(require_nexus_key)])
def nexus_status():
    state = _state()
    stable_metrics = state.get("stable_metrics") or {}
    stable_checkpoint = state.get("stable_checkpoint")
    stable_local = bool(stable_checkpoint and Path(stable_checkpoint).is_dir())

    cycle_state = state.get("state", state.get("status", "idle"))
    cycle_index = int(state.get("cycle_index", 0))
    cycle_seconds = int(state.get("cycle_seconds", os.getenv("NEXUS_CYCLE_SECONDS", "3600")))
    stable_score = stable_metrics.get("overall_score")
    non_improving_cycles = int(state.get("non_improving_cycles", 0))
    worker_online = False
    if NEXUS_INFERENCE_URL:
        try:
            worker = _worker_request("/v1/nexus-worker/status")
            worker_online = True
            model_id = worker.get("model_id", NEXUS_MODEL_ID)
            model_ready = bool(worker.get("loaded"))
            model_loading = bool(worker.get("loading"))
            model_stage = worker.get("model_stage", "base")
            stable_available = bool(worker.get("stable_available"))
            model_update_available = bool(worker.get("update_available"))
            cycle_state = worker.get("state", cycle_state)
            cycle_index = int(worker.get("cycle_index", cycle_index))
            cycle_seconds = int(worker.get("cycle_seconds", cycle_seconds))
            stable_score = worker.get("stable_score", stable_score)
            non_improving_cycles = int(worker.get("non_improving_cycles", non_improving_cycles))
        except HTTPException:
            model_id = NEXUS_MODEL_ID
            model_ready = False
            model_loading = False
            model_stage = "base"
            stable_available = False
            model_update_available = False
    elif NEXUS_LOCAL_INFERENCE:
        local_target = stable_checkpoint if stable_local else NEXUS_MODEL_ID
        model_id = getattr(nexus_engine, "model_id", NEXUS_MODEL_ID)
        model_ready = nexus_engine.loaded
        model_loading = nexus_engine.status["loading"]
        model_stage = "stable" if stable_local and model_id == local_target else "base"
        stable_available = stable_local
        model_update_available = local_target != model_id
        worker_online = True
    else:
        model_id = NEXUS_MODEL_ID
        model_ready = False
        model_loading = False
        model_stage = "base"
        stable_available = stable_local
        model_update_available = stable_local

    return {
        "name": "NEXUS",
        "model_id": model_id,
        "model_ready": model_ready,
        "model_loading": model_loading,
        "model_update_available": model_update_available,
        "model_stage": model_stage,
        "worker_online": worker_online,
        "target_parameters": 4_000_000_000,
        "training_mode": "full_parameters",
        "cycle_seconds": cycle_seconds,
        "state": cycle_state,
        "cycle_index": cycle_index,
        "stable_available": stable_available,
        "stable_score": stable_score,
        "non_improving_cycles": non_improving_cycles,
        "teacher_count": len(_teacher_metadata()),
    }


@router.get("/teachers", dependencies=[Depends(require_nexus_key)])
def nexus_teachers():
    return {"teachers": _teacher_metadata()}


@router.get("/cycles", dependencies=[Depends(require_nexus_key)])
def nexus_cycles():
    if NEXUS_INFERENCE_URL:
        return _worker_request("/v1/nexus-worker/cycles")
    state = _state()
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
        "state": state.get("state", state.get("status", "idle")),
        "cycle_index": int(state.get("cycle_index", 0)),
        "history": safe_history,
    }


@router.post("/models/load", dependencies=[Depends(require_nexus_key)])
async def load_nexus_model():
    if NEXUS_INFERENCE_URL:
        return await run_in_threadpool(
            _worker_request, "/v1/nexus-worker/load", "POST", {}
        )
    if not NEXUS_LOCAL_INFERENCE:
        raise HTTPException(
            status_code=503,
            detail="Configure NEXUS_INFERENCE_URL for a persistent GPU worker or explicitly enable NEXUS_LOCAL_INFERENCE.",
        )
    global nexus_engine
    state = _state()
    stable_checkpoint = state.get("stable_checkpoint")
    selected_model = stable_checkpoint if stable_checkpoint and Path(stable_checkpoint).is_dir() else NEXUS_MODEL_ID
    if getattr(nexus_engine, "model_id", NEXUS_MODEL_ID) != selected_model:
        nexus_engine = InferenceEngine(
            selected_model,
            os.getenv("NEXUS_DEVICE_MAP", "auto"),
            None,
            NEXUS_MAX_INPUT_TOKENS,
        )
    if not nexus_engine.loaded:
        try:
            await run_in_threadpool(nexus_engine.load)
        except Exception as exc:
            raise HTTPException(
                status_code=503,
                detail=f"NEXUS model loading failed: {type(exc).__name__}",
            ) from exc
    return {"loaded": nexus_engine.loaded, "model": getattr(nexus_engine, "model_id", NEXUS_MODEL_ID)}


@router.post("/chat/completions", dependencies=[Depends(require_nexus_key)])
async def nexus_chat(request: NexusChatRequest):
    messages = [item.model_dump() for item in request.messages]
    if messages[-1]["role"] != "user":
        raise HTTPException(status_code=422, detail="Last message must be from user")
    payload = {
        "messages": messages,
        "max_tokens": request.max_tokens,
        "temperature": request.temperature,
        "top_p": request.top_p,
    }
    if NEXUS_INFERENCE_URL:
        return await run_in_threadpool(
            _worker_request,
            "/v1/nexus-worker/chat/completions",
            "POST",
            payload,
        )
    if not NEXUS_LOCAL_INFERENCE:
        raise HTTPException(status_code=503, detail="NEXUS GPU inference worker is not configured")
    if not nexus_engine.loaded:
        raise HTTPException(
            status_code=503,
            detail="NEXUS model is not loaded; call /v1/nexus/models/load",
        )
    try:
        answer, prompt_tokens, completion_tokens = await run_in_threadpool(
            nexus_engine.generate,
            messages,
            request.max_tokens,
            request.temperature,
            request.top_p,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="NEXUS inference is unavailable") from exc
    return {
        "id": "nexus-chatcmpl-" + os.urandom(12).hex(),
        "object": "chat.completion",
        "model": getattr(nexus_engine, "model_id", NEXUS_MODEL_ID),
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
