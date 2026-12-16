# KLOD Nested Connectome Architecture

## Geometry: literal cube-inside-cube containment

The architecture is one recursive containment chain. Each animal connectome remains an independent neural graph represented by a cube. The largest eligible graph is the outer cube, the next largest is inside it, and this repeats until the smallest graph is the innermost cube. Species, anatomy, biological role and similarity do not determine the order.

The default scale metric is recorded neurons + chemical synapses + electrical gap junctions. When only a neuron-to-neuron connection-pair count is known, it is used as a clearly labelled proxy. Unknown values are never fabricated. Equal-sized maps receive a stable ID ordering and a strict geometric inset.

The cube is only a spatial container. It does not alter source neuron IDs, edges, coordinates, neurotransmitter annotations, version, anatomical scope or license. There are no cross-species edges. The encoder passes a learned summary from the smaller inner graph to the next outer graph.

## Connectome catalog and actual data status

The versioned metadata catalog is \`configs/neuro/connectome_catalog.json\`. It lists 20 candidate maps: 14 records with enough metadata to be sized and 6 records pending source verification, counts or access permission. A metadata record is not a downloaded graph.

The first implemented public-data adapter is FlyWire FAFB adult female whole-brain release v783. It downloads only:
- \`proofread_connections_783.feather\` (approximately 852 MB).
- \`proofread_root_ids_783.npy\` (approximately 1.1 MB).

The importer verifies the Zenodo MD5 checksums before processing. It retains the original uint64 neuron IDs, one connection record per pre/post/neuropil row, synapse strengths and six transmitter-probability features when present. Repeated neuron pairs across neuropils are retained instead of being silently merged. The output graph is saved as \`data/neuro/graphs/flywire_fafb_female_v783/graph.npz\` with provenance in \`metadata.json\`.

The Zenodo/VFB static-data guide states CC-BY-4.0. Preserve attribution and recheck the dataset and consortium terms before redistribution or commercial use. The 9.5 GB per-synapse table and the image/segmentation volumes are not needed by this initial adapter and are not downloaded.

The second adapter imports the 279-neuron C. elegans Neural Interactome headless network from a pinned public research repository. It preserves 279 stable neuron labels, chemical directed edges, electrical gap-junction edges, and the source's putative inhibitory-neuron mask as a separately typed edge class. This is a partial headless network, not the complete 302-neuron hermaphrodite nervous system. The source's inhibitory classification is explicitly described as a hypothesis and remains labelled putative.

The remaining animal and insect records are catalogued but do not yet have working import adapters in this branch. In particular, regional maps must not be described as whole brains. Restricted and pending records are excluded from import and training.

Sources:
- FlyWire release and bulk file details: https://zenodo.org/records/10676866
- VFB bulk download guide: https://dill.inf.ed.ac.uk/docs/data/download-connectomes/
- FlyWire data portal and dataset notes: https://codex.flywire.ai/

## Import and build the cube hierarchy

Install the import dependencies:

\`\`\`bash
pip install -e ".[connectomes,neuro]"
python scripts/import_connectomes.py --dataset flywire-fafb-v783
python scripts/import_celegans.py --dataset celegans-headless-279
python scripts/build_neuro_nesting.py --require-imported
\`\`\`

The importer stores a normalized graph and source metadata. The nesting builder uses only maps that have an actual \`graph.npz\` file when \`--require-imported\` is supplied. It writes \`data/neuro/nested_maps.json\`, listing each cube's depth, scale, source and nested child.

To import another species, add a dataset-specific adapter which emits the same arrays:
- \`node_ids\`: original neuron IDs.
- \`node_features\`: [neurons, 10] float32 features.
- \`edge_index\`: [2, edges] integer indices into node_ids.
- \`edge_weight\`: per-edge strength.
- \`edge_type\`: 0 for chemical synapse, 1 for electrical gap junction.

## Nested neural encoder and presets

\`src/klod/neuro/model.py\` is a sparse graph encoder with separate message projections for chemical, electrical and source-annotated putative inhibitory chemical edges. It processes the innermost map first, passes its pooled state to the enclosing map, and continues outward. A preset-conditioned attention layer combines the map summaries.

The available presets are computational operating profiles inspired by neural systems, not literal reconstructions of human cognition: executive/association, sensory, hippocampal-style memory, cerebellar prediction, basal-ganglia selection, brainstem fast paths, limbic valuation, motor sequencing, insect mushroom-body association, insect central-complex orientation and distributed cephalopod control.

\`src/klod/neuro/bridge.py\` turns the nested graph representation into a learned prefix embedding. The prefix is inserted before the language model's token embeddings in both training and inference. Consequently, GRPO updates the language LoRA adapter, the nested graph encoder and the graph-to-token projection jointly.

## Self-supervised connectome pretraining

The GNN is first warmed up with a sampled edge-prediction objective. Positive edges are compared against sampled negative neuron pairs. The sampler creates bounded induced subgraphs, uses deterministic sampling and retains the original neuron IDs in each batch.

\`\`\`bash
python scripts/pretrain_neuro_encoder.py --device auto --epochs 8
\`\`\`

This trains the graph encoder, not the language model. The resulting \`outputs/neuro_pretrain/neuro_encoder.pt\` is an input to the joint GRPO stage.

## 55 natural languages and programming

The language curriculum selects 55 language codes available in Cohere Labs' Aya Dataset. Aya contains human-annotated instruction/response pairs under Apache-2.0. The preparation script streams the public training split, keeps only input/target/language fields, omits annotator IDs and demographics, and requires a minimum of 12 examples per selected language.

It also adds curated starter programming tasks for 16 languages: Python, JavaScript, TypeScript, Java, C, C++, C#, Go, Rust, Kotlin, Swift, Ruby, PHP, SQL, Bash and Lua. These are starter tasks, not a large coding corpus.

\`\`\`bash
pip install -e ".[data]"
python scripts/prepare_neuro_rl_data.py --min-per-language 8
\`\`\`

The output is \`data/neuro_rl/train.jsonl\`, \`validation.jsonl\` and \`coverage.json\`. The training script refuses to start when any of the 55 natural-language codes or any programming-language seed is missing.

Aya source: https://huggingface.co/datasets/CohereLabs/aya_dataset

## Joint GRPO training

Full language training requires an NVIDIA GPU with enough VRAM for QLoRA and the selected model. The configured base is Qwen3-1.7B-Base; the trainer uses QLoRA/LoRA and GRPO. The reference reward is token F1 rather than exact string matching, with additional non-empty and Python syntax rewards. Generated code is never executed by the trainer.

\`\`\`bash
pip install -e ".[training,connectomes]"
python scripts/train_neuro_rl.py --config configs/neuro/rl_training.yaml
\`\`\`

The run writes:
- \`outputs/klod-neuro-grpo/language_adapter/\`: trained language adapter.
- \`outputs/klod-neuro-grpo/neuro_adapter.pt\`: jointly trained nested graph encoder and prefix projection.
- \`outputs/klod-neuro-grpo/neuro_rl_training_summary.json\`: data coverage, training steps and held-out metrics.

The workflow in \`.github/workflows/neuro-pipeline.yml\` can import the public graph, prepare the 55-language data and pretrain the graph encoder on a GitHub-hosted CPU runner. Its optional GRPO job requires a self-hosted GPU runner. For a mobile-friendly GPU session, use \`examples/colab/Neuro_GRPO_Train.ipynb\` in Google Colab and save checkpoints to Google Drive.

## Inference integration

Set these environment variables when starting KLOD:

\`\`\`bash
KLOD_LOAD_MODEL=true
KLOD_ADAPTER_PATH=outputs/klod-neuro-grpo/language_adapter
KLOD_NEURO_CHECKPOINT=outputs/klod-neuro-grpo/neuro_adapter.pt
KLOD_NEURO_GRAPHS_DIR=data/neuro/graphs
KLOD_NEURO_PRESET=executive_cortex
\`\`\`

Use the API endpoint \`GET /v1/neuro/presets\` to inspect enabled maps and presets. Pass \`neural_preset\` in \`POST /v1/chat/completions\` to select a learned profile.

## Scientific and engineering boundaries

A connectome is a structural wiring map, not a complete dynamical brain simulation. Synaptic dynamics, inhibitory/excitatory sign, neurotransmitter state, development, sensory history and plasticity rules are not universally encoded in public datasets. The model therefore learns a computational representation of the topology and annotations supplied by each dataset; it does not recreate animal consciousness or behavior.

A 55-language data pipeline, successful tests or a prepared checkpoint do not by themselves prove language proficiency. Training is complete only when an actual GPU run produces model weights and held-out evaluation results. The catalog does not claim to contain every animal or insect connectome ever produced.
