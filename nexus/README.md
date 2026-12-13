# NEXUS 4B

NEXUS is a general-purpose conversational AI platform built around a multi-teacher learning network, a full-parameter student model, continuous 60-minute optimization cycles, measurable evaluation and a Venice-inspired chat interface.

The repository already contains KLOD's API, GPU Mesh workers, teacher-data review, training utilities and deployment foundations. NEXUS is introduced as an isolated product namespace so existing KLOD and GPU Mesh routes remain intact.

## Product contract

- Student model: configurable open-weight model; initial candidate is [Qwen3-4B-Base](https://huggingface.co/Qwen/Qwen3-4B-Base), a text-only causal model with exactly 4.0B parameters.
- Training: full-parameter updates. No LoRA/QLoRA adapter is treated as the final NEXUS training result.
- Learning: a continuously mixed general-purpose stream from licensed corpora and reviewed teacher demonstrations. The current executable objective is causal language-model training; DPO/GRPO are not claimed as active until their loss implementations are integrated.
- Teachers: local runtimes, compatible hosted APIs and explicitly authorized browser integrations.
- Optimization: one uninterrupted time-boxed training run per 60-minute cycle. No fixed subject phases.
- Evaluation: after each cycle, compare the candidate against the last promoted checkpoint using held-out tests and regression checks.
- Promotion: promote only when the candidate passes the configured quality and regression gates; otherwise restore the previous stable checkpoint.
- Repeat: start another 60-minute cycle automatically until a stop condition or operator intervention.
- UI: independent Venice-inspired chat experience with a separate Intelligence Lab.

## Important distinctions

A browser session can ask a provider's public/authorized interface for answers; it cannot reveal the provider's private model weights. Text-only teacher answers enable example-based distillation, not logit distillation. Logit distillation requires an explicit logits/probabilities interface.

A 60-minute cycle is a bounded optimization window, not a promise that a 4B model can be trained from scratch in one hour. The initial model must already be a real pretrained checkpoint. Full-parameter training needs suitable accelerator memory and distributed training support.

The project source code is not a trained checkpoint. NEXUS must not claim improved model quality until a real run has produced weights and the held-out evaluation gate has passed.

## Documentation

- [Branch plan](BRANCH_PLAN.md)
- [Learning design](docs/learning-design.md)
- [Operations and training commands](docs/OPERATIONS.md)
- [Default configuration](config/default.yaml)
- [Local teacher example](config/teachers.example.json)
- [Authorized Chromium teacher example](config/browser-teachers.example.json)

## Existing KLOD functionality

KLOD remains available through its existing endpoints and UI. NEXUS work is additive and must not replace or weaken existing KLOD, GPU Mesh, authentication, quotas or worker isolation.
