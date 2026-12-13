from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


def review_file(source: Path, destination: Path, reviewer: str) -> tuple[int, int]:
    if not reviewer.strip():
        raise ValueError("reviewer must be non-empty")
    approved = rejected = 0
    approved_records = []
    with source.open("r", encoding="utf-8") as input_handle:
        for line_number, line in enumerate(input_handle, 1):
            if not line.strip():
                continue
            record = json.loads(line)
            if record.get("review", {}).get("status") != "pending":
                continue
            print(f"\n[{line_number}] Teacher: {record.get('teacher', {}).get('teacher_id')}")
            for message in record.get("messages", []):
                if message.get("role") in {"user", "assistant"}:
                    print(f"\n{message['role'].upper()}:\n{message['content']}")
            content_ok = input("Is the answer accurate and useful? [y/N] ").strip().lower() == "y"
            terms_ok = input("Have the provider terms and training rights been checked? [y/N] ").strip().lower() == "y"
            license_reference = input("Provider license/terms reference (URL or policy name): ").strip() if terms_ok else ""
            if not content_ok or not terms_ok or not license_reference:
                rejected += 1
                continue
            record["review"] = {
                "status": "approved",
                "reviewer": reviewer,
                "reviewed_at": datetime.now(timezone.utc).isoformat(),
            }
            record["provenance"]["license_status"] = "approved"
            record["provenance"]["license_reference"] = license_reference
            record["training_eligible"] = True
            approved_records.append(record)
            approved += 1
    if approved_records:
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("a", encoding="utf-8") as output_handle:
            for record in approved_records:
                output_handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    return approved, rejected


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Human-review teacher answers and export only approved demonstrations."
    )
    parser.add_argument("--input", type=Path, default=Path("data/nexus/teacher_candidates.jsonl"))
    parser.add_argument("--output", type=Path, default=Path("data/nexus/teacher_approved.jsonl"))
    parser.add_argument("--reviewer", required=True)
    args = parser.parse_args()
    approved, rejected = review_file(args.input, args.output, args.reviewer)
    print(f"Approved: {approved} | Rejected/not approved: {rejected}")


if __name__ == "__main__":
    main()
