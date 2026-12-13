# NEXUS API integration

The API is isolated under /v1/nexus and does not route NEXUS chat requests to the existing KLOD model.

Protected endpoints expose status, teacher metadata, cycle history, model loading and OpenAI-compatible chat completions. The model loader selects the last promoted checkpoint when it exists; otherwise it loads the configured base model.

The base model is not a trained NEXUS release. The API reports model readiness and whether a newly promoted stable checkpoint is available to load.
