# KLOD Nested Connectome Architecture

## Geometry: one map inside the next

This is a literal containment hierarchy. Each connectome remains an independent neural graph and is represented by a cube. The largest eligible map is the outer cube; the next smaller map is placed inside it; this repeats until the smallest map is the innermost cube. Maps are not aligned by biological role, species, anatomy or similarity.

The initial size metric is recorded neurons plus chemical synapses and gap junctions. When synapse counts are unavailable, recorded neuron-to-neuron connection pairs are used as an explicitly labelled proxy. This creates a reproducible ordering from published metadata. If synapse counts are missing, the metric is a lower bound and is marked as such; missing values are never guessed. Equal-sized maps use a stable ID ordering and a small geometric inset to preserve strict containment.

The cube is a spatial container, not a claim that a connectome is literally cubic. Its internal graph, neuron IDs, synapse types, coordinates, annotations, source version and license remain untouched. The hierarchy does not merge edges between species. Cross-map communication occurs only through the learned child-context interface.

## Nested graph encoder

\`src/klod/neuro/model.py\` implements a trainable sparse graph encoder. Each connectome has a dedicated graph module. The innermost map is processed first; its pooled representation is injected into the next enclosing cube, and this repeats outwards. A preset-conditioned attention layer combines the map summaries. The source connectome graphs remain separate.

The encoder expects each map as:
- node_features: a tensor shaped [neurons, features].
- edge_index: a tensor shaped [2, edges], with source and destination neuron indices.
- edge_weight: optional connection strengths.
- edge_type: optional IDs, where 0 is a chemical synapse and 1 is an electrical gap junction.

Large connectomes must be sharded or sampled into bounded subgraphs before being loaded. This encoder is a model component, not yet a fully integrated autoregressive language model. Its connection to the GRPO language-policy trainer remains a separate integration task.

## Initial public-data catalog

The curated catalog is in `configs/neuro/connectome_catalog.json`. It currently has 14 records with enough metadata to enter the size-sorted hierarchy, covering:
- Insects: adult female FlyWire brain, adult male fly CNS, female BANC brain/nerve cord, hemibrain, male MANC and female FANC nerve cords, male optic lobe, and first-instar larval fly brain.
- Other invertebrates: C. elegans hermaphrodite and partial male mating circuit, plus the larval Ciona intestinalis CNS.
- Vertebrates: larval zebrafish Fish1 atlas, mouse MICrONS visual cortex, and zebra-finch basal-ganglia area X.

Six additional records are kept as pending or restricted: the Platynereis whole-body larval map, the octopus vertical-lobe map, Drosophila yakuba VNC, clonal raider ant brain, Aedes aegypti brain, and zebrafish Fish2. They are excluded from nesting until exact importable counts and lawful source access are verified.

The catalog is intentionally versioned. Fourteen import-ready metadata records do not mean fourteen raw datasets have already been downloaded. It is not a claim that every animal or insect connectome ever published is included. Connectomics remains incomplete across species and many datasets are partial regions, circuits, or reconstructions. Each record retains its scope and completeness status so a partial region is never represented as a whole brain.

## Brain-inspired presets

Presets are computational operating profiles, not literal claims that insects, worms, fish and mammals share identical brain regions. Human-brain-inspired presets include executive/association processing, sensory processing, hippocampal-style memory, cerebellar prediction, basal-ganglia-style selection, brainstem-style fast paths, limbic valuation and motor sequencing. Animal-specific profiles include insect mushroom-body association, insect central-complex orientation and distributed cephalopod control.

A preset changes routing or learning emphasis; it never changes the cube nesting order.

## Import pipeline

1. Acquire a public connectome release from its canonical source.
2. Record exact dataset version, organism, sex/life stage where relevant, spatial scope, license, neuron count, synapse count and download checksum.
3. Normalize nodes and edges into a versioned interchange format without replacing source IDs.
4. Preserve chemical synapses, electrical gap junctions, neurotransmitter metadata, confidence and spatial coordinates as separate fields.
5. Add validated map metadata to the catalog and regenerate \`data/neuro/nested_maps.json\`.
6. Shard large maps; do not attempt to load terabyte-scale image volumes into ordinary RAM.

Run:

\`\`\`bash
python scripts/build_neuro_nesting.py
\`\`\`

This command builds the geometric containment manifest only. It does not download or train on the raw connectome datasets.

## Training curriculum

The natural-language curriculum defines exactly 55 target languages in \`configs/neuro/language_curriculum.json\`, alongside programming-language tasks. The RL dataset is expected at \`data/neuro_rl/train.jsonl\`; each row must contain \`prompt\`, \`reference\`, \`language\` and \`task_type\`. A full run requires verified examples across all 55 languages.

GRPO rewards are deliberately verifiable: exact-reference tasks, non-empty responses and Python syntax checks. Generated code is not executed by the training script. Broader code-execution rewards require a separately provisioned isolated grader with no network, bounded CPU/memory/time and disposable storage. Open-ended language quality needs a separately evaluated reward model and held-out human review.

Run after the dataset and hardware are available:

\`\`\`bash
pip install -e ".[training]"
python scripts/train_neuro_rl.py --config configs/neuro/rl_training.yaml
\`\`\`

A configuration or pipeline is not a trained checkpoint. Training is complete only after the run produces adapter weights, logs and held-out evaluation results. The current GRPO trainer updates the language-policy adapter; joint end-to-end optimization of the connectome encoder and language policy is not yet wired.

## Scientific and engineering limits

A connectome is a structural wiring map. It does not by itself contain complete neural dynamics, learning rules, neuromodulator states, sensory history or behavior of the organism. Imported topology therefore needs explicit neuron/synapse models, initial parameter assumptions and learning. Those assumptions must be documented and tested instead of treating a wiring diagram as a ready-made brain simulation.
