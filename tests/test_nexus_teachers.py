import pytest

from klod.nexus.teachers import TeacherRegistry, TeacherSpec


def spec(name="teacher-a", capabilities=("general", "coding"), local=True):
    return TeacherSpec(
        teacher_id=name,
        model="local-model",
        base_url="http://127.0.0.1:11434" if local else "https://provider.example",
        provider="ollama" if local else "openai-compatible",
        capabilities=capabilities,
        local=local,
    )


def test_hosted_teacher_requires_https():
    with pytest.raises(ValueError, match="HTTPS"):
        TeacherSpec("remote", "model", "http://provider.example", local=False)


def test_local_teacher_rejects_public_http_endpoint():
    with pytest.raises(ValueError, match="private"):
        TeacherSpec("local", "model", "http://8.8.8.8:11434", provider="ollama", local=True)


def test_registry_selects_by_capability_and_reliability():
    registry = TeacherRegistry(minimum_reliability=0.55)
    registry.register(spec())
    registry.register(spec("teacher-b", ("mathematics",)))
    selected = registry.select("coding", limit=3)
    assert [teacher.teacher_id for teacher in selected] == ["teacher-a"]


def test_registry_reduces_score_and_disables_repeated_failures():
    registry = TeacherRegistry(minimum_reliability=0.55)
    registry.register(spec())
    for _ in range(3):
        registry.record_result("teacher-a", False, 2.0, "timeout")
    assert registry.health("teacher-a").available is False
    assert registry.select("coding") == []
