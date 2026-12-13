from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

from klod.nexus.teacher_pool import TeacherPool, append_pending_candidates
from klod.nexus.teachers import load_registry_from_environment


async def run(args) -> int:
    prompt = sys.stdin.read().strip()
    if not prompt:
        raise SystemExit("Provide the prompt through standard input.")
    registry = load_registry_from_environment()
    pool = TeacherPool(registry, concurrency=args.concurrency)
    result = await pool.collect(
        [{"role": "user", "content": prompt}],
        capability=args.capability,
        max_teachers=args.max_teachers,
        max_tokens=args.max_tokens,
    )
    count = append_pending_candidates(
        args.output,
        [{"role": "user", "content": prompt}],
        result["answers"],
        args.capability,
    )
    print(
        f"Selected: {result['selected_count']} | "
        f"Answers: {len(result['answers'])} | "
        f"Failures: {len(result['failures'])} | "
        f"Pending review: {count}"
    )
    for failure in result["failures"]:
        print(f"Teacher {failure['teacher_id']}: {failure['error']}")
    return 0 if count else 2


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Collect independent NEXUS teacher demonstrations for human review."
    )
    parser.add_argument("--capability", default="general")
    parser.add_argument("--max-teachers", type=int, default=4)
    parser.add_argument("--max-tokens", type=int, default=1024)
    parser.add_argument("--concurrency", type=int, default=8)
    parser.add_argument("--output", type=Path, default=Path("data/nexus/teacher_candidates.jsonl"))
    args = parser.parse_args()
    raise SystemExit(asyncio.run(run(args)))


if __name__ == "__main__":
    main()
