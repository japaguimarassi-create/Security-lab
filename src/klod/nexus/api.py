from __future__ import annotations

import hmac
import json
import os
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException


router = APIRouter()
STATE_PATH = Path(os.getenv("NEXUS_STATE_PATH", "outputs/nexus/controller-state.json"))


def require_nexus_key(x_api_key: str | None = Header(default=None)) -> None:
    configured = os.getenv("KLOD_API_KEY", "")
    if not configured or not x_api_key or not hmac.compare_digest(configured, x_api_key):
        raise HTTPException(status_code=401, detail="Invalid or missing API key")


def _state() -> dict[str, Any]:
    if not STATE_PATH.is_file():
        return {
            "status": "idle",
            "cycle_index": 0,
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


def _teacher_metadata() -> list[dict[str, Any]]:
    raw = os.getenv("NEXUS_TEACHERS_JSON", "[]")
    try:
        entries = json.loads(raw)
    except json.JSONDecodeError:
        raise HTTPException(status_code=503, detail="Teacher configuration is invalid")
    if not isinstance(entries, list):
        raise HTTPException(status_code=503, detail="Teacher configuration must be a JSON array")
    rows = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        rows.append({
            "teacher_id": str(entry.get("teacher_id", "")),
            "model": str(entry.get("model", "")),
            "provider": str(entry.get("provider", "openai-compatible")),
            "capabilities": [str(x) for x in entry.get("capabilities", ["general"])],
            "local": bool(entry.get("local", False)),
            "enabled": bool(entry.get("enabled", True)),
        })
    return rows


@router.get("/status", dependencies=[Depends(require_nexus_key)])
def nexus_status():
    state = _state()
    stable_metrics = state.get("stable_metrics") or {}
    return {
        "name": "NEXUS",
        "model_id": os.getenv("NEXUS_MODEL_ID", "Qwen/Qwen3.5-4B-Base"),
        "target_parameters": 4_000_000_000,
        "training_mode": "full_parameters",
        "cycle_seconds": int(os.getenv("NEXUS_CYCLE_SECONDS", "3600")),
        "state": state.get("status", "idle"),
        "cycle_index": int(state.get("cycle_index", 0)),
        "stable_available": bool(state.get("stable_checkpoint")),
        "stable_score": stable_metrics.get("overall_score"),
        "non_improving_cycles": int(state.get("non_improving_cycles", 0)),
        "teacher_count": len(_teacher_metadata()),
    }


@router.get("/teachers", dependencies=[Depends(require_nexus_key)])
def nexus_teachers():
    return {"teachers": _teacher_metadata()}


@router.get("/cycles", dependencies=[Depends(require_nexus_key)])
def nexus_cycles():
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
        "state": state.get("status", "idle"),
        "cycle_index": int(state.get("cycle_index", 0)),
        "history": safe_history,
    }
