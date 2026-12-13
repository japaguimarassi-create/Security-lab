# NEXUS integration baseline

This branch is the integration base for the NEXUS work. The feature branches remain available after their pull requests are merged.

## Integrated modules

- 01 Teacher Network: local API teachers, authorized Chromium teachers, parallel collection, provenance and manual approval.
- 02 Full-Parameter Training: approved/licensed mixed-stream preparation, 4B parameter-count preflight and full-weight causal LM optimization.
- 03 Continuous Controller: repeated 60-minute cycles, adaptive learning rate/domain sampling, stable checkpoint promotion, rollback and retention.
- 04 Evaluation Gates: deterministic private holdout grading, absolute score floors and regression checks.
- 05 Venice Chat UI: standalone conversation screen and separate Intelligence Lab dashboard.
- 06 API Integration: dedicated NEXUS model loading, stable-checkpoint selection and NEXUS chat completions.
- 07 CI/Release: test workflow and release/deployment contract.

## Model baseline

The default student is Qwen/Qwen3-4B-Base. It is a text-only causal model with 4.0B parameters and Apache-2.0 licensing. The base checkpoint is not instruction-tuned and must not be described as a trained NEXUS release. See the [model card](https://huggingface.co/Qwen/Qwen3-4B-Base).

## Validation boundary

The GitHub Actions workflow validates source syntax, configuration and unit tests. It does not download model weights, provision GPUs, execute a 60-minute training cycle or certify model quality. Those require a separately provisioned GPU worker and a private held-out evaluation set.

The NEXUS interface can be served by the existing FastAPI app at /nexus, with the Intelligence Lab at /nexus/lab. Configure KLOD_API_KEY, NEXUS_TEACHERS_JSON, the model/cache environment and GPU worker separately before exposing the service.
