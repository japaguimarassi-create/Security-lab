import argparse
import json
from pathlib import Path

import yaml

from klod.nexus.full_training import FullTrainingConfig, train_full_parameter_cycle


def main():
    parser = argparse.ArgumentParser(description="Run one NEXUS full-parameter training cycle.")
    parser.add_argument("--config", type=Path, default=Path("nexus/config/default.yaml"))
    parser.add_argument("--dataset", type=Path, default=Path("data/nexus/training.jsonl"))
    parser.add_argument("--output", type=Path, default=Path("outputs/nexus/candidate"))
    parser.add_argument("--resume")
    args = parser.parse_args()

    raw = yaml.safe_load(args.config.read_text(encoding="utf-8"))
    student = raw["student"]
    learning = raw["learning"]
    optimization = raw["optimization"]
    config = FullTrainingConfig(
        model_id=student["model_id"],
        dataset_path=args.dataset,
        output_dir=args.output,
        expected_parameters=int(student.get("expected_parameters", 4_000_000_000)),
        parameter_tolerance=float(student.get("parameter_tolerance", 0.20)),
        cycle_seconds=int(learning["cycle_seconds"]),
        max_sequence_length=int(student["max_sequence_length"]),
        per_device_batch_size=int(optimization.get("per_device_batch_size", 1)),
        gradient_accumulation_steps=int(optimization.get("gradient_accumulation_steps", 16)),
        learning_rate=float(optimization["learning_rate"]),
        weight_decay=float(optimization["weight_decay"]),
        warmup_ratio=float(optimization["warmup_ratio"]),
        max_grad_norm=float(optimization["gradient_clip_norm"]),
        checkpoint_interval_seconds=int(optimization["checkpoint_interval_minutes"]) * 60,
        mixed_precision=str(optimization["mixed_precision"]),
        use_fsdp=str(optimization["distributed_backend"]).lower() == "fsdp",
    )
    metrics = train_full_parameter_cycle(config, resume_from_checkpoint=args.resume)
    print(json.dumps(metrics, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
