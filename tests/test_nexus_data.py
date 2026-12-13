import json
from pathlib import Path

import pytest

from klod.nexus.data import DatasetValidationError, prepare_mixed_dataset


def teacher_record(index):
    return {
        "messages": [
            {"role": "user", "content": f"Question {index}?"},
            {"role": "assistant", "content": f"Answer {index}."},
        ],
        "objective": "supervised_distillation",
        "provenance": {
            "source_type": "teacher_demonstration",
            "license_status": "approved",
            "license_reference": "reviewed provider terms",
        },
        "review": {"status": "approved"},
        "training_eligible": True,
    }


def corpus_record(index):
    return {
        "text": f"Licensed training text {index}.",
        "objective": "continued_pretraining",
        "provenance": {
            "source_type": "licensed_corpus",
            "license": "Apache-2.0",
            "attribution": "Example dataset",
        },
    }


def write_jsonl(path: Path, rows):
    path.write_text(
        "".join(json.dumps(row) + "\n" for row in rows),
        encoding="utf-8",
    )


def test_mixer_keeps_approved_records_and_rejects_pending_teacher_data(tmp_path):
    source = tmp_path / "source.jsonl"
    output = tmp_path / "mixed.jsonl"
    pending = teacher_record(99)
    pending["review"]["status"] = "pending"
    pending["training_eligible"] = False
    write_jsonl(source, [teacher_record(1), corpus_record(1), pending])
    report = prepare_mixed_dataset([source], output, max_examples=20, max_repeats=2)
    rows = [json.loads(line) for line in output.read_text().splitlines()]
    assert report["rejected"] == 1
    assert len(rows) == 4
    assert all(row.get("training_eligible") is not False for row in rows)


def test_mixer_rejects_unapproved_license(tmp_path):
    source = tmp_path / "source.jsonl"
    bad = corpus_record(1)
    bad["provenance"]["license"] = "UNKNOWN"
    write_jsonl(source, [bad])
    with pytest.raises(DatasetValidationError):
        prepare_mixed_dataset([source], tmp_path / "out.jsonl")


def test_mixer_is_reproducible(tmp_path):
    source = tmp_path / "source.jsonl"
    write_jsonl(source, [teacher_record(i) for i in range(4)] + [corpus_record(i) for i in range(4)])
    first = tmp_path / "first.jsonl"
    second = tmp_path / "second.jsonl"
    prepare_mixed_dataset([source], first, max_examples=16, max_repeats=2, seed=7)
    prepare_mixed_dataset([source], second, max_examples=16, max_repeats=2, seed=7)
    assert first.read_text() == second.read_text()
