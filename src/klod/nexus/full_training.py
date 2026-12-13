from __future__ import annotations

import json
import math
import os
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class FullTrainingConfig:
    model_id: str
    dataset_path: Path
    output_dir: Path
    expected_parameters: int = 4_000_000_000
    parameter_tolerance: float = 0.20
    cycle_seconds: int = 3600
    max_sequence_length: int = 4096
    per_device_batch_size: int = 1
    gradient_accumulation_steps: int = 16
    learning_rate: float = 1e-5
    weight_decay: float = 0.1
    warmup_ratio: float = 0.03
    max_grad_norm: float = 1.0
    checkpoint_interval_seconds: int = 600
    save_steps: int = 50
    seed: int = 42
    mixed_precision: str = "bf16"
    use_fsdp: bool = True
    allow_cpu_for_smoke: bool = False

    def validate(self) -> None:
        if not self.model_id:
            raise ValueError("model_id is required")
        if self.expected_parameters < 1:
            raise ValueError("expected_parameters must be positive")
        if not 0 <= self.parameter_tolerance < 1:
            raise ValueError("parameter_tolerance must be in [0, 1)")
        if self.cycle_seconds < 60:
            raise ValueError("cycle_seconds must be at least 60")
        if self.max_sequence_length < 128:
            raise ValueError("max_sequence_length must be at least 128")
        if self.per_device_batch_size < 1 or self.gradient_accumulation_steps < 1:
            raise ValueError("batch size and gradient accumulation must be positive")
        if not 0 < self.learning_rate <= 1e-3:
            raise ValueError("learning_rate must be in (0, 0.001]")
        if not 0 <= self.weight_decay <= 1:
            raise ValueError("weight_decay must be in [0, 1]")
        if not 0 < self.warmup_ratio < 0.5:
            raise ValueError("warmup_ratio must be in (0, 0.5)")
        if self.mixed_precision not in {"bf16", "fp16", "fp32"}:
            raise ValueError("mixed_precision must be bf16, fp16 or fp32")
        if not self.dataset_path.is_file():
            raise FileNotFoundError(f"Training dataset not found: {self.dataset_path}")


def _format_row(row: dict[str, Any], tokenizer) -> str:
    if isinstance(row.get("text"), str) and row["text"].strip():
        return row["text"].strip()
    messages = row.get("messages")
    if isinstance(messages, list) and messages:
        return tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=False)
    raise ValueError("Every training example must contain non-empty text or messages")


def train_full_parameter_cycle(
    config: FullTrainingConfig,
    resume_from_checkpoint: str | None = None,
) -> dict[str, Any]:
    """Run one uninterrupted mixed-stream full-parameter training window."""
    config.validate()
    try:
        import torch
        from datasets import Dataset, load_dataset
        from transformers import (
            AutoModelForCausalLM,
            AutoTokenizer,
            Trainer,
            TrainerCallback,
            TrainingArguments,
        )
    except ImportError as exc:
        raise RuntimeError(
            'Install the training extra with: pip install -e ".[training]"'
        ) from exc

    distributed = int(os.getenv("WORLD_SIZE", "1")) > 1
    cuda_available = torch.cuda.is_available()
    if not cuda_available and not config.allow_cpu_for_smoke:
        raise RuntimeError(
            "Full-parameter 4B training requires accelerator hardware; "
            "CPU mode is permitted only for explicitly enabled smoke tests."
        )
    if config.use_fsdp and distributed and not cuda_available:
        raise RuntimeError("FSDP training requires CUDA workers in this configuration")

    precision = config.mixed_precision
    use_bf16 = precision == "bf16" and cuda_available and torch.cuda.is_bf16_supported()
    use_fp16 = precision == "fp16" and cuda_available
    if precision == "bf16" and cuda_available and not use_bf16:
        use_fp16 = True
    torch_dtype = (
        torch.bfloat16 if use_bf16 else
        torch.float16 if use_fp16 else
        torch.float32
    )

    tokenizer = AutoTokenizer.from_pretrained(config.model_id, trust_remote_code=False)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    raw = load_dataset("json", data_files=str(config.dataset_path), split="train")
    if len(raw) < 2:
        raise ValueError("At least two training examples are required")
    formatted = raw.map(
        lambda row: {"_nexus_text": _format_row(row, tokenizer)},
        desc="Formatting NEXUS mixed training stream",
    )
    formatted = formatted.filter(lambda row: bool(row["_nexus_text"].strip()))
    if len(formatted) < 2:
        raise ValueError("Training stream contains no usable examples")

    def tokenize_batch(batch):
        return tokenizer(
            batch["_nexus_text"],
            truncation=True,
            max_length=config.max_sequence_length,
            padding=False,
        )

    tokenized = formatted.map(
        tokenize_batch,
        batched=True,
        remove_columns=formatted.column_names,
        desc="Tokenizing NEXUS training stream",
    )

    model = AutoModelForCausalLM.from_pretrained(
        config.model_id,
        torch_dtype=torch_dtype,
        low_cpu_mem_usage=True,
        trust_remote_code=False,
        use_safetensors=True,
    )
    model.config.use_cache = False
    if hasattr(model, "gradient_checkpointing_enable"):
        model.gradient_checkpointing_enable()
    if hasattr(model, "enable_input_require_grads"):
        model.enable_input_require_grads()

    total_parameters = sum(parameter.numel() for parameter in model.parameters())
    if cuda_available:
        world_size = int(os.getenv("WORLD_SIZE", "1"))
        shard_factor = world_size if config.use_fsdp and distributed else 1
        required_gib = estimate_full_parameter_memory_gib(
            total_parameters, shard_factor=shard_factor
        )
        free_bytes, total_bytes = torch.cuda.mem_get_info()
        free_gib = free_bytes / (1024 ** 3)
        if required_gib > free_gib:
            raise RuntimeError(
                f"Insufficient free GPU memory for full-parameter training: "
                f"estimated {required_gib:.2f} GiB required, {free_gib:.2f} GiB free "
                f"on this worker (world size {world_size})."
            )
    trainable_parameters = 0
    for parameter in model.parameters():
        parameter.requires_grad_(True)
        if parameter.requires_grad:
            trainable_parameters += parameter.numel()
    if total_parameters < 1 or trainable_parameters != total_parameters:
        raise RuntimeError("Full-parameter preflight failed: not all model weights are trainable")
    if total_parameters < 1_000_000_000:
        raise RuntimeError(
            f"Configured model has only {total_parameters:,} parameters; "
            "the NEXUS full-training target is a multi-billion-parameter model."
        )
    relative_error = abs(total_parameters - config.expected_parameters) / config.expected_parameters
    if relative_error > config.parameter_tolerance:
        raise RuntimeError(
            f"Loaded model has {total_parameters:,} parameters, outside the configured "
            f"{config.expected_parameters:,} target tolerance of {config.parameter_tolerance:.0%}."
        )

    class CycleBudgetCallback(TrainerCallback):
        def __init__(self):
            self.deadline = 0.0
            self.last_checkpoint = 0.0

        def on_train_begin(self, args, state, control, **kwargs):
            now = time.monotonic()
            self.deadline = now + config.cycle_seconds
            self.last_checkpoint = now
            return control

        def on_step_end(self, args, state, control, **kwargs):
            now = time.monotonic()
            if now - self.last_checkpoint >= config.checkpoint_interval_seconds:
                control.should_save = True
                self.last_checkpoint = now
            if now >= self.deadline:
                control.should_save = True
                control.should_training_stop = True
            return control

    output_dir = config.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    fsdp = "full_shard auto_wrap" if config.use_fsdp and distributed else ""
    fsdp_config = None
    if fsdp:
        layer_classes = {
            module.__class__.__name__
            for module in model.modules()
            if hasattr(module, "self_attn")
            and (hasattr(module, "mlp") or hasattr(module, "feed_forward"))
        }
        if not layer_classes:
            raise RuntimeError(
                "FSDP auto-wrap could not identify transformer decoder layers in this model"
            )
        fsdp_config = {
            "use_orig_params": True,
            "transformer_layer_cls_to_wrap": sorted(layer_classes),
            "limit_all_gathers": True,
        }

    train_args = TrainingArguments(
        output_dir=str(output_dir),
        num_train_epochs=10000,
        max_steps=-1,
        per_device_train_batch_size=config.per_device_batch_size,
        gradient_accumulation_steps=config.gradient_accumulation_steps,
        learning_rate=config.learning_rate,
        weight_decay=config.weight_decay,
        warmup_ratio=config.warmup_ratio,
        lr_scheduler_type="cosine",
        max_grad_norm=config.max_grad_norm,
        bf16=use_bf16,
        fp16=use_fp16,
        use_cpu=not cuda_available,
        gradient_checkpointing=True,
        save_strategy="steps",
        save_steps=config.save_steps,
        save_total_limit=3,
        logging_steps=5,
        report_to=[],
        dataloader_num_workers=2 if cuda_available else 0,
        dataloader_pin_memory=bool(cuda_available),
        ddp_find_unused_parameters=False if distributed else None,
        fsdp=fsdp,
        fsdp_config=fsdp_config,
        seed=config.seed,
        remove_unused_columns=True,
    )
    class CausalPaddingCollator:
        def __call__(self, features):
            batch = tokenizer.pad(features, padding=True, return_tensors="pt")
            labels = batch["input_ids"].clone()
            labels[batch["attention_mask"] == 0] = -100
            batch["labels"] = labels
            return batch

    trainer = Trainer(
        model=model,
        args=train_args,
        train_dataset=tokenized,
        data_collator=CausalPaddingCollator(),
        callbacks=[CycleBudgetCallback()],
    )

    started = time.monotonic()
    train_result = trainer.train(resume_from_checkpoint=resume_from_checkpoint)
    elapsed = time.monotonic() - started
    trainer.save_model(str(output_dir / "candidate"))
    tokenizer.save_pretrained(str(output_dir / "candidate"))
    metrics = {
        "model_id": config.model_id,
        "training_mode": "full_parameters",
        "total_parameters": total_parameters,
        "trainable_parameters": trainable_parameters,
        "trainable_fraction": trainable_parameters / total_parameters,
        "training_examples": len(tokenized),
        "elapsed_seconds": round(elapsed, 2),
        "cycle_seconds": config.cycle_seconds,
        "optimizer_steps": int(trainer.state.global_step),
        "precision": "bf16" if use_bf16 else "fp16" if use_fp16 else "fp32",
        "distributed_world_size": int(os.getenv("WORLD_SIZE", "1")),
        "training_loss": getattr(train_result, "training_loss", None),
        "config": asdict(config),
        "log_history": trainer.state.log_history[-50:],
    }
    metrics["config"]["dataset_path"] = str(config.dataset_path)
    metrics["config"]["output_dir"] = str(config.output_dir)
    metrics_path = output_dir / "cycle_metrics.json"
    metrics_path.write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2, default=str) + "\n",
        encoding="utf-8",
    )
    return metrics


def estimate_full_parameter_memory_gib(parameter_count: int, bytes_per_parameter: int = 2,
                                       optimizer_bytes_per_parameter: int = 8,
                                       gradient_bytes_per_parameter: int = 2,
                                       activation_reserve_gib: float = 12.0,
                                       shard_factor: int = 1) -> float:
    if parameter_count <= 0 or min(bytes_per_parameter, optimizer_bytes_per_parameter,
                                   gradient_bytes_per_parameter, shard_factor) <= 0:
        raise ValueError("Parameter count and memory factors must be positive")
    if not math.isfinite(activation_reserve_gib) or activation_reserve_gib < 0:
        raise ValueError("activation_reserve_gib must be finite and non-negative")
    model = parameter_count * bytes_per_parameter
    optimizer = parameter_count * optimizer_bytes_per_parameter
    gradients = parameter_count * gradient_bytes_per_parameter
    gib = (model + optimizer + gradients) / (1024 ** 3 * shard_factor) + activation_reserve_gib
    return round(gib, 2)
