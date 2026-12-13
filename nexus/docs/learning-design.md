# NEXUS continuous learning design

## One mixed learning stream

NEXUS does not run a fixed sequence of subject-specific training phases. It builds one continuously shuffled stream from licensed pretraining material and reviewed teacher demonstrations. Sampling weights adapt to measured weaknesses, data quality, uncertainty and regression signals.

The objective mixture in the default YAML is an initial experiment, not a universal optimum. It must be tuned through controlled comparisons and recorded with each checkpoint.

## Student model

The initial student is Qwen3-4B-Base: a text-only causal language model with 4.0B parameters and Apache-2.0 licensing. Qwen3.5-4B-Base is not used as the default because its vision encoder makes the complete multimodal checkpoint larger than the requested 4B target.

## Teacher roles

Teachers provide candidate demonstrations and, where explicitly supported, token-level probabilities. Each record stores provider/model identity, timestamp, prompt, response, task tags, source/license metadata, reviewer state and a content hash. Teacher agreement is a signal, not proof of correctness. Cross-check factual claims and execute code in a restricted test environment before accepting it as training data.

Browser automation is a fallback for interfaces whose terms and account permissions authorize it. It must not bypass authentication, rate limits, paywalls or provider controls.

## Full-parameter requirement

The student is loaded without quantization and without PEFT wrapping. Gradients update the base model parameters. The training manifest records trainable parameter count and verifies that it is close to the model's full parameter count. If only adapters are trainable, the run must fail its preflight check.

Use BF16/FP16 where supported, activation checkpointing, optimizer-state sharding and FSDP/DeepSpeed ZeRO when needed. These reduce memory pressure; they do not make full-parameter training free or guarantee that a particular accelerator fits the model.

## Sixty-minute cycle

A cycle is a single uninterrupted time budget for the mixed training stream. The trainer continues until the cycle deadline, saving recoverable checkpoints at the configured interval. The controller evaluates the resulting candidate against a fixed held-out set and the last promoted checkpoint. It promotes only when the quality gate passes; otherwise it restores the stable checkpoint and updates the next run's sampling and optimizer controls.

There are no fixed internal subject phases. Periodic checkpoint writes are recovery points, not training phases.

## Learning methods

- Continued causal-language-model training builds broad distributional competence.
- Supervised distillation transfers reviewed teacher demonstrations.
- The current executable trainer uses one causal-language-model loss over the mixed stream. Preference optimization (DPO) and verifiable reward learning (GRPO/RLVR) remain disabled until their dedicated loss implementations, data contracts and evaluation tests are integrated; they must never be represented as active merely because preference or reward metadata exists.
- Replay preserves earlier competencies and reduces catastrophic forgetting.

A method is enabled only when its data contract and loss implementation are present. The controller must never silently label ordinary SFT as DPO, GRPO or logit distillation.

## Release truthfulness

A Git commit containing a trainer is not a trained model. Record the model revision, dataset hashes and licenses, configuration hash, hardware, runtime, trainable parameter count, cycle duration, checkpoint hash and evaluation metrics. A checkpoint is releasable only after repeated held-out passes and reproducible inference validation.
