# Universal multilingual game agent

This branch extends the existing symbolic chess/checkers experiment with a separate combat-oriented agent. It does not replace or modify KLOD chat, GPU Mesh, or the original game-agent prototype.

## Architecture

- Logical target: 20 layers × 340,000 virtual neurons per layer = 6,800,000 logical neurons.
- Sparse runtime: 32 active channels per layer, with shared weights across virtual neuron IDs. The dense 340,000 × 340,000 matrices are not allocated.
- The executable deep policy contains 20 trainable transformations and a trainable output head. Its compact active parameter count is reported at runtime.
- Exactly 20 specialized subagents contribute to the action score: melee, ranged, dodge timing, defense, counterattack, enemy prediction, boss strategy, crowd control, pathfinding, survival, resource management, healing, exploration, combos, aggression control, threat assessment, tactical planning, difficulty adaptation, team coordination and general strategy.
- Reinforcement updates change both the deep policy and the specialized subagent weights.

The 340,000-neuron width is a virtual sparse topology, not a claim that 6.8 million full-width dense units are resident in RAM. The active width and parameter count are visible in the checkpoint diagnostics.

## 58-language curriculum

The starter corpus contains one labelled attack command for each of 58 language codes. The runtime requires at least 50 distinct language codes before a training run can start. The included starter vocabulary is a bootstrap set, not general-purpose translation or proof of fluency.

The online learner stores phrase and token-to-intent evidence. A game adapter can extend the vocabulary by submitting annotated UI text or command examples:

```json
{"language":"pt","text":"desviar","intent":"dodge"}
{"language":"ja","text":"回復","intent":"heal"}
{"language":"de","text":"verteidigen","intent":"defend"}
```

Accepted intents are listed in `INTENTS` in `universal.py`. Supply a language hint from the game locale whenever possible; short strings can be ambiguous between languages. To cover additional commands, add labelled examples to `data/game_agent/language_seed.jsonl` or pass a larger corpus with `--language-corpus`.

A visual game integration must first extract the text from the game's frames and provide its locale or language code. OCR, screen capture, and external-game input injection are not claimed to be implemented by this branch.

## 120-minute training schedule

| Elapsed time | Curriculum |
|---|---|
| 00–20 min | Learn/replay labelled command examples across 50+ languages |
| 20–45 min | Movement, spacing and survival |
| 45–75 min | Combat and enemy-pattern reading |
| 75–100 min | Boss encounters and multiple enemies |
| 100–115 min | Transfer across randomized arena conditions |
| 115–120 min | Evaluation and final checkpoint |

The schedule is executed by the training script and is not run when a commit is made. Training takes place only when the command or manual GitHub Actions workflow is explicitly started. The included arena is a reproducible simulation; it is not a substitute for adapters to arbitrary commercial games.

## Run locally

Python 3.11+; the universal prototype has no third-party runtime dependency.

```bash
PYTHONPATH=src python -m pytest -q tests/test_universal_game_agent.py tests/test_game_agent.py
PYTHONPATH=src python scripts/run_universal_game_agent.py --minutes 120
```

To run a shorter functional trial:

```bash
PYTHONPATH=src python scripts/run_universal_game_agent.py --minutes 1
```

Resume from saved JSON checkpoints:

```bash
PYTHONPATH=src python scripts/run_universal_game_agent.py --minutes 120 --resume
```

Use a larger game-local language dataset:

```bash
PYTHONPATH=src python scripts/run_universal_game_agent.py --minutes 120 --language-corpus data/game_agent/my_game_language.jsonl
```

## Outputs

The run writes `agent-checkpoint.json`, `language-checkpoint.json`, `checkpoint-state.json` and `training-report.json` under `artifacts/universal-game-agent/`. The report records language coverage, episode counts, rewards, policy updates, the logical topology and the actual sparse parameter count.

## Current integration boundary

The agent currently trains against the included enemy arena simulation. The original branch's chess and checkers adapters remain available independently. A new game integration must map its observations into the 16 action features and supply candidate actions. Games that display instructions or objectives in other languages must additionally provide labelled text samples (or connect a text-extraction component) so the language learner can associate game phrases with canonical intents.
