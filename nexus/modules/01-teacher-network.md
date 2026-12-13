# Teacher network

The teacher network supports local Ollama and OpenAI-compatible APIs, plus optional user-authorized Chromium sessions.

## API teachers

Configure NEXUS_TEACHERS_JSON with teacher_id, model, base_url, provider, capabilities and local. Hosted providers must use HTTPS. Local providers must resolve to a loopback or private host.

## Chromium teachers

Install the optional browser extra and configure NEXUS_BROWSER_TEACHERS_JSON. Each provider requires a dedicated persistent profile, an exact hostname allowlist and operator-maintained CSS selectors. Authentication must be completed manually in the user's own profile. The adapter does not bypass provider controls.

## Data integrity

All collected answers are pending. A human must review answer quality and verify the provider's terms and training rights, then record a license or policy reference. Only reviewed records become eligible for training.

The review exporter writes an approved dataset only when at least one candidate passes both checks.
