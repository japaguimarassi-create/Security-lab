from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path
from typing import Any

import yaml

from klod.nexus.controller import ContinuousController
from klod.nexus.data import prepare_mixed_dataset
from klod.nexus.evaluation_runner import evaluate_checkpoint
from klod.nexus.full_training import FullTrainingConfig, train_full_parameter_cycle


def load_config(path: Path) -> dict[str, Any]:
    config = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(config, dict):
        raise ValueError("NEXUS configuration must be a YAML object")
    return config


def run(args) -> list[dict[str, Any]]:
    config = load_config(args.config)
    student = config["student"]
    learning = config["learning"]
    optimization = config["optimization"]
    evaluation = config["evaluation"]
    output_root = args.output_root.resolve()
    output_root.mkdir(parents=True, exist_ok=True)

    controller = ContinuousController(
        state_path=output_root / "controller-state.json",
        cycle_seconds=int(learning["cycle_seconds"]),
        learning_rate=float(optimization["learning_rate"]),
        minimum_improvement=float(evaluation.get("minimum_improvement", 0.05)),
        max_domain_regression=float(evaluation.get("max_domain_regression_points", 2.0)),
        max_non_improving_cycles=int(optimization.get("max_consecutive_non_improving_cycles", 5)),
        minimum_absolute_score=float(evaluation.get("minimum_overall_score", 50.0)),
        minimum_domain_score=float(evaluation.get("minimum_domain_score", 25.0)),
        minimum_examples=int(evaluation["minimum_examples"]),
    )

    def train(seconds: int, controls: dict[str, Any]) -> str:
        cycle_dir = output_root / "cycles" / controls["cycle_id"]
        cycle_dir.mkdir(parents=True, exist_ok=True)
        dataset_path = cycle_dir / "mixed-training.jsonl"
        mix_report = prepare_mixed_dataset(
            args.source,
            dataset_path,
            objective_weights=controls.get("objective_weights") or learning.get("objectives"),
            domain_weights=controls.get("domain_weights"),
            max_examples=args.max_examples,
            max_repeats=args.max_repeats,
            seed=int(optimization.get("seed", 42)) + int(controls["cycle_id"].split("-")[1]),
        )
        model_id = controls.get("resume_from_checkpoint") or student["model_id"]
        train_config = FullTrainingConfig(
            model_id=str(model_id),
            dataset_path=dataset_path,
            output_dir=cycle_dir / "training",
            expected_parameters=int(student.get("expected_parameters", 4_000_000_000)),
            parameter_tolerance=float(student.get("parameter_tolerance", 0.20)),
            cycle_seconds=seconds,
            max_sequence_length=int(student["max_sequence_length"]),
            per_device_batch_size=int(optimization.get("per_device_batch_size", 1)),
            gradient_accumulation_steps=int(optimization.get("gradient_accumulation_steps", 16)),
            learning_rate=float(controls["learning_rate"]),
            weight_decay=float(optimization["weight_decay"]),
            warmup_ratio=float(optimization["warmup_ratio"]),
            max_grad_norm=float(optimization["gradient_clip_norm"]),
            checkpoint_interval_seconds=int(optimization["checkpoint_interval_minutes"]) * 60,
            mixed_precision=str(optimization["mixed_precision"]),
            use_fsdp=str(optimization["distributed_backend"]).lower() == "fsdp",
        )
        metrics = train_full_parameter_cycle(train_config)
        (cycle_dir / "mix-report.json").write_text(
            json.dumps(mix_report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        for checkpoint in (cycle_dir / "training").glob("checkpoint-*"):
            if checkpoint.is_dir():
                shutil.rmtree(checkpoint)
        return str((cycle_dir / "training" / "candidate").resolve())

    def evaluate(candidate: str, stable: str | None) -> dict[str, Any]:
        cycle_dir = Path(candidate).parents[1]
        report_path = cycle_dir / "evaluation.json"
        report = evaluate_checkpoint(
            candidate,
            args.heldout,
            report_path,
            minimum_examples=int(evaluation["minimum_examples"]),
            max_new_tokens=args.eval_max_tokens,
        )
        return {key: value for key, value in report.items() if key != "results"}

    def promote(candidate: str) -> None:
        manifest = {
            "checkpoint": str(Path(candidate).resolve()),
            "model_id": str(student["model_id"]),
            "training_mode": "full_parameters",
            "promoted": True,
        }
        temporary = output_root / "stable-checkpoint.json.tmp"
        temporary.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        temporary.replace(output_root / "stable-checkpoint.json")

    def rollback(stable: str | None) -> None:
        marker = {
            "stable_checkpoint_preserved": stable,
            "candidate_rejected": True,
        }
        (output_root / "last-rollback.json").write_text(
            json.dumps(marker, indent=2) + "\n",
            encoding="utf-8",
        )

    def after_cycle(result: dict[str, Any]) -> None:
        print(json.dumps(result, ensure_ascii=False, default=str))
        keep_count = max(1, int(config.get("storage", {}).get("keep_last_checkpoints", 5)))
        cycles_root = output_root / "cycles"
        if not cycles_root.is_dir():
            return
        cycle_dirs = sorted(
            (item for item in cycles_root.iterdir() if item.is_dir()),
            key=lambda item: item.stat().st_mtime,
            reverse=True,
        )
        keep = set(cycle_dirs[:keep_count])
        stable = controller.status().get("stable_checkpoint")
        if stable:
            stable_cycle = Path(stable).parents[1]
            keep.add(stable_cycle)
        for cycle_dir in cycle_dirs:
            if cycle_dir not in keep:
                shutil.rmtree(cycle_dir, ignore_errors=True)

    return controller.run_forever(
        train_fn=train,
        evaluate_fn=evaluate,
        promote_fn=promote,
        rollback_fn=rollback,
        max_cycles=args.max_cycles,
        stop_requested=lambda: args.stop_file.exists(),
        on_cycle=after_cycle,
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run NEXUS continuous full-parameter training in repeated 60-minute cycles."
    )
    parser.add_argument("--config", type=Path, default=Path("nexus/config/default.yaml"))
    parser.add_argument("--source", type=Path, action="append", required=True)
    parser.add_argument("--heldout", type=Path, default=Path("data/eval/nexus_heldout.jsonl"))
    parser.add_argument("--output-root", type=Path, default=Path("outputs/nexus"))
    parser.add_argument("--max-examples", type=int, default=20000)
    parser.add_argument("--max-repeats", type=int, default=4)
    parser.add_argument("--eval-max-tokens", type=int, default=256)
    parser.add_argument("--max-cycles", type=int)
    parser.add_argument("--stop-file", type=Path, default=Path("outputs/nexus/STOP"))
    args = parser.parse_args()
    results = run(args)
    print(json.dumps({
        "cycles_run": len(results),
        "last_decision": results[-1]["decision"] if results else None,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
