import argparse
import json
from pathlib import Path

from klod.nexus.evaluation import compare_evaluations, gate_to_dict


def main():
    parser = argparse.ArgumentParser(description="Compare a NEXUS candidate with its stable checkpoint.")
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--stable", type=Path)
    parser.add_argument("--minimum-examples", type=int, default=200)
    parser.add_argument("--minimum-improvement", type=float, default=0.05)
    parser.add_argument("--max-domain-regression", type=float, default=2.0)
    args = parser.parse_args()

    candidate = json.loads(args.candidate.read_text(encoding="utf-8"))
    stable = json.loads(args.stable.read_text(encoding="utf-8")) if args.stable else None
    gate = compare_evaluations(
        candidate,
        stable,
        minimum_examples=args.minimum_examples,
        minimum_improvement=args.minimum_improvement,
        max_domain_regression=args.max_domain_regression,
    )
    print(json.dumps(gate_to_dict(gate), ensure_ascii=False, indent=2))
    raise SystemExit(0 if gate.passed else 2)


if __name__ == "__main__":
    main()
