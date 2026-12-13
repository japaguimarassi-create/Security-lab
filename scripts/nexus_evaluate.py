from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from klod.nexus.evaluation_runner import aggregate_evaluation, grade_response


def load_examples(path: Path) -> list[dict[str, Any]]:
    examples = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            row = json.loads(line)
            if not isinstance(row, dict):
                raise ValueError(f"{path}:{line_number}: expected an object")
            messages = row.get("messages")
            if not isinstance(messages, list) or not messages:
                prompt = row.get("prompt")
                if not isinstance(prompt, str) or not prompt.strip():
                    raise ValueError(f"{path}:{line_number}: messages or prompt is required")
                messages = [{"role": "user", "content": prompt}]
            if not all(isinstance(item, dict) and item.get("role") in {"system", "user", "assistant"}
                       and isinstance(item.get("content"), str) for item in messages):
                raise ValueError(f"{path}:{line_number}: invalid chat messages")
            if messages[-1].get("role") != "user":
                raise ValueError(f"{path}:{line_number}: final message must be a user prompt")
            grader = row.get("grader")
            if not isinstance(grader, dict):
                grader = {"type": "exact", "expected": row.get("expected")}
            if grader.get("type") == "regex":
                if not isinstance(grader.get("pattern"), str) or not grader["pattern"]:
                    raise ValueError(f"{path}:{line_number}: regex grader needs a pattern")
            elif grader.get("expected") is None:
                raise ValueError(f"{path}:{line_number}: deterministic expected answer is required")
            examples.append({
                "messages": messages,
                "grader": grader,
                "domain": str(row.get("domain") or "general"),
            })
    return examples


def evaluate_checkpoint(
    checkpoint: str,
    dataset_path: Path,
    output_path: Path,
    minimum_examples: int = 200,
    max_new_tokens: int = 256,
    limit: int | None = None,
) -> dict[str, Any]:
    try:
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
    except ImportError as exc:
        raise RuntimeError('Install the model extra with: pip install -e ".[model]"') from exc

    examples = load_examples(dataset_path)
    if limit is not None:
        if limit < 1:
            raise ValueError("limit must be positive")
        examples = examples[:limit]
    tokenizer = AutoTokenizer.from_pretrained(checkpoint, trust_remote_code=False)
    model = AutoModelForCausalLM.from_pretrained(
        checkpoint,
        torch_dtype="auto",
        device_map="auto",
        low_cpu_mem_usage=True,
        trust_remote_code=False,
        use_safetensors=True,
    )
    model.eval()
    results = []
    for index, example in enumerate(examples):
        encoded = tokenizer.apply_chat_template(
            example["messages"],
            tokenize=True,
            add_generation_prompt=True,
            return_tensors="pt",
            return_dict=True,
        )
        input_count = int(encoded["input_ids"].shape[-1])
        device = model.get_input_embeddings().weight.device
        encoded = {
            key: value.to(device) if hasattr(value, "to") else value
            for key, value in encoded.items()
        }
        with torch.inference_mode():
            generated = model.generate(
                **encoded,
                max_new_tokens=max_new_tokens,
                do_sample=False,
                pad_token_id=tokenizer.eos_token_id,
                eos_token_id=tokenizer.eos_token_id,
            )
        response = tokenizer.decode(generated[0][input_count:], skip_special_tokens=True).strip()
        results.append({
            "index": index,
            "domain": example["domain"],
            "correct": grade_response(response, example["grader"]),
        })
    report = aggregate_evaluation(results, minimum_examples=minimum_examples)
    report.update({
        "checkpoint": checkpoint,
        "dataset": str(dataset_path),
        "results": results,
    })
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run deterministic held-out evaluation on a NEXUS checkpoint."
    )
    parser.add_argument("--checkpoint", required=True)
    parser.add_argument("--dataset", type=Path, default=Path("data/eval/nexus_heldout.jsonl"))
    parser.add_argument("--output", type=Path, default=Path("outputs/nexus/evaluation.json"))
    parser.add_argument("--minimum-examples", type=int, default=200)
    parser.add_argument("--max-new-tokens", type=int, default=256)
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    report = evaluate_checkpoint(
        args.checkpoint,
        args.dataset,
        args.output,
        minimum_examples=args.minimum_examples,
        max_new_tokens=args.max_new_tokens,
        limit=args.limit,
    )
    print(json.dumps({key: value for key, value in report.items() if key != "results"},
                     ensure_ascii=False, indent=2))
    raise SystemExit(0 if report["passed"] else 2)


if __name__ == "__main__":
    main()
