# NEXUS release and deployment contract

## Branch integration

- `nexus/00-foundation` is the integration target for NEXUS feature branches.
- Feature branches remain siblings of the foundation branch.
- Merge each pull request only after the NEXUS CI workflow passes and the complete diff is reviewed.
- Do not merge NEXUS work into `main` until the integrated application passes deployment smoke tests.
- Never force-push or rewrite the existing `main` history as part of NEXUS integration.

## Required release evidence

A release candidate must include:

1. Source revision and model revision.
2. Dataset manifest with source, license, provenance and content hashes.
3. Exact training configuration and optimizer state metadata.
4. Hardware profile, precision, distributed world size and trainable parameter count.
5. Cycle duration and checkpoint integrity hashes.
6. Held-out evaluation report with per-domain scores and regression comparison.
7. Reproducible inference smoke-test result.
8. Explicit statement that source code and an untrained base checkpoint are not a trained NEXUS release.

## Model artifact policy

Do not commit model weights, optimizer states, datasets containing private data, API keys or provider credentials to Git. Store model artifacts in a private object store or an explicitly configured model registry. Keep only manifests, hashes, evaluation summaries and reproducible configuration in the repository.

## Deployment boundaries

The Vercel deployment serves the web experience and lightweight API surface only. It must not host a persistent full-parameter training worker or attempt to load the 4B training model in a serverless function. Training runs on explicitly provisioned GPU workers. The browser UI reports the actual worker and model state; it must not display fabricated progress.

## Promotion and rollback

The continuous controller may promote a candidate only after the held-out quality gate passes. Keep the last known-good checkpoint immutable. A failed, interrupted, non-finite or regressive candidate is rejected and must not replace the stable checkpoint.

## Secrets

Configure provider credentials, database credentials, model registry credentials and API keys as environment secrets in the deployment platform. Never put secrets in YAML defaults, notebooks, logs, browser storage beyond the current-session UI key, or Git history.
