# NEXUS operations

## Teacher connections

API-compatible local teachers are configured through the NEXUS_TEACHERS_JSON environment variable. Start the local model server first, then adapt nexus/config/teachers.example.json to the models actually installed on the worker.

~~~bash
export NEXUS_TEACHERS_JSON="$(cat nexus/config/teachers.example.json)"
printf '%s' "Explain how a transformer attention layer works." | python scripts/nexus_collect_teachers.py --capability science
~~~

The collector writes candidate demonstrations with review.status=pending, license_status=unverified and training_eligible=false. No teacher answer is automatically used for training.

Review each answer and its provider terms:

~~~bash
python scripts/nexus_review_teachers.py --reviewer "your-reviewer-id"
~~~

The reviewer must approve both answer quality and the provider's training rights, and record a policy URL or license reference. Only then is the record eligible for the training data builder.

## Authorized Chromium teachers

Install the optional browser extra:

~~~bash
python -m pip install -e ".[browser]"
python -m playwright install chromium
~~~

Configure NEXUS_BROWSER_TEACHERS_JSON using nexus/config/browser-teachers.example.json:

~~~bash
export NEXUS_BROWSER_TEACHERS_JSON="$(cat nexus/config/browser-teachers.example.json)"
~~~

Use a dedicated browser profile that you own and have logged into manually. Keep automation limited to provider sites whose terms permit it. The adapter enforces an explicit hostname allowlist and does not bypass authentication, paywalls, rate limits or provider controls.

Browser automation depends on each provider's current page structure. Selectors must be configured and tested by the operator. If a provider changes its UI, disable that browser teacher until the selectors are updated.

## Prepare the general mixed stream

Add one or more sources. Teacher demonstrations must have passed the manual review and license checks. Licensed corpus records must include an allowlisted license and attribution.

~~~bash
python scripts/nexus_prepare_data.py \
  --source data/nexus/teacher_approved.jsonl \
  --source data/nexus/licensed_corpus.jsonl \
  --output data/nexus/training.jsonl
~~~

The current trainer uses one causal-language-model loss over this mixed stream. It does not claim to execute DPO or GRPO. Those methods remain disabled until their objective-specific implementations and graders are integrated.

## Run continuous full-parameter learning

Prepare a private held-out dataset with at least 200 examples. Each line must contain messages or prompt, a domain, and a deterministic grader (exact, contains, numeric or regex). Do not put held-out prompts or answers into training sources.

Single accelerator:

~~~bash
python scripts/nexus_continuous.py \
  --source data/nexus/teacher_approved.jsonl \
  --source data/nexus/licensed_corpus.jsonl \
  --heldout data/eval/nexus_heldout.jsonl
~~~

Distributed multi-GPU:

~~~bash
torchrun --standalone --nproc_per_node=4 scripts/nexus_continuous.py \
  --source data/nexus/teacher_approved.jsonl \
  --source data/nexus/licensed_corpus.jsonl \
  --heldout data/eval/nexus_heldout.jsonl
~~~

Each cycle is a single 60-minute mixed training window. It writes recovery checkpoints during training, evaluates the candidate, and promotes only if absolute quality and regression gates pass. The next cycle starts from the last promoted full-weight checkpoint. The optimizer state is initialized for each cycle; the model weights are continued from the stable checkpoint.

To stop after the current cycle, create the stop file:

~~~bash
mkdir -p outputs/nexus
touch outputs/nexus/STOP
~~~

Remove it to permit future runs. --max-cycles N can be used for a bounded run.

## Persistent GPU inference worker

Run the dedicated inference worker on a persistent GPU host that can access the same checkpoint storage used by the training controller:

~~~bash
export NEXUS_WORKER_API_KEY="replace-with-a-long-random-secret"
export NEXUS_CONTROLLER_STATE_PATH="outputs/nexus/controller-state.json"
uvicorn klod.nexus.worker_api:app --host 0.0.0.0 --port 8101
~~~

Place the worker behind HTTPS and restrict network access. Configure the web/API deployment with server-side secrets:

- KLOD_API_KEY: browser-to-API authentication.
- NEXUS_INFERENCE_URL: HTTPS base URL of the GPU worker.
- NEXUS_WORKER_API_KEY: the same private worker secret, never exposed to the browser.

The Vercel/API control plane forwards model loading and chat requests to this worker. It does not load the 4B model in a serverless function. For a single-machine GPU development setup only, NEXUS_LOCAL_INFERENCE=true enables in-process inference.

Training and inference workers must share the controller state and promoted checkpoint through a mounted durable volume or a private artifact store. If they run on separate hosts, synchronize the checkpoint and controller state before loading the promoted version.

## Load the promoted model

The API's /v1/nexus/models/load endpoint checks the controller state and loads the last promoted checkpoint when available. If no candidate has passed evaluation, it loads the configured base model. A base model is not a trained NEXUS release.

## Hardware and artifact requirements

Full-parameter 4B training is not a GitHub Actions CPU workload. Provision GPU workers with enough accelerator memory for model weights, gradients, optimizer states and activations; use FSDP or DeepSpeed ZeRO for multi-GPU sharding. Run a hardware preflight before a long cycle.

Keep datasets, model weights, optimizer state, browser profiles and credentials out of Git. Store checkpoints in private durable object storage and keep only manifests, hashes and evaluation summaries in the repository.
