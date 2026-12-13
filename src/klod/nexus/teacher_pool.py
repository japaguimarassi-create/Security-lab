from __future__ import annotations

import asyncio
import json
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any, Callable

from .teachers import TeacherAnswer, TeacherClient, TeacherRegistry, TeacherSpec


class TeacherPool:
    """Queries independent teachers and records provenance without auto-approving data."""

    def __init__(
        self,
        registry: TeacherRegistry,
        concurrency: int = 8,
        client_factory: Callable[[TeacherSpec], Any] = TeacherClient,
    ) -> None:
        if concurrency < 1 or concurrency > 64:
            raise ValueError("concurrency must be between 1 and 64")
        self.registry = registry
        self.semaphore = asyncio.Semaphore(concurrency)
        self.client_factory = client_factory

    async def collect(
        self,
        messages: list[dict[str, str]],
        capability: str = "general",
        max_teachers: int = 4,
        max_tokens: int = 1024,
        temperature: float = 0.4,
    ) -> dict[str, Any]:
        if not messages or messages[-1].get("role") != "user":
            raise ValueError("The final message must be from the user")
        if max_teachers < 1 or max_teachers > 32:
            raise ValueError("max_teachers must be between 1 and 32")
        selected = self.registry.select(capability, limit=max_teachers)
        if not selected:
            return {"answers": [], "failures": [], "selected_count": 0}

        async def ask(spec: TeacherSpec) -> tuple[TeacherAnswer | None, dict[str, str] | None]:
            async with self.semaphore:
                started = time.monotonic()
                try:
                    client = self.client_factory(spec)
                    answer = await asyncio.wait_for(
                        client.ask(messages, max_tokens=max_tokens, temperature=temperature),
                        timeout=spec.timeout_seconds + 2,
                    )
                    self.registry.record_result(
                        spec.teacher_id, True, time.monotonic() - started
                    )
                    return answer, None
                except Exception as exc:
                    reason = type(exc).__name__
                    self.registry.record_result(
                        spec.teacher_id, False, time.monotonic() - started, reason
                    )
                    return None, {"teacher_id": spec.teacher_id, "error": reason}

        results = await asyncio.gather(*(ask(spec) for spec in selected))
        answers = [answer for answer, _ in results if answer is not None]
        failures = [failure for _, failure in results if failure is not None]
        answers.sort(key=lambda item: self.registry.health(item.teacher_id).reliability, reverse=True)
        return {
            "answers": answers,
            "failures": failures,
            "selected_count": len(selected),
        }


def append_pending_candidates(
    path: Path,
    messages: list[dict[str, str]],
    answers: list[TeacherAnswer],
    capability: str,
) -> int:
    """Persist teacher demonstrations as pending; never silently mark them trainable."""
    if not messages or messages[-1].get("role") != "user":
        raise ValueError("The final message must be from the user")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with path.open("a", encoding="utf-8") as handle:
        for answer in answers:
            conversation = [dict(item) for item in messages]
            conversation.append({"role": "assistant", "content": answer.content})
            record = {
                "schema_version": 1,
                "messages": conversation,
                "domain": capability,
                "objective": "supervised_distillation",
                "teacher": {
                    "teacher_id": answer.teacher_id,
                    "model": answer.model,
                    "provider": answer.provider,
                    "response_id": answer.response_id,
                    "latency_seconds": round(answer.latency_seconds, 4),
                },
                "provenance": {
                    "source_type": "teacher_demonstration",
                    "created_at": answer.created_at,
                    "license_status": "unverified",
                    "provider_terms_review_required": True,
                },
                "review": {
                    "status": "pending",
                    "reviewer": None,
                    "reviewed_at": None,
                },
                "training_eligible": False,
            }
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            count += 1
    return count
