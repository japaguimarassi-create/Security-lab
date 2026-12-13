from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml

from klod.nexus.data import prepare_mixed_dataset


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build one mixed NEXUS training stream from approved and licensed records."
    )
    parser.add_argument("--source", action="append", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("data/nexus/training.jsonl"))
    parser.add_argument("--config", type=Path, default=Path("nexus/config/default.yaml"))
    parser.add_argument("--max-examples", type=int, default=20000)
    parser.add_argument("--max-repeats", type=int, default=4)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    config = yaml.safe_load(args.config.read_text(encoding="utf-8"))
    weights = config.get("learning", {}).get("objectives", {})
    result = prepare_mixed_dataset(
        args.source,
        args.output,
        objective_weights=weights,
        max_examples=args.max_examples,
        max_repeats=args.max_repeats,
        seed=args.seed,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
