from __future__ import annotations

import json
import math
import random
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable


ALLOWED_LICENSES = {
    "Apache-2.0",
    "MIT",
    "CC0-1.0",
    "CC-BY-4.0",
}


class DatasetValidationError(ValueError):
    pass


def _read_jsonl(path: Path) -> Iterable[dict[str, Any]]:
    with Path(path).open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise DatasetValidationError(
                    f"{path}:{line_number}: invalid JSON"
                ) from exc
            if not isinstance(row, dict):
                raise DatasetValidationError(f"{path}:{line_number}: row must be an object")
            yield row


def _is_usable(row: dict[str, Any]) -> bool:
    text = row.get("text")
    messages = row.get("messages")
    return (
        isinstance(text, str) and bool(text.strip())
    ) or (
        isinstance(messages, list)
        and len(messages) >= 2
        and all(
            isinstance(item, dict)
            and item.get("role") in {"system", "user", "assistant"}
            and isinstance(item.get("content"), str)
            and item["content"].strip()
            for item in messages
        )
    )


def validate_training_record(row: dict[str, Any]) -> str:
    if not _is_usable(row):
        raise DatasetValidationError("record needs non-empty text or valid chat messages")
    objective = str(row.get("objective", "continued_pretraining"))
    if objective not in {"continued_pretraining", "supervised_distillation"}:
        raise DatasetValidationError(
            f"unsupported objective '{objective}'; this trainer currently optimizes causal LM loss"
        )

    provenance = row.get("provenance")
    if not isinstance(provenance, dict):
        raise DatasetValidationError("record is missing provenance metadata")

    source_type = provenance.get("source_type")
    if source_type == "teacher_demonstration":
        review = row.get("review")
        if (
            not isinstance(review, dict)
            or review.get("status") != "approved"
            or provenance.get("license_status") != "approved"
            or not isinstance(provenance.get("license_reference"), str)
            or not provenance.get("license_reference").strip()
            or row.get("training_eligible") is not True
        ):
            raise DatasetValidationError("teacher demonstrations require content and license approval")
    elif source_type == "licensed_corpus":
        license_id = provenance.get("license")
        attribution = provenance.get("attribution")
        if license_id not in ALLOWED_LICENSES or not isinstance(attribution, str) or not attribution.strip():
            raise DatasetValidationError("corpus record needs an allowlisted license and attribution")
    else:
        raise DatasetValidationError("unsupported or missing provenance source_type")
    return objective


def prepare_mixed_dataset(
    source_paths: list[Path],
    output_path: Path,
    objective_weights: dict[str, float] | None = None,
    domain_weights: dict[str, float] | None = None,
    max_examples: int = 20000,
    max_repeats: int = 4,
    seed: int = 42,
) -> dict[str, Any]:
    if not source_paths:
        raise ValueError("at least one source file is required")
    if max_examples < 1 or max_repeats < 1:
        raise ValueError("max_examples and max_repeats must be positive")

    buckets: dict[str, list[dict[str, Any]]] = defaultdict(list)
    rejected = 0
    for path in source_paths:
        if not Path(path).is_file():
            raise FileNotFoundError(path)
        for row in _read_jsonl(Path(path)):
            try:
                objective = validate_training_record(row)
            except DatasetValidationError:
                rejected += 1
                continue
            buckets[objective].append(row)

    buckets = {key: rows for key, rows in buckets.items() if rows}
    if not buckets:
        raise DatasetValidationError("no approved, licensed and usable training records were found")

    weights = objective_weights or {
        "continued_pretraining": 0.35,
        "supervised_distillation": 0.65,
    }
    normalized = {}
    for objective in buckets:
        weight = float(weights.get(objective, 0.0))
        if weight < 0:
            raise ValueError("objective weights cannot be negative")
        normalized[objective] = weight
    total_weight = sum(normalized.values())
    if total_weight <= 0:
        raise ValueError("available objectives must have a positive combined weight")
    normalized = {key: value / total_weight for key, value in normalized.items()}

    rng = random.Random(seed)
    shuffled = {key: list(rows) for key, rows in buckets.items()}
    for rows in shuffled.values():
        rng.shuffle(rows)
    repeats = {key: [0] * len(rows) for key, rows in shuffled.items()}
    domain_weights = domain_weights or {}
    available = set(shuffled)
    target = min(max_examples, sum(len(rows) for rows in shuffled.values()) * max_repeats)
    mixed: list[dict[str, Any]] = []

    while len(mixed) < target and available:
        choices = [key for key in sorted(available)]
        probabilities = [normalized[key] for key in choices]
        probability_sum = sum(probabilities)
        if probability_sum <= 0:
            probabilities = [1.0 / len(choices)] * len(choices)
        else:
            probabilities = [value / probability_sum for value in probabilities]
        objective = rng.choices(choices, weights=probabilities, k=1)[0]
        rows = shuffled[objective]
        available_indices = [
            index for index, count in enumerate(repeats[objective])
            if count < max_repeats
        ]
        if not available_indices:
            available.remove(objective)
            continue
        row_weights = []
        for index in available_indices:
            domain = str(rows[index].get("domain") or "general")
            weight = float(domain_weights.get(domain, 1.0))
            if not math.isfinite(weight) or weight < 0:
                raise ValueError("domain weights must be finite and non-negative")
            row_weights.append(weight)
        if sum(row_weights) <= 0:
            row_weights = [1.0] * len(available_indices)
        selected_index = rng.choices(available_indices, weights=row_weights, k=1)[0]
        row = dict(rows[selected_index])
        row["objective"] = objective
        row["nexus_mix_seed"] = seed
        mixed.append(row)
        repeats[objective][selected_index] += 1
        if all(count >= max_repeats for count in repeats[objective]):
            available.remove(objective)

    rng.shuffle(mixed)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = output_path.with_suffix(output_path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        for row in mixed:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    temporary.replace(output_path)

    counts: dict[str, int] = defaultdict(int)
    for row in mixed:
        counts[row["objective"]] += 1
    return {
        "output": str(output_path),
        "examples": len(mixed),
        "rejected": rejected,
        "objective_counts": dict(counts),
        "objective_weights": normalized,
        "domain_weights": {str(key): float(value) for key, value in domain_weights.items()},
        "seed": seed,
    }
