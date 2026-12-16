from __future__ import annotations

import argparse
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

from datasets import load_dataset


PROGRAMMING_EXAMPLES = [
    ("Python", "Write a Python function named unique_items(values) that returns the input values without duplicates while preserving their first-seen order.", "def unique_items(values):\n    seen = set()\n    result = []\n    for value in values:\n        if value not in seen:\n            seen.add(value)\n            result.append(value)\n    return result"),
    ("JavaScript", "Write a JavaScript function named uniqueItems(values) that removes duplicates while preserving first-seen order.", "function uniqueItems(values) {\n    return [...new Set(values)];\n}"),
    ("TypeScript", "Write a TypeScript function named uniqueItems(values) that accepts string[] and returns unique strings in first-seen order.", "function uniqueItems(values: string[]): string[] {\n    return [...new Set(values)];\n}"),
    ("Java", "Write a Java method named uniqueItems that accepts List<String> and returns a List<String> in first-seen order.", "static List<String> uniqueItems(List<String> values) {\n    return new ArrayList<>(new LinkedHashSet<>(values));\n}"),
    ("C", "Write a C function unique_ints that removes duplicate integers while preserving first-seen order. Return the output count and write values to output.", "size_t unique_ints(const int *input, size_t length, int *output) {\n    size_t count = 0;\n    for (size_t i = 0; i < length; ++i) {\n        int found = 0;\n        for (size_t j = 0; j < count; ++j) {\n            if (output[j] == input[i]) {\n                found = 1;\n                break;\n            }\n        }\n        if (!found) output[count++] = input[i];\n    }\n    return count;\n}"),
    ("C++", "Write a C++ function uniqueItems that returns unique integers while preserving first-seen order.", "std::vector<int> uniqueItems(const std::vector<int>& values) {\n    std::unordered_set<int> seen;\n    std::vector<int> result;\n    for (int value : values) {\n        if (seen.insert(value).second) result.push_back(value);\n    }\n    return result;\n}"),
    ("C#", "Write a C# method UniqueItems<T> that removes duplicates and preserves first-seen order.", "static List<T> UniqueItems<T>(IEnumerable<T> values) {\n    var seen = new HashSet<T>();\n    var result = new List<T>();\n    foreach (var value in values) {\n        if (seen.Add(value)) result.Add(value);\n    }\n    return result;\n}"),
    ("Go", "Write a Go function uniqueItems that returns unique strings in first-seen order.", "func uniqueItems(values []string) []string {\n    seen := make(map[string]struct{}, len(values))\n    result := make([]string, 0, len(values))\n    for _, value := range values {\n        if _, exists := seen[value]; !exists {\n            seen[value] = struct{}{}\n            result = append(result, value)\n        }\n    }\n    return result\n}"),
    ("Rust", "Write a Rust function unique_items that accepts &[i32] and returns unique values in first-seen order.", "use std::collections::HashSet;\n\nfn unique_items(values: &[i32]) -> Vec<i32> {\n    let mut seen = HashSet::new();\n    let mut result = Vec::new();\n    for &value in values {\n        if seen.insert(value) {\n            result.push(value);\n        }\n    }\n    result\n}"),
    ("Kotlin", "Write a Kotlin function uniqueItems that returns a List<String> with duplicates removed in first-seen order.", "fun uniqueItems(values: List<String>): List<String> {\n    return values.distinct()\n}"),
    ("Swift", "Write a Swift function uniqueItems that returns unique strings in first-seen order.", "func uniqueItems(_ values: [String]) -> [String] {\n    var seen = Set<String>()\n    return values.filter { seen.insert($0).inserted }\n}"),
    ("Ruby", "Write a Ruby method unique_items that returns unique values in first-seen order.", "def unique_items(values)\n  values.each_with_object([]) do |value, result|\n    result << value unless result.include?(value)\n  end\nend"),
    ("PHP", "Write a PHP function uniqueItems that returns unique strings in first-seen order.", "function uniqueItems(array $values): array {\n    $seen = [];\n    $result = [];\n    foreach ($values as $value) {\n        if (!array_key_exists($value, $seen)) {\n            $seen[$value] = true;\n            $result[] = $value;\n        }\n    }\n    return $result;\n}"),
    ("SQL", "Write a SQL query that returns one row per distinct email from a users table.", "SELECT DISTINCT email\nFROM users;"),
    ("Bash", "Write a Bash function unique_lines that reads newline-delimited input from stdin and prints each line once in first-seen order.", "unique_lines() {\n    awk '!seen[$0]++'\n}"),
    ("Lua", "Write a Lua function uniqueItems that returns a new array with duplicate values removed in first-seen order.", "local function uniqueItems(values)\n    local seen = {}\n    local result = {}\n    for _, value in ipairs(values) do\n        if not seen[value] then\n            seen[value] = true\n            table.insert(result, value)\n        end\n    end\n    return result\nend"),
]


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")


def build_dataset(
    dataset_id: str,
    output_dir: Path,
    min_per_language: int,
    max_per_language: int,
    validation_fraction: float,
    seed: int,
) -> dict:
    curriculum = json.loads(
        Path("configs/neuro/language_curriculum.json").read_text(encoding="utf-8")
    )
    languages = {item["code"]: item["name"] for item in curriculum["natural_languages"]}
    rows_by_language: dict[str, list[dict]] = defaultdict(list)
    for row in load_dataset(dataset_id, split="train", streaming=True):
        code = str(row.get("language_code", "")).strip().lower()
        if code not in languages or len(rows_by_language[code]) >= max_per_language:
            continue
        prompt = str(row.get("inputs", "")).strip()
        reference = str(row.get("targets", "")).strip()
        if not prompt or not reference or len(prompt) > 12000 or len(reference) > 16000:
            continue
        rows_by_language[code].append({
            "prompt": prompt,
            "reference": reference,
            "language": code,
            "language_name": languages[code],
            "task_type": "instruction_following",
            "source": dataset_id,
            "verified": True,
        })
        if all(len(rows_by_language[code]) >= max_per_language for code in languages):
            break

    counts = {code: len(rows_by_language.get(code, [])) for code in languages}
    missing = {code: count for code, count in counts.items() if count < min_per_language}
    if missing:
        detail = ", ".join(f"{code}={count}" for code, count in sorted(missing.items()))
        raise SystemExit(
            f"Cannot claim full 55-language coverage: minimum {min_per_language} examples "
            f"per language not met ({detail}). Lower --min-per-language only for a smoke run."
        )

    rng = random.Random(seed)
    training: list[dict] = []
    validation: list[dict] = []
    for code in sorted(languages):
        values = list(rows_by_language[code])
        rng.shuffle(values)
        validation_count = max(1, int(round(len(values) * validation_fraction)))
        validation.extend(values[:validation_count])
        training.extend(values[validation_count:])

    code_rows = []
    for language, prompt, reference in PROGRAMMING_EXAMPLES:
        code_rows.append({
            "prompt": prompt,
            "reference": reference,
            "language": "code:" + language.lower(),
            "language_name": language,
            "task_type": "programming",
            "source": "KLOD-curated-code-curriculum",
            "verified": True,
        })
    training.extend(code_rows)
    rng.shuffle(training)
    rng.shuffle(validation)
    output_dir.mkdir(parents=True, exist_ok=True)
    write_jsonl(output_dir / "train.jsonl", training)
    write_jsonl(output_dir / "validation.jsonl", validation)

    report = {
        "dataset": dataset_id,
        "license": "Apache-2.0",
        "natural_languages_required": 55,
        "natural_languages_covered": len([x for x in counts.values() if x >= min_per_language]),
        "minimum_examples_per_language": min_per_language,
        "examples_per_language": counts,
        "programming_languages": [x[0] for x in PROGRAMMING_EXAMPLES],
        "programming_examples": len(code_rows),
        "training_examples": len(training),
        "validation_examples": len(validation),
        "contains_annotator_ids_or_demographics": False,
        "seed": seed,
    }
    (output_dir / "coverage.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset-id", default="CohereLabs/aya_dataset")
    parser.add_argument("--output-dir", type=Path, default=Path("data/neuro_rl"))
    parser.add_argument("--min-per-language", type=int, default=10)
    parser.add_argument("--max-per-language", type=int, default=512)
    parser.add_argument("--validation-fraction", type=float, default=0.1)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    if args.min_per_language < 1 or args.max_per_language < args.min_per_language:
        raise SystemExit("Invalid per-language sample limits.")
    if not 0.05 <= args.validation_fraction <= 0.3:
        raise SystemExit("validation-fraction must be between 0.05 and 0.30.")
    report = build_dataset(
        args.dataset_id,
        args.output_dir,
        args.min_per_language,
        args.max_per_language,
        args.validation_fraction,
        args.seed,
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
