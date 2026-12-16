import json
from pathlib import Path


def test_curriculum_contains_exactly_55_unique_natural_languages():
    data = json.loads(Path("configs/neuro/language_curriculum.json").read_text(encoding="utf-8"))
    languages = data["natural_languages"]
    codes = [item["code"] for item in languages]
    assert len(languages) == 55
    assert len(codes) == len(set(codes))
    assert len(data["programming_languages"]) >= 10
