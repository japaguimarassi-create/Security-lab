"""Reward contracts for code and multilingual reinforcement learning.

This module defines task scoring and curriculum sampling. It does not claim
that training has occurred; a trainer must supply a model and task environment.
"""
from __future__ import annotations

from dataclasses import dataclass
from random import Random


LANGUAGES_55 = [
    "ar", "bn", "bg", "zh", "hr", "cs", "da", "nl", "en", "et",
    "fi", "fr", "ka", "de", "el", "gu", "he", "hi", "hu", "id",
    "it", "ja", "jv", "kn", "kk", "ko", "lv", "lt", "ms", "ml",
    "mr", "ne", "no", "fa", "pl", "pt", "pa", "ro", "ru", "sr",
    "sk", "sl", "es", "sw", "sv", "tl", "ta", "te", "th", "tr",
    "uk", "ur", "uz", "vi", "yo",
]


@dataclass(frozen=True)
class TaskResult:
    task_type: str
    language: str
    tests_passed: int = 0
    tests_total: int = 0
    exact_match: float = 0.0
    format_valid: bool = True
    safety_valid: bool = True


def reward(result: TaskResult) -> float:
    if not result.safety_valid:
        return -1.0
    if result.task_type == "code":
        if result.tests_total <= 0:
            return -0.25
        return 2.0 * result.tests_passed / result.tests_total - 0.5
    if result.language not in LANGUAGES_55:
        return -0.5
    return (
        0.65 * max(0.0, min(1.0, result.exact_match))
        + 0.2 * float(result.format_valid)
        + 0.15 * float(result.safety_valid)
    )


class BalancedCurriculum:
    def __init__(self, seed: int = 42):
        self.random = Random(seed)
        self.languages = LANGUAGES_55[:]

    def sample(self, count: int) -> list[dict[str, str]]:
        if count < 1:
            return []
        tasks = [{"task_type": "code", "language": "en"}]
        tasks.extend({"task_type": "language", "language": lang} for lang in self.languages)
        return [self.random.choice(tasks) for _ in range(count)]
