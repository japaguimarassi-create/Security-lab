from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

from klod.nexus.browser_teacher import BrowserTeacherPool, load_browser_teachers_from_environment
from klod.nexus.teacher_pool import TeacherPool, append_pending_candidates
from klod.nexus.teachers import load_registry_from_environment


async def run(args) -> int:
    prompt = sys.stdin.read().strip()
    if not prompt:
        raise SystemExit("Provide the prompt through standard input.")
    messages = [{"role": "user", "content": prompt}]
    registry = load_registry_from_environment()
    result = await TeacherPool(registry, concurrency=args.concurrency).collect(
        messages,
        capability=args.capability,
        max_teachers=args.max_teachers,
        max_tokens=args.max_tokens,
    )
    browser_specs = load_browser_teachers_from_environment()
    browser_result = (
        await BrowserTeacherPool(browser_specs).collect(messages, max_tokens=args.max_tokens)
        if browser_specs else {"answers": [], "failures": [], "selected_count": 0}
    )
    answers = result["answers"] + browser_result["answers"]
    failures = result["failures"] + browser_result["failures"]
    count = append_pending_candidates(args.output, messages, answers, args.capability)
    print(
        f"API teachers: {len(result['answers'])} | "
        f"Chromium teachers: {len(browser_result['answers'])} | "
        f"Failures: {len(failures)} | Pending review: {count}"
    )
    for failure in failures:
        print(f"Teacher {failure['teacher_id']}: {failure['error']}")
    return 0 if count else 2


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Collect API and authorized Chromium teacher demonstrations for review."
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
