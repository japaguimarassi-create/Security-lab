import argparse
import ast
import json
import re
from pathlib import Path

import yaml
from datasets import load_dataset
from peft import LoraConfig
from transformers import AutoTokenizer
from trl import GRPOConfig, GRPOTrainer

from klod.training import load_training_model


def _completion_text(value):
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "\n".join(str(item.get("content", "")) if isinstance(item, dict) else str(item) for item in value)
    if isinstance(value, dict):
        return str(value.get("content", ""))
    return str(value)


def _normalize(value):
    return " ".join(value.strip().split())


def exact_reference_reward(completions, reference, **kwargs):
    return [1.0 if _normalize(_completion_text(output)) == _normalize(str(target)) else -0.25
            for output, target in zip(completions, reference)]


def nonempty_response_reward(completions, **kwargs):
    return [0.1 if _completion_text(output).strip() else -0.2 for output in completions]


def _extract_python_code(text):
    fence = chr(96) * 3
    pattern = re.escape(fence) + r"(?:python|py)?\s*(.*?)" + re.escape(fence)
    match = re.search(pattern, text, flags=re.IGNORECASE | re.DOTALL)
    return match.group(1).strip() if match else text.strip()


def python_syntax_reward(completions, language, task_type, **kwargs):
    rewards = []
    for output, lang, task in zip(completions, language, task_type):
        if str(lang).lower() not in {"python", "py"} or str(task).lower() not in {"programming", "code", "debugging"}:
            rewards.append(None)
            continue
        try:
            ast.parse(_extract_python_code(_completion_text(output)))
            rewards.append(0.2)
        except SyntaxError:
            rewards.append(-0.2)
    return rewards


def validate_dataset(path, require_all):
    if not path.is_file():
        raise SystemExit(f"RL dataset not found: {path}. Prepare reviewed JSONL examples first.")
    curriculum = json.loads(Path("configs/neuro/language_curriculum.json").read_text(encoding="utf-8"))
    expected = {item["code"] for item in curriculum["natural_languages"]}
    seen = set()
    count = 0
    with path.open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise SystemExit(f"{path}:{line_number}: invalid JSON: {exc}") from exc
            for key in ("prompt", "reference", "language", "task_type"):
                if not row.get(key):
                    raise SystemExit(f"{path}:{line_number}: missing required field '{key}'")
            language = str(row["language"])
            if language not in expected:
                raise SystemExit(f"{path}:{line_number}: unsupported language code '{language}'")
            seen.add(language)
            count += 1
    missing = sorted(expected - seen)
    if require_all and missing:
        raise SystemExit("55-language run blocked; missing verified examples: " + ", ".join(missing))
    if count < 20:
        raise SystemExit("At least 20 reviewed, verifiable examples are required.")
    return count


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=Path("configs/neuro/rl_training.yaml"))
    args = parser.parse_args()
    cfg = yaml.safe_load(args.config.read_text(encoding="utf-8"))
    dataset_path = Path(cfg["dataset_path"])
    example_count = validate_dataset(dataset_path, bool(cfg.get("require_all_55_languages", True)))

    dataset = load_dataset("json", data_files=str(dataset_path), split="train")
    model_id = str(cfg["base_model"])
    model, precision = load_training_model(model_id, bool(cfg.get("load_in_4bit", True)), True)
    tokenizer = AutoTokenizer.from_pretrained(model_id)
    tokenizer.padding_side = "left"
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    lora = cfg["lora"]
    peft_config = LoraConfig(
        r=int(lora["rank"]),
        lora_alpha=int(lora["alpha"]),
        lora_dropout=float(lora["dropout"]),
        target_modules=list(lora["target_modules"]),
        task_type="CAUSAL_LM",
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
        beta=float(cfg.get("beta", 0.04)),
        temperature=float(cfg.get("temperature", 0.8)),
        bf16=bool(precision["bf16"]),
        fp16=bool(precision["cuda"] and not precision["bf16"]),
        use_cpu=not bool(precision["cuda"]),
        gradient_checkpointing=True,
        logging_steps=10,
        save_strategy="steps",
        save_steps=100,
        save_total_limit=3,
        report_to="none",
        remove_unused_columns=False,
        seed=42,
    )
    trainer = GRPOTrainer(
        model=model,
        args=training_args,
        train_dataset=dataset,
        reward_funcs=[exact_reference_reward, nonempty_response_reward, python_syntax_reward],
        processing_class=tokenizer,
        peft_config=peft_config,
    )
    trainer.train()
    trainer.save_model(cfg["output_dir"])
    tokenizer.save_pretrained(cfg["output_dir"])
    summary = {
        "base_model": model_id,
        "output_dir": cfg["output_dir"],
        "examples": example_count,
        "global_step": int(trainer.state.global_step),
        "precision": precision,
        "method": "GRPO",
        "natural_language_count": 55,
        "code_execution_performed": False,
    }
    output = Path(cfg["output_dir"]) / "neuro_rl_training_summary.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
