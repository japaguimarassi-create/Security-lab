from __future__ import annotations

import argparse
import ast
import json
import re
from collections import Counter
from pathlib import Path

import torch
import yaml
from datasets import load_dataset
from peft import LoraConfig, get_peft_model
from transformers import AutoTokenizer
from trl import GRPOConfig, GRPOTrainer

from klod.neuro.bridge import NeuroConditionedCausalLM
from klod.neuro.graph_data import discover_graph_maps, load_graph_collection
from klod.neuro.model import NestedConnectomeEncoder
from klod.training import load_training_model


def completion_text(value):
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "\n".join(str(x.get("content", "")) if isinstance(x, dict) else str(x) for x in value)
    if isinstance(value, dict):
        return str(value.get("content", ""))
    return str(value)


def tokens(value):
    return re.findall(r"\w+|[^\w\s]", value.casefold(), flags=re.UNICODE)


def reference_f1_reward(completions, reference, **kwargs):
    rewards = []
    for output, target in zip(completions, reference):
        predicted = Counter(tokens(completion_text(output)))
        expected = Counter(tokens(str(target)))
        overlap = sum((predicted & expected).values())
        precision = overlap / max(1, sum(predicted.values()))
        recall = overlap / max(1, sum(expected.values()))
        rewards.append(0.0 if precision + recall == 0 else 2 * precision * recall / (precision + recall))
    return rewards


def nonempty_response_reward(completions, **kwargs):
    return [0.1 if completion_text(x).strip() else -0.2 for x in completions]


def python_syntax_reward(completions, language, task_type, **kwargs):
    rewards = []
    for output, lang, task in zip(completions, language, task_type):
        if str(lang).lower() != "code:python" or str(task).lower() != "programming":
            rewards.append(0.0)
            continue
        text = completion_text(output)
        fence = chr(96) * 3
        match = re.search(re.escape(fence) + r"(?:python|py)?\s*(.*?)" + re.escape(fence), text, re.I | re.S)
        source = match.group(1).strip() if match else text.strip()
        try:
            ast.parse(source)
            rewards.append(0.2)
        except SyntaxError:
            rewards.append(-0.2)
    return rewards


def validate_dataset(path: Path, minimum: int) -> dict:
    curriculum = json.loads(Path("configs/neuro/language_curriculum.json").read_text(encoding="utf-8"))
    expected_languages = {x["code"] for x in curriculum["natural_languages"]}
    expected_code = {"code:" + x.lower() for x in curriculum["programming_languages"]}
    natural = Counter()
    code = Counter()
    total = 0
    if not path.is_file():
        raise SystemExit(f"Training data not found: {path}. Run scripts/prepare_neuro_rl_data.py.")
    with path.open(encoding="utf-8") as stream:
        for line_no, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise SystemExit(f"{path}:{line_no}: invalid JSON: {exc}") from exc
            for key in ("prompt", "reference", "language", "task_type"):
                if not row.get(key):
                    raise SystemExit(f"{path}:{line_no}: missing {key}")
            lang = str(row["language"])
            if lang in expected_languages:
                natural[lang] += 1
            elif lang in expected_code:
                code[lang] += 1
            else:
                raise SystemExit(f"{path}:{line_no}: unsupported language ID {lang}")
            if row.get("verified") is not True:
                raise SystemExit(f"{path}:{line_no}: source row is not marked verified")
            total += 1
    missing_natural = {x: natural[x] for x in expected_languages if natural[x] < minimum}
    missing_code = {x: code[x] for x in expected_code if code[x] < 1}
    if missing_natural or missing_code:
        raise SystemExit(
            "Training blocked; incomplete curriculum. "
            + repr({"natural_languages": missing_natural, "programming_languages": missing_code})
        )
    if total < 500:
        raise SystemExit(f"Dataset has {total} rows; at least 500 are required.")
    return {
        "total_examples": total,
        "natural_language_count": len(natural),
        "programming_language_count": len(code),
        "natural_language_examples": dict(sorted(natural.items())),
        "programming_examples": dict(sorted(code.items())),
    }


def evaluate(model, tokenizer, rows, limit: int, max_new_tokens: int, preset: str) -> dict:
    model.eval()
    scores = []
    exact = []
    for row in rows[:limit]:
        encoded = tokenizer(str(row["prompt"]), return_tensors="pt")
        encoded = {k: v.to(model.device) for k, v in encoded.items()}
        with torch.inference_mode():
            output = model.generate(
                **encoded,
                neural_preset=preset,
                max_new_tokens=max_new_tokens,
                do_sample=False,
                pad_token_id=tokenizer.eos_token_id,
                eos_token_id=tokenizer.eos_token_id,
            )
        answer = tokenizer.decode(output[0, encoded["input_ids"].shape[-1]:], skip_special_tokens=True)
        left, right = Counter(tokens(answer)), Counter(tokens(str(row["reference"])))
        overlap = sum((left & right).values())
        precision = overlap / max(1, sum(left.values()))
        recall = overlap / max(1, sum(right.values()))
        scores.append(0.0 if precision + recall == 0 else 2 * precision * recall / (precision + recall))
        exact.append(" ".join(answer.split()) == " ".join(str(row["reference"]).split()))
    model.train()
    return {
        "examples": min(limit, len(rows)),
        "mean_token_f1": sum(scores) / max(1, len(scores)),
        "exact_match_rate": sum(exact) / max(1, len(exact)),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=Path("configs/neuro/rl_training.yaml"))
    args = parser.parse_args()
    cfg = yaml.safe_load(args.config.read_text(encoding="utf-8"))
    report = validate_dataset(
        Path(cfg["dataset_path"]),
        int(cfg.get("minimum_examples_per_language", 10)),
    )
    validation_path = Path(cfg.get("validation_path", "data/neuro_rl/validation.jsonl"))
    if not validation_path.is_file():
        raise SystemExit(f"Validation set not found: {validation_path}")

    train_data = load_dataset("json", data_files=str(cfg["dataset_path"]), split="train")
    validation_data = list(load_dataset("json", data_files=str(validation_path), split="train"))

    graph_root = Path(cfg.get("graph_root", "data/neuro/graphs"))
    map_ids = discover_graph_maps(cfg["catalog_path"], graph_root)
    checkpoint_path = Path(cfg["neuro_encoder_checkpoint"])
    if not checkpoint_path.is_file():
        raise SystemExit(f"Pretrained neural encoder missing: {checkpoint_path}")
    checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=False)
    if list(checkpoint["map_ids"]) != map_ids:
        raise SystemExit("Imported connectome map order differs from encoder checkpoint; rebuild and pretrain.")

    graphs = load_graph_collection(
        map_ids,
        graph_root,
        max_nodes_per_map=int(cfg.get("graph_max_nodes", 10000)),
        max_edges_per_map=int(cfg.get("graph_max_edges", 100000)),
        seed=int(cfg.get("seed", 42)),
        device="cpu",
    )
    encoder = NestedConnectomeEncoder(
        map_ids=map_ids,
        input_dim=int(checkpoint["input_dim"]),
        hidden_dim=int(checkpoint["hidden_dim"]),
        preset_names=list(checkpoint["preset_names"]),
    )
    encoder.load_state_dict(checkpoint["encoder_state"])

    model_id = str(cfg["base_model"])
    base_model, precision = load_training_model(
        model_id,
        bool(cfg.get("load_in_4bit", True)),
        gradient_checkpointing=True,
    )
    lora = cfg["lora"]
    language_model = get_peft_model(
        base_model,
        LoraConfig(
            r=int(lora["rank"]),
            lora_alpha=int(lora["alpha"]),
            lora_dropout=float(lora["dropout"]),
            target_modules=list(lora["target_modules"]),
            task_type="CAUSAL_LM",
        ),
    )
    tokenizer = AutoTokenizer.from_pretrained(model_id, trust_remote_code=False)
    tokenizer.padding_side = "left"
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    model = NeuroConditionedCausalLM(
        base_model=language_model,
        neuro_encoder=encoder,
        graphs=graphs,
        default_preset=str(cfg.get("default_preset", "executive_cortex")),
    )

    training_args = GRPOConfig(
        output_dir=str(cfg["output_dir"]),
        max_prompt_length=int(cfg["max_prompt_length"]),
        max_completion_length=int(cfg["max_completion_length"]),
        num_generations=int(cfg["num_generations"]),
        per_device_train_batch_size=int(cfg["per_device_train_batch_size"]),
        gradient_accumulation_steps=int(cfg["gradient_accumulation_steps"]),
        learning_rate=float(cfg["learning_rate"]),
        num_train_epochs=float(cfg["num_train_epochs"]),
        max_steps=int(cfg.get("max_steps", -1)),
        beta=float(cfg.get("beta", 0.0)),
        temperature=float(cfg.get("temperature", 0.8)),
        bf16=bool(precision["bf16"]),
        fp16=bool(precision["cuda"] and not precision["bf16"]),
        use_cpu=not bool(precision["cuda"]),
        gradient_checkpointing=True,
        logging_steps=int(cfg.get("logging_steps", 10)),
        save_strategy="steps",
        save_steps=int(cfg.get("save_steps", 50)),
        save_total_limit=int(cfg.get("save_total_limit", 3)),
        report_to="none",
        remove_unused_columns=False,
        seed=int(cfg.get("seed", 42)),
    )
    trainer = GRPOTrainer(
        model=model,
        args=training_args,
        train_dataset=train_data,
        reward_funcs=[reference_f1_reward, nonempty_response_reward, python_syntax_reward],
        processing_class=tokenizer,
    )
    trainer.train()
    trained = trainer.accelerator.unwrap_model(trainer.model)
    output_dir = Path(cfg["output_dir"])
    output_dir.mkdir(parents=True, exist_ok=True)
    trained.save_pretrained(output_dir)
    tokenizer.save_pretrained(output_dir)
    tokenizer.save_pretrained(output_dir / "language_adapter")

    evaluation = evaluate(
        trained,
        tokenizer,
        validation_data,
        int(cfg.get("evaluation_examples", 275)),
        int(cfg.get("evaluation_max_new_tokens", 192)),
        str(cfg.get("default_preset", "executive_cortex")),
    )
    summary = {
        "base_model": model_id,
        "output_dir": str(output_dir),
        "training": report,
        "graph_map_ids": map_ids,
        "neural_preset": str(cfg.get("default_preset", "executive_cortex")),
        "method": "GRPO",
        "precision": precision,
        "global_step": int(trainer.state.global_step),
        "evaluation": evaluation,
        "joint_language_and_connectome_encoder_training": True,
        "generated_code_execution": False,
    }
    (output_dir / "neuro_rl_training_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
