from __future__ import annotations

import asyncio
import ipaddress
import json
import os
import socket
import time
from dataclasses import dataclass, field
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen


class TeacherError(RuntimeError):
    pass


def _is_loopback_or_private(host: str) -> bool:
    normalized = host.strip("[]").lower()
    if normalized in {"localhost", "host.docker.internal"} or normalized.endswith(".local"):
        return True
    try:
        address = ipaddress.ip_address(normalized)
        return address.is_loopback or address.is_private or address.is_link_local
    except ValueError:
        return False


@dataclass(frozen=True)
class TeacherSpec:
    teacher_id: str
    model: str
    base_url: str
    provider: str = "openai-compatible"
    capabilities: tuple[str, ...] = ("general",)
    api_key_env: str | None = None
    local: bool = False
    enabled: bool = True
    timeout_seconds: int = 90

    def __post_init__(self) -> None:
        if not self.teacher_id or not self.model:
            raise ValueError("teacher_id and model are required")
        if self.provider not in {"openai-compatible", "ollama"}:
            raise ValueError("Unsupported teacher provider")
        if not 5 <= self.timeout_seconds <= 300:
            raise ValueError("timeout_seconds must be between 5 and 300")
        parsed = urlparse(self.base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("base_url must be an absolute HTTP(S) URL")
        if parsed.username or parsed.password:
            raise ValueError("Credentials must not be embedded in base_url")
        if self.local:
            if parsed.scheme != "http" or not _is_loopback_or_private(parsed.hostname):
                raise ValueError("Local teachers must use HTTP on loopback/private hosts")
        elif parsed.scheme != "https":
            raise ValueError("Hosted teachers must use HTTPS")


@dataclass
class TeacherHealth:
    reliability: float = 0.75
    successes: int = 0
    failures: int = 0
    latency_seconds: float = 0.0
    last_error: str | None = None
    available: bool = True


@dataclass(frozen=True)
class TeacherAnswer:
    teacher_id: str
    model: str
    content: str
    latency_seconds: float
    created_at: float
    provider: str
    capabilities: tuple[str, ...]
    response_id: str | None = None


class TeacherRegistry:
    def __init__(self, minimum_reliability: float = 0.55) -> None:
        if not 0 <= minimum_reliability <= 1:
            raise ValueError("minimum_reliability must be between 0 and 1")
        self.minimum_reliability = minimum_reliability
        self._specs: dict[str, TeacherSpec] = {}
        self._health: dict[str, TeacherHealth] = {}

    def register(self, spec: TeacherSpec) -> None:
        if spec.teacher_id in self._specs:
            raise ValueError(f"Teacher already registered: {spec.teacher_id}")
        self._specs[spec.teacher_id] = spec
        self._health[spec.teacher_id] = TeacherHealth()

    def get(self, teacher_id: str) -> TeacherSpec:
        try:
            return self._specs[teacher_id]
        except KeyError as exc:
            raise TeacherError(f"Unknown teacher: {teacher_id}") from exc

    def health(self, teacher_id: str) -> TeacherHealth:
        self.get(teacher_id)
        return self._health[teacher_id]

    def list_teachers(self) -> list[dict[str, Any]]:
        rows = []
        for teacher_id, spec in self._specs.items():
            health = self._health[teacher_id]
            rows.append({
                "teacher_id": teacher_id,
                "model": spec.model,
                "provider": spec.provider,
                "capabilities": list(spec.capabilities),
                "local": spec.local,
                "enabled": spec.enabled,
                "reliability": round(health.reliability, 4),
                "successes": health.successes,
                "failures": health.failures,
                "latency_seconds": round(health.latency_seconds, 3),
                "available": health.available,
                "last_error": health.last_error,
            })
        return rows

    def select(self, capability: str, limit: int = 4) -> list[TeacherSpec]:
        if limit < 1:
            raise ValueError("limit must be positive")
        candidates = []
        for teacher_id, spec in self._specs.items():
            health = self._health[teacher_id]
            supports = capability in spec.capabilities or "general" in spec.capabilities
            if spec.enabled and health.available and supports and health.reliability >= self.minimum_reliability:
                candidates.append((health.reliability, -health.latency_seconds, spec))
        candidates.sort(key=lambda item: (item[0], item[1]), reverse=True)
        return [item[2] for item in candidates[:limit]]

    def record_result(self, teacher_id: str, success: bool, latency_seconds: float,
                      error: str | None = None) -> None:
        health = self.health(teacher_id)
        health.latency_seconds = max(0.0, latency_seconds)
        if success:
            health.successes += 1
            health.reliability = min(1.0, health.reliability * 0.85 + 0.15)
            health.last_error = None
            health.available = True
        else:
            health.failures += 1
            health.reliability = max(0.0, health.reliability * 0.8)
            health.last_error = (error or "provider_error")[:240]
            if health.failures >= 3:
                health.available = False


class TeacherClient:
    def __init__(self, spec: TeacherSpec) -> None:
        self.spec = spec

    def _request(self, messages: list[dict[str, str]], max_tokens: int,
                 temperature: float) -> tuple[str, str | None]:
        spec = self.spec
        if not messages or messages[-1].get("role") != "user":
            raise ValueError("The final teacher message must be from the user")
        if not 1 <= max_tokens <= 8192 or not 0 <= temperature <= 2:
            raise ValueError("Invalid generation parameters")
        if spec.provider == "ollama":
            endpoint = spec.base_url.rstrip("/") + "/api/chat"
            payload = {"model": spec.model, "messages": messages, "stream": False,
                       "options": {"num_predict": max_tokens, "temperature": temperature}}
        else:
            root = spec.base_url.rstrip("/")
            endpoint = root + ("/chat/completions" if root.endswith("/v1") else "/v1/chat/completions")
            payload = {"model": spec.model, "messages": messages,
                       "max_tokens": max_tokens, "temperature": temperature}
        body = json.dumps(payload).encode("utf-8")
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        api_key = os.getenv(spec.api_key_env, "") if spec.api_key_env else ""
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        request = Request(endpoint, data=body, headers=headers, method="POST")
        try:
            with urlopen(request, timeout=spec.timeout_seconds) as response:
                data = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            detail = exc.read(1024).decode("utf-8", errors="replace")
            raise TeacherError(f"Teacher provider returned HTTP {exc.code}: {detail}") from exc
        except (URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            raise TeacherError(f"Teacher request failed: {type(exc).__name__}") from exc
        try:
            if spec.provider == "ollama":
                content = data["message"]["content"]
                response_id = data.get("created_at")
            else:
                choice = data["choices"][0]
                content = choice["message"]["content"]
                response_id = data.get("id")
        except (KeyError, IndexError, TypeError) as exc:
            raise TeacherError("Teacher response did not match the expected schema") from exc
        if not isinstance(content, str) or not content.strip():
            raise TeacherError("Teacher returned an empty answer")
        return content.strip(), str(response_id) if response_id else None

    async def ask(self, messages: list[dict[str, str]], max_tokens: int = 1024,
                  temperature: float = 0.4) -> TeacherAnswer:
        started = time.monotonic()
        try:
            content, response_id = await asyncio.to_thread(
                self._request, messages, max_tokens, temperature)
        except Exception:
            raise
        return TeacherAnswer(
            teacher_id=self.spec.teacher_id,
            model=self.spec.model,
            content=content,
            latency_seconds=time.monotonic() - started,
            created_at=time.time(),
            provider=self.spec.provider,
            capabilities=self.spec.capabilities,
            response_id=response_id,
        )


def load_registry_from_environment() -> TeacherRegistry:
    raw = os.getenv("NEXUS_TEACHERS_JSON", "[]")
    try:
        entries = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError("NEXUS_TEACHERS_JSON must contain valid JSON") from exc
    if not isinstance(entries, list):
        raise ValueError("NEXUS_TEACHERS_JSON must be a JSON array")
    registry = TeacherRegistry(float(os.getenv("NEXUS_MIN_TEACHER_RELIABILITY", "0.55")))
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("Every teacher entry must be an object")
        registry.register(TeacherSpec(
            teacher_id=str(entry["teacher_id"]),
            model=str(entry["model"]),
            base_url=str(entry["base_url"]),
            provider=str(entry.get("provider", "openai-compatible")),
            capabilities=tuple(str(x) for x in entry.get("capabilities", ["general"])),
            api_key_env=str(entry["api_key_env"]) if entry.get("api_key_env") else None,
            local=bool(entry.get("local", False)),
            enabled=bool(entry.get("enabled", True)),
            timeout_seconds=int(entry.get("timeout_seconds", 90)),
        ))
    return registry
