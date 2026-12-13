import json

from scripts.nexus_review_teachers import review_file


def test_review_requires_content_and_terms_approval(tmp_path, monkeypatch):
    source = tmp_path / "pending.jsonl"
    destination = tmp_path / "approved.jsonl"
    record = {
        "messages": [
            {"role": "user", "content": "Question"},
            {"role": "assistant", "content": "Answer"},
        ],
        "teacher": {"teacher_id": "teacher-a"},
        "provenance": {"license_status": "unverified"},
        "review": {"status": "pending"},
        "training_eligible": False,
    }
    source.write_text(json.dumps(record) + "\n", encoding="utf-8")
    replies = iter(["y", "n"])
    monkeypatch.setattr("builtins.input", lambda _: next(replies))
    approved, rejected = review_file(source, destination, "reviewer-a")
    assert approved == 0
    assert rejected == 1
    assert not destination.exists()


def test_review_exports_approved_record(tmp_path, monkeypatch):
    source = tmp_path / "pending.jsonl"
    destination = tmp_path / "approved.jsonl"
    record = {
        "messages": [
            {"role": "user", "content": "Question"},
            {"role": "assistant", "content": "Answer"},
        ],
        "teacher": {"teacher_id": "teacher-a"},
        "provenance": {"license_status": "unverified"},
        "review": {"status": "pending"},
        "training_eligible": False,
    }
    source.write_text(json.dumps(record) + "\n", encoding="utf-8")
    replies = iter(["y", "y", "https://provider.example/terms"])
    monkeypatch.setattr("builtins.input", lambda _: next(replies))
    approved, rejected = review_file(source, destination, "reviewer-a")
    exported = json.loads(destination.read_text(encoding="utf-8").splitlines()[0])
    assert approved == 1
    assert rejected == 0
    assert exported["training_eligible"] is True
    assert exported["provenance"]["license_status"] == "approved"
    assert exported["provenance"]["license_reference"] == "https://provider.example/terms"
    assert exported["review"]["reviewer"] == "reviewer-a"
