from __future__ import annotations

import argparse
import json
from pathlib import Path

from klod.game_agent.universal import (
    GameAgentConfig,
    LanguageLearner,
    TrainingRunner,
    UniversalGameAgent,
    load_language_corpus,
)


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="Train the universal multilingual game agent.")
    parser.add_argument("--minutes", type=int, default=120)
    parser.add_argument("--language-corpus", type=Path, default=root / "data/game_agent/language_seed.jsonl")
    parser.add_argument("--output", type=Path, default=root / "artifacts/universal-game-agent")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--seed", type=int, default=2026)
    args = parser.parse_args()

    config = GameAgentConfig(training_minutes=args.minutes)
    rows = load_language_corpus(args.language_corpus, config.minimum_languages)
    agent = UniversalGameAgent(config, seed=args.seed)
    learner = LanguageLearner()

    agent_checkpoint = args.output / "agent-checkpoint.json"
    language_checkpoint = args.output / "language-checkpoint.json"
    if args.resume and agent_checkpoint.exists() and language_checkpoint.exists():
        agent.load(agent_checkpoint)
        learner.load(language_checkpoint)

    learner.ingest_many(rows)
    learner.require_coverage(config.minimum_languages)
    runner = TrainingRunner(agent, learner, config, seed=args.seed)

    def progress(event: dict) -> None:
        print(json.dumps(event, ensure_ascii=False), flush=True)

    report = runner.run(rows, args.output, args.minutes, progress)
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
