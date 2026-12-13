import asyncio
import json
from pathlib import Path

import pytest

from klod.nexus.teacher_pool import TeacherPool, append_pending_candidates
from klod.nexus.teachers import TeacherAnswer, TeacherRegistry, TeacherSpec


def make_spec(name):
    return TeacherSpec(
        teacher_id=name,
        model="test-model",
        base_url="http://127.0.0.1:11434",
        provider="ollama",
        local=True,
    )


class FakeClient:
    def __init__(self, spec):
        self.spec = spec

    async def ask(self, messages, max_tokens=1024, temperature=0.4):
        return TeacherAnswer(
            teacher_id=self.spec.teacher_id,
            model=self.spec.model,
            content="Verified-looking candidate, still pending review.",
            latency_seconds=0.01,
            created_at=1000.0,
            provider=self.spec.provider,
            capabilities=self.spec.capabilities,
            response_id="fake-response",
        )


def test_pool_queries_multiple_teachers_and_updates_health():
    async def exercise():
        registry = TeacherRegistry()
        registry.register(make_spec("teacher-a"))
        registry.register(make_spec("teacher-b"))
        pool = TeacherPool(registry, client_factory=FakeClient)
        result = await pool.collect([{"role": "user", "content": "Explain gravity."}])
        assert len(result["answers"]) == 2
        assert result["failures"] == []
        assert registry.health("teacher-a").successes == 1

    asyncio.run(exercise())


def test_pool_rejects_invalid_conversation():
    async def exercise():
        pool = TeacherPool(TeacherRegistry(), client_factory=FakeClient)
        with pytest.raises(ValueError):
            await pool.collect([{"role": "assistant", "content": "not a prompt"}])

    asyncio.run(exercise())


def test_candidates_are_saved_pending_and_not_training_eligible(tmp_path: Path):
    answer = TeacherAnswer(
        teacher_id="teacher-a",
        model="model-a",
        content="A candidate answer.",
        latency_seconds=0.2,
        created_at=1000.0,
        provider="ollama",
        capabilities=("general",),
        response_id="response-a",
    )
    output = tmp_path / "candidates.jsonl"
    count = append_pending_candidates(
        output, [{"role": "user", "content": "Question?"}], [answer], "general"
    )
    record = json.loads(output.read_text(encoding="utf-8").splitlines()[0])
    assert count == 1
    assert record["review"]["status"] == "pending"
    assert record["training_eligible"] is False
    assert record["provenance"]["license_status"] == "unverified"
    assert record["messages"][-1]["role"] == "assistant"
