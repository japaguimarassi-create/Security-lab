from __future__ import annotations

import json
from pathlib import Path

from klod.game_agent.universal import (
    ARENA_FEATURES,
    LANGUAGE_NAMES,
    GameAgentConfig,
    ArenaEnvironment,
    LanguageLearner,
    SparseDepthPolicy,
    UniversalGameAgent,
    load_language_corpus,
)


ROOT = Path(__file__).resolve().parents[1]


def test_logical_topology_is_20_by_340000_without_allocating_dense_model():
    config = GameAgentConfig()
    policy = SparseDepthPolicy(config)
    report = policy.diagnostics()
    assert report["logical_layers"] == 20
    assert report["logical_neurons_per_layer"] == 340000
    assert report["logical_neurons_total"] == 6_800_000
    assert report["active_channels_per_layer"] == 32
    assert report["trainable_parameters"] < 25000
    assert report["dense_equivalent_parameters_not_allocated"] is True
    assert len(policy.layer_weights) == 20
    assert all(len(layer) == 32 for layer in policy.layer_weights)


def test_network_learning_updates_deep_stack_parameters():
    policy = SparseDepthPolicy(seed=10)
    before = policy.layer_weights[0][0][0]
    policy.learn([0.2] * len(ARENA_FEATURES), reward=0.8)
    assert policy.layer_weights[0][0][0] != before


def test_twenty_specialized_subagents_are_created():
    agent = UniversalGameAgent()
    report = agent.diagnostics()
    assert report["subagent_count"] == 20
    assert len(report["subagents"]) == 20
    assert "boss_strategy" in report["subagents"]
    assert "difficulty_adaptation" in report["subagents"]


def test_language_seed_covers_at_least_fifty_distinct_languages():
    rows = load_language_corpus(ROOT / "data/game_agent/language_seed.jsonl", minimum_languages=50)
    assert len({row["language"] for row in rows}) >= 50
    assert len({row["language"] for row in rows}) == len(LANGUAGE_NAMES)


def test_language_learner_learns_and_predicts_commands_in_multiple_languages():
    rows = load_language_corpus(ROOT / "data/game_agent/language_seed.jsonl")
    learner = LanguageLearner()
    learner.ingest_many(rows)
    learner.require_coverage(50)
    assert learner.coverage >= 50
    assert learner.predict("atacar", "pt")["intent"] == "attack"
    assert learner.predict("攻撃", "ja")["intent"] == "attack"
    assert learner.predict("angreifen", "de")["intent"] == "attack"


def test_language_learner_can_expand_beyond_seed_vocabulary():
    learner = LanguageLearner()
    learner.ingest("pt", "desviar", "dodge")
    learner.ingest("pt", "curar", "heal")
    assert learner.predict("desviar", "pt")["intent"] == "dodge"
    assert learner.predict("curar", "pt")["intent"] == "heal"


def test_language_checkpoint_round_trip(tmp_path):
    learner = LanguageLearner()
    learner.ingest("pt", "atacar", "attack")
    path = tmp_path / "languages.json"
    learner.save(path)
    restored = LanguageLearner()
    restored.load(path)
    assert restored.predict("atacar", "pt")["intent"] == "attack"
    assert restored.samples_seen == 1


def test_arena_exposes_enemy_combat_and_survival_actions():
    env = ArenaEnvironment(seed=3)
    env.reset(enemy_count=3, boss=True, seed=8)
    assert set(env.actions) == {"attack", "approach", "retreat", "dodge", "block", "heal", "observe"}
    assert len(env.features("dodge")) == len(ARENA_FEATURES)
    assert env.features("attack")[12] == 1.0
    observation, reward, done, info = env.step("approach")
    assert observation["steps"] == 1
    assert isinstance(reward, float)
    assert isinstance(done, bool)
    assert info["enemies_remaining"] == 3


def test_agent_selects_legal_actions_and_learns_from_rewards():
    env = ArenaEnvironment(seed=4)
    agent = UniversalGameAgent(seed=5)
    features = [env.features(action) for action in env.actions]
    choice = agent.choose(features, explore=False)
    assert 0 <= choice < len(env.actions)
    before = agent.updates
    agent.learn(features[choice], 0.5)
    assert agent.updates == before + 1


def test_agent_checkpoint_round_trip(tmp_path):
    config = GameAgentConfig()
    agent = UniversalGameAgent(config, seed=9)
    agent.learn([0.1] * len(ARENA_FEATURES), 0.5)
    path = tmp_path / "agent.json"
    agent.save(path)
    restored = UniversalGameAgent(config, seed=99)
    restored.load(path)
    assert restored.updates == 1
    assert restored.diagnostics()["architecture"]["logical_neurons_total"] == 6_800_000
    assert restored.policy.score([0.1] * len(ARENA_FEATURES)) == agent.policy.score([0.1] * len(ARENA_FEATURES))
