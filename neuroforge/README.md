# NeuroForge — Nested Connectome Architecture

NeuroForge stores animal connectomes as literal nested volumes: a parent volume contains one child volume, which contains another child volume. The hierarchy is ordered by declared spatial scale (largest to smallest), never by animal type or function.

## Important scientific boundary

A connectome is a structural graph, not a complete executable brain. Public datasets differ in coverage, resolution, annotation, species, sex, developmental stage and license. The registry records those facts; it does not pretend partial maps are whole brains. Raw connectome data are not silently rescaled into fabricated biological detail.

## Layout

- `src/neuroforge/nested.py`: recursive containment model and validation.
- `configs/connectomes/catalog.yaml`: initial public-data catalog.
- `configs/training/languages_55.yaml`: 55-language coverage plan.
- `src/neuroforge/rl.py`: reward-based curriculum and adapter policy.
- `scripts/validate_neuroforge.py`: structural and configuration checks.

## Nesting rule

For a chain `X > Y > Z > ...`, each child is wholly contained by its parent. The parent and child retain separate graph identities and local coordinates. Containment is not graph fusion. Optional bridge edges are explicit, typed, and stored separately from native biological synapses.

## Training

The RL interface is an environment contract, not a claim that a pretrained model has already been trained. Train language/code behavior using a base language model with adapters, verifiable unit-test rewards, multilingual task rewards, and held-out evaluation. Connectome-inspired modules are experimental routing/representation components; they do not replace the language model tokenizer or magically confer animal cognition.

Start with:
```bash
python scripts/validate_neuroforge.py
```
