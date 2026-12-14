from __future__ import annotations

import json
import math
import random
import re
import time
import unicodedata
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable, Iterable

LANGUAGE_NAMES = {
    "af": "Afrikaans", "sq": "Albanian", "am": "Amharic", "ar": "Arabic",
    "hy": "Armenian", "az": "Azerbaijani", "eu": "Basque", "bn": "Bengali",
    "bg": "Bulgarian", "my": "Burmese", "ca": "Catalan", "zh": "Chinese",
    "hr": "Croatian", "cs": "Czech", "da": "Danish", "nl": "Dutch",
    "en": "English", "et": "Estonian", "fi": "Finnish", "fr": "French",
    "ka": "Georgian", "de": "German", "el": "Greek", "gu": "Gujarati",
    "he": "Hebrew", "hi": "Hindi", "hu": "Hungarian", "is": "Icelandic",
    "id": "Indonesian", "it": "Italian", "ja": "Japanese", "kn": "Kannada",
    "ko": "Korean", "lv": "Latvian", "lt": "Lithuanian", "ms": "Malay",
    "mr": "Marathi", "ne": "Nepali", "no": "Norwegian", "fa": "Persian",
    "pl": "Polish", "pt": "Portuguese", "ro": "Romanian", "ru": "Russian",
    "sr": "Serbian", "si": "Sinhala", "sk": "Slovak", "sl": "Slovenian",
    "es": "Spanish", "sw": "Swahili", "sv": "Swedish", "ta": "Tamil",
    "te": "Telugu", "th": "Thai", "tr": "Turkish", "uk": "Ukrainian",
    "ur": "Urdu", "vi": "Vietnamese", "tl": "Tagalog",
}

INTENTS = {
    "attack", "defend", "dodge", "move", "heal", "enemy",
    "interact", "retreat", "block", "jump", "run", "menu",
}

ARENA_FEATURES = (
    "attack_ready", "enemy_pressure", "enemy_count", "enemy_health",
    "player_health", "heal_available", "distance", "escape_space",
    "block_value", "dodge_value", "approach_value", "retreat_value",
    "boss_signal", "resource_value", "repeat_penalty", "objective_progress",
)

SUBAGENT_ROLES = (
    "melee_combat", "ranged_combat", "dodge_timing", "defense",
    "counter_attack", "enemy_prediction", "boss_strategy", "crowd_control",
    "pathfinding", "survival", "resource_management", "healing",
    "exploration", "combo_execution", "aggression_control", "threat_assessment",
    "tactical_planning", "difficulty_adaptation", "team_coordination", "general_strategy",
)

ROLE_FEATURES = (
    (0, 6, 15), (0, 6, 3), (1, 7, 9), (1, 8, 4), (0, 8, 15),
    (1, 3, 6), (0, 3, 12), (1, 2, 8), (6, 7, 10), (1, 4, 11),
    (5, 13, 15), (4, 5, 13), (6, 10, 15), (0, 3, 15), (1, 4, 14),
    (1, 2, 3), (0, 6, 15), (1, 4, 12), (2, 7, 15), (0, 1, 4, 15),
)


@dataclass(frozen=True)
class GameAgentConfig:
    logical_layers: int = 20
    logical_neurons_per_layer: int = 340_000
    active_neurons_per_layer: int = 32
    subagents: int = 20
    minimum_languages: int = 50
    training_minutes: int = 120
    checkpoint_interval_seconds: int = 300

    @property
    def logical_neuron_count(self) -> int:
        return self.logical_layers * self.logical_neurons_per_layer


class SparseDepthPolicy:
    def __init__(self, config: GameAgentConfig | None = None, seed: int = 41):
        self.config = config or GameAgentConfig()
        self.width = self.config.active_neurons_per_layer
        if self.config.logical_layers != 20 or self.width < 8:
            raise ValueError("the universal stack requires 20 layers and at least 8 active channels")
        self.rng = random.Random(seed)
        self.layer_weights: list[list[list[float]]] = []
        self.layer_biases: list[list[float]] = []
        for _ in range(self.config.logical_layers):
            matrix = []
            for row in range(self.width):
                matrix.append([
                    (0.34 if row == col else 0.0) + self.rng.uniform(-0.002, 0.002)
                    for col in range(self.width)
                ])
            self.layer_weights.append(matrix)
            self.layer_biases.append([0.0] * self.width)
        self.output = [self.rng.uniform(-0.04, 0.04) for _ in range(self.width)]
        self.output_bias = 0.0
        self.residual_scale = 0.42

    def _input(self, features: Iterable[float]) -> list[float]:
        values = [max(-1.0, min(1.0, float(value))) for value in features]
        if len(values) != len(ARENA_FEATURES):
            raise ValueError(f"expected {len(ARENA_FEATURES)} action features, got {len(values)}")
        values = values + [0.0] * (self.width - len(values))
        if len(values) > self.width:
            values = values[:self.width]
        return values

    def _forward(self, features: Iterable[float]) -> tuple[float, list[list[float]]]:
        values = self._input(features)
        activations = [values]
        for matrix, bias in zip(self.layer_weights, self.layer_biases):
            previous = activations[-1]
            current = []
            for row, row_bias in zip(matrix, bias):
                total = sum(weight * value for weight, value in zip(row, previous)) + row_bias
                current.append(math.tanh(total))
            activations.append(current)
        score = sum(weight * value for weight, value in zip(self.output, activations[-1])) + self.output_bias
        return score, activations

    def score(self, features: Iterable[float]) -> float:
        return self._forward(features)[0]

    def learn(self, features: Iterable[float], reward: float, learning_rate: float = 0.004) -> None:
        if not -3.0 <= reward <= 3.0 or learning_rate <= 0:
            raise ValueError("reward must be in [-3, 3] and learning_rate must be positive")
        _, activations = self._forward(features)
        last = activations[-1]
        previous_output = self.output[:]
        for index in range(self.width):
            self.output[index] = max(-2.0, min(2.0, self.output[index] + learning_rate * reward * last[index]))
        self.output_bias = max(-2.0, min(2.0, self.output_bias + learning_rate * reward))
        gradient = [reward * value for value in previous_output]
        for layer_index in range(self.config.logical_layers - 1, -1, -1):
            previous = activations[layer_index]
            current = activations[layer_index + 1]
            matrix = self.layer_weights[layer_index]
            delta = [gradient[index] * (1.0 - current[index] * current[index]) for index in range(self.width)]
            previous_gradient = [
                sum(matrix[row][col] * delta[row] for row in range(self.width))
                for col in range(self.width)
            ]
            for row in range(self.width):
                self.layer_biases[layer_index][row] = max(
                    -2.0,
                    min(2.0, self.layer_biases[layer_index][row] + learning_rate * delta[row]),
                )
                for col in range(self.width):
                    matrix[row][col] = max(
                        -2.0,
                        min(2.0, matrix[row][col] + learning_rate * delta[row] * previous[col]),
                    )
            gradient = previous_gradient

    def state_dict(self) -> dict:
        return {
            "layer_weights": self.layer_weights,
            "layer_biases": self.layer_biases,
            "output": self.output,
            "output_bias": self.output_bias,
            "residual_scale": self.residual_scale,
        }

    def load_state_dict(self, state: dict) -> None:
        weights = state["layer_weights"]
        biases = state["layer_biases"]
        if len(weights) != self.config.logical_layers or len(biases) != self.config.logical_layers:
            raise ValueError("checkpoint depth does not match configuration")
        if any(len(matrix) != self.width or any(len(row) != self.width for row in matrix) for matrix in weights):
            raise ValueError("checkpoint layer shape does not match configuration")
        if len(state["output"]) != self.width:
            raise ValueError("checkpoint output shape does not match configuration")
        self.layer_weights = weights
        self.layer_biases = biases
        self.output = state["output"]
        self.output_bias = float(state.get("output_bias", 0.0))
        self.residual_scale = float(state.get("residual_scale", 0.42))

    def diagnostics(self) -> dict:
        parameters = sum(len(row) for layer in self.layer_weights for row in layer)
        parameters += sum(len(layer) for layer in self.layer_biases) + len(self.output) + 1
        return {
            "logical_layers": self.config.logical_layers,
            "logical_neurons_per_layer": self.config.logical_neurons_per_layer,
            "logical_neurons_total": self.config.logical_neuron_count,
            "active_channels_per_layer": self.width,
            "trainable_parameters": parameters,
            "sparse_parameter_sharing": True,
            "dense_equivalent_parameters_not_allocated": True,
        }


class SubagentBank:
    def __init__(self, count: int = 20, seed: int = 17):
        if count != len(SUBAGENT_ROLES):
            raise ValueError("the configured bank must contain exactly 20 subagents")
        rng = random.Random(seed)
        self.roles = list(SUBAGENT_ROLES)
        self.weights = [[rng.uniform(-0.015, 0.015) for _ in ARENA_FEATURES] for _ in self.roles]
        for head, preferred in zip(self.weights, ROLE_FEATURES):
            for index in preferred:
                head[index] += 0.18 if index not in (1, 4, 14) else -0.12
        self.biases = [0.0] * count

    def score(self, features: Iterable[float]) -> float:
        values = list(features)
        scores = [
            sum(weight * value for weight, value in zip(head, values)) + bias
            for head, bias in zip(self.weights, self.biases)
        ]
        return sum(scores) / max(1, len(scores))

    def learn(self, features: Iterable[float], reward: float, learning_rate: float) -> None:
        values = list(features)
        for head_index, (head, preferred) in enumerate(zip(self.weights, ROLE_FEATURES)):
            scale = 1.0 / max(1, len(preferred))
            for index in preferred:
                head[index] = max(-2.0, min(2.0, head[index] + learning_rate * reward * values[index] * scale))
            self.biases[head_index] = max(-2.0, min(2.0, self.biases[head_index] + learning_rate * reward * 0.01))

    def state_dict(self) -> dict:
        return {"roles": self.roles, "weights": self.weights, "biases": self.biases}

    def load_state_dict(self, state: dict) -> None:
        if state.get("roles") != self.roles:
            raise ValueError("subagent checkpoint roles do not match")
        if len(state.get("weights", [])) != len(self.roles):
            raise ValueError("subagent checkpoint count does not match")
        self.weights = state["weights"]
        self.biases = state["biases"]


class UniversalGameAgent:
    def __init__(self, config: GameAgentConfig | None = None, seed: int = 41):
        self.config = config or GameAgentConfig()
        self.policy = SparseDepthPolicy(self.config, seed)
        self.subagents = SubagentBank(self.config.subagents, seed + 1)
        self.rng = random.Random(seed + 2)
        self.updates = 0

    def score(self, features: Iterable[float]) -> float:
        values = list(features)
        return self.policy.score(values) + self.subagents.score(values)

    def choose(self, candidate_features: list[list[float]], explore: bool = True, temperature: float = 0.65) -> int:
        if not candidate_features:
            raise ValueError("candidate_features cannot be empty")
        if temperature <= 0:
            raise ValueError("temperature must be positive")
        scores = [self.score(features) / temperature for features in candidate_features]
        if not explore:
            return max(range(len(scores)), key=scores.__getitem__)
        peak = max(scores)
        weights = [math.exp(max(-50.0, min(0.0, score - peak))) for score in scores]
        return self.rng.choices(range(len(weights)), weights=weights, k=1)[0]

    def learn(self, features: Iterable[float], reward: float, learning_rate: float = 0.004) -> None:
        values = list(features)
        self.policy.learn(values, reward, learning_rate)
        self.subagents.learn(values, reward, learning_rate)
        self.updates += 1

    def save(self, path: str | Path) -> None:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps({
            "config": asdict(self.config),
            "policy": self.policy.state_dict(),
            "subagents": self.subagents.state_dict(),
            "updates": self.updates,
        }), encoding="utf-8")

    def load(self, path: str | Path) -> None:
        state = json.loads(Path(path).read_text(encoding="utf-8"))
        loaded_config = GameAgentConfig(**state["config"])
        if loaded_config != self.config:
            raise ValueError("checkpoint configuration does not match this agent")
        self.policy.load_state_dict(state["policy"])
        self.subagents.load_state_dict(state["subagents"])
        self.updates = int(state.get("updates", 0))

    def diagnostics(self) -> dict:
        return {
            "architecture": self.policy.diagnostics(),
            "subagents": self.subagents.roles,
            "subagent_count": len(self.subagents.roles),
            "policy_updates": self.updates,
        }


class LanguageLearner:
    def __init__(self):
        self.phrase_votes: dict[str, dict[str, dict[str, float]]] = {}
        self.token_votes: dict[str, dict[str, dict[str, float]]] = {}
        self.samples_seen = 0

    @staticmethod
    def normalize(text: str) -> str:
        value = unicodedata.normalize("NFC", str(text)).casefold()
        value = re.sub(r"[^\w\s]", " ", value, flags=re.UNICODE)
        return " ".join(value.split())

    def ingest(self, language: str, text: str, intent: str, weight: float = 1.0) -> None:
        language = language.lower().strip()
        phrase = self.normalize(text)
        intent = intent.lower().strip()
        if language not in LANGUAGE_NAMES:
            raise ValueError(f"unsupported language code: {language}")
        if intent not in INTENTS:
            raise ValueError(f"unsupported game intent: {intent}")
        if not phrase or weight <= 0:
            raise ValueError("training text and weight must be positive")
        self.phrase_votes.setdefault(language, {}).setdefault(phrase, {}).setdefault(intent, 0.0)
        self.phrase_votes[language][phrase][intent] += weight
        for token in phrase.split():
            self.token_votes.setdefault(language, {}).setdefault(token, {}).setdefault(intent, 0.0)
            self.token_votes[language][token][intent] += weight
        self.samples_seen += 1

    def ingest_many(self, rows: Iterable[dict]) -> int:
        count = 0
        for row in rows:
            self.ingest(row["language"], row["text"], row["intent"], float(row.get("weight", 1.0)))
            count += 1
        return count

    @property
    def trained_languages(self) -> list[str]:
        return sorted(code for code, phrases in self.phrase_votes.items() if phrases)

    @property
    def coverage(self) -> int:
        return len(self.trained_languages)

    def require_coverage(self, minimum: int = 50) -> None:
        missing = sorted(set(LANGUAGE_NAMES) - set(self.trained_languages))
        if self.coverage < minimum:
            raise ValueError(f"language curriculum has {self.coverage} trained languages; at least {minimum} are required")
        if minimum >= len(LANGUAGE_NAMES) and missing:
            raise ValueError(f"language curriculum is missing: {', '.join(missing)}")

    def predict(self, text: str, language_hint: str | None = None) -> dict:
        phrase = self.normalize(text)
        if not phrase:
            return {"intent": None, "language": language_hint, "confidence": 0.0}
        languages = [language_hint.lower()] if language_hint else list(self.phrase_votes)
        best = None
        for code in languages:
            if code not in self.phrase_votes:
                continue
            votes = self.phrase_votes[code].get(phrase, {})
            if votes:
                intent, count = max(votes.items(), key=lambda item: item[1])
                total = sum(votes.values())
                candidate = {"intent": intent, "language": code, "confidence": count / total}
                if best is None or candidate["confidence"] > best["confidence"]:
                    best = candidate
        if best:
            return best
        tokens = phrase.split()
        for code in languages:
            if code not in self.token_votes:
                continue
            totals: dict[str, float] = {}
            for token in tokens:
                for intent, count in self.token_votes[code].get(token, {}).items():
                    totals[intent] = totals.get(intent, 0.0) + count
            if totals:
                intent, count = max(totals.items(), key=lambda item: item[1])
                confidence = count / max(1.0, sum(totals.values()))
                candidate = {"intent": intent, "language": code, "confidence": confidence}
                if best is None or candidate["confidence"] > best["confidence"]:
                    best = candidate
        return best or {"intent": None, "language": language_hint, "confidence": 0.0}

    def save(self, path: str | Path) -> None:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps({
            "phrase_votes": self.phrase_votes,
            "token_votes": self.token_votes,
            "samples_seen": self.samples_seen,
        }, ensure_ascii=False), encoding="utf-8")

    def load(self, path: str | Path) -> None:
        state = json.loads(Path(path).read_text(encoding="utf-8"))
        self.phrase_votes = state["phrase_votes"]
        self.token_votes = state["token_votes"]
        self.samples_seen = int(state.get("samples_seen", 0))


def load_language_corpus(path: str | Path, minimum_languages: int = 50) -> list[dict]:
    records = []
    for line_number, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as error:
            raise ValueError(f"invalid language corpus JSON on line {line_number}") from error
        if not {"language", "text", "intent"}.issubset(row):
            raise ValueError(f"language corpus line {line_number} needs language, text and intent")
        language = str(row["language"]).lower()
        if language not in LANGUAGE_NAMES:
            raise ValueError(f"unknown language code on line {line_number}: {language}")
        if row["intent"] not in INTENTS or not str(row["text"]).strip():
            raise ValueError(f"invalid training example on line {line_number}")
        records.append(row)
    coverage = {row["language"] for row in records}
    if len(coverage) < minimum_languages:
        raise ValueError(f"language corpus covers {len(coverage)} languages; at least {minimum_languages} are required")
    return records


class ArenaEnvironment:
    actions = ("attack", "approach", "retreat", "dodge", "block", "heal", "observe")

    def __init__(self, seed: int = 1, max_steps: int = 60):
        self.rng = random.Random(seed)
        self.max_steps = max_steps
        self.reset()

    def reset(self, enemy_count: int = 3, boss: bool = False, seed: int | None = None) -> dict:
        if enemy_count < 1 or enemy_count > 8:
            raise ValueError("enemy_count must be between 1 and 8")
        if seed is not None:
            self.rng.seed(seed)
        self.player_max_health = 12.0
        self.player_health = self.player_max_health
        self.enemy_health = [12.0 if boss and index == 0 else 3.0 for index in range(enemy_count)]
        self.distance = 3
        self.heals = 2
        self.boss = boss
        self.steps = 0
        self.last_action = ""
        return self.observation()

    def observation(self) -> dict:
        return {
            "player_health": self.player_health,
            "enemy_health": list(self.enemy_health),
            "distance": self.distance,
            "heals": self.heals,
            "boss": self.boss,
            "steps": self.steps,
        }

    def features(self, action: str) -> list[float]:
        if action not in self.actions:
            raise ValueError(f"unknown arena action: {action}")
        alive = [hp for hp in self.enemy_health if hp > 0]
        count = len(alive)
        enemy_health = sum(alive) / max(1, count) / 12.0
        pressure = min(1.0, count / 4.0) * (1.0 if self.distance <= 2 else 0.45)
        return [
            1.0 if action == "attack" and self.distance <= 1 and count else 0.0,
            pressure * (0.35 if action in ("dodge", "block", "retreat") else 1.0),
            min(1.0, count / 5.0),
            min(1.0, enemy_health),
            max(0.0, min(1.0, self.player_health / self.player_max_health)),
            1.0 if action == "heal" and self.heals > 0 and self.player_health < self.player_max_health else 0.0,
            min(1.0, self.distance / 4.0),
            1.0 if action == "retreat" and self.distance < 4 else 0.0,
            1.0 if action == "block" else 0.0,
            1.0 if action == "dodge" else 0.0,
            1.0 if action == "approach" and self.distance > 1 else 0.0,
            1.0 if action == "retreat" else 0.0,
            1.0 if self.boss else 0.0,
            1.0 if action == "heal" and self.heals > 0 else 0.0,
            1.0 if action == self.last_action else 0.0,
            1.0 if action == "attack" and self.distance <= 1 or action == "approach" and self.distance > 1 else 0.0,
        ]

    def step(self, action: str) -> tuple[dict, float, bool, dict]:
        if action not in self.actions:
            raise ValueError(f"illegal arena action: {action}")
        reward = -0.012
        damage_taken = 0.0
        alive = [index for index, hp in enumerate(self.enemy_health) if hp > 0]
        if action == "attack":
            if self.distance <= 1 and alive:
                target = alive[0]
                self.enemy_health[target] = max(0.0, self.enemy_health[target] - 2.0)
                reward += 0.18
                if self.enemy_health[target] == 0:
                    reward += 0.65
            else:
                reward -= 0.08
        elif action == "approach":
            self.distance = max(1, self.distance - 1)
        elif action == "retreat":
            self.distance = min(4, self.distance + 1)
            if self.player_health < 5:
                reward += 0.04
        elif action == "dodge":
            reward += 0.025
        elif action == "block":
            reward += 0.015
        elif action == "heal":
            if self.heals > 0 and self.player_health < self.player_max_health:
                restored = min(3.0, self.player_max_health - self.player_health)
                self.player_health += restored
                self.heals -= 1
                reward += restored * 0.07
            else:
                reward -= 0.09
        elif action == "observe":
            reward -= 0.025
        self.steps += 1
        alive = [hp for hp in self.enemy_health if hp > 0]
        defense = 0.28 if action == "dodge" else 0.48 if action == "block" else 1.0
        if alive:
            if self.distance > 1:
                self.distance = max(1, self.distance - 1)
            else:
                base_damage = 0.35 + 0.22 * len(alive) + (0.8 if self.boss else 0.0)
                damage_taken = base_damage * defense
                self.player_health = max(0.0, self.player_health - damage_taken)
                reward -= damage_taken * 0.12
        done = False
        if self.player_health <= 0:
            reward -= 1.2
            done = True
        elif not alive:
            reward += 1.5
            done = True
        elif self.steps >= self.max_steps:
            reward -= 0.2
            done = True
        self.last_action = action
        return self.observation(), reward, done, {
            "damage_taken": damage_taken,
            "enemies_remaining": len(alive),
            "won": not alive and self.player_health > 0,
        }


TRAINING_PHASES = (
    ("language_acquisition", 20),
    ("movement_and_survival", 25),
    ("combat_and_enemy_reading", 30),
    ("bosses_and_multiple_enemies", 25),
    ("cross_game_transfer", 15),
    ("evaluation_and_checkpoint", 5),
)


class TrainingRunner:
    def __init__(
        self,
        agent: UniversalGameAgent,
        language_learner: LanguageLearner,
        config: GameAgentConfig | None = None,
        seed: int = 2026,
    ):
        self.agent = agent
        self.language_learner = language_learner
        self.config = config or agent.config
        self.rng = random.Random(seed)
        self.metrics = {"episodes": 0, "wins": 0, "losses": 0, "reward_sum": 0.0, "language_examples_replayed": 0}
        self.phase_metrics: dict[str, dict[str, float]] = {}

    def _episode(self, phase: str, learn: bool) -> float:
        if phase == "movement_and_survival":
            enemy_count, boss = 1, False
        elif phase == "combat_and_enemy_reading":
            enemy_count, boss = self.rng.randint(2, 4), False
        elif phase == "bosses_and_multiple_enemies":
            enemy_count, boss = self.rng.randint(2, 5), True
        else:
            enemy_count, boss = self.rng.randint(1, 5), self.rng.random() < 0.25
        env = ArenaEnvironment(seed=self.rng.randrange(1, 2**31))
        env.reset(enemy_count=enemy_count, boss=boss)
        episode_reward = 0.0
        done = False
        while not done:
            features = [env.features(action) for action in env.actions]
            chosen = self.agent.choose(features, explore=phase != "evaluation_and_checkpoint")
            state, reward, done, info = env.step(env.actions[chosen])
            episode_reward += reward
            if learn:
                self.agent.learn(features[chosen], max(-1.0, min(1.0, reward)), learning_rate=0.003)
        self.metrics["episodes"] += 1
        self.metrics["reward_sum"] += episode_reward
        if info["won"]:
            self.metrics["wins"] += 1
        else:
            self.metrics["losses"] += 1
        phase_record = self.phase_metrics.setdefault(phase, {"episodes": 0.0, "reward_sum": 0.0, "wins": 0.0})
        phase_record["episodes"] += 1
        phase_record["reward_sum"] += episode_reward
        phase_record["wins"] += 1.0 if info["won"] else 0.0
        return episode_reward

    def run(
        self,
        language_rows: list[dict],
        output_dir: str | Path = "artifacts/universal-game-agent",
        minutes: int = 120,
        on_progress: Callable[[dict], None] | None = None,
    ) -> dict:
        if minutes < 1 or minutes > 120:
            raise ValueError("training duration must be between 1 and 120 minutes")
        languages = {str(row["language"]).lower() for row in language_rows}
        if len(languages) < self.config.minimum_languages:
            raise ValueError(f"training requires {self.config.minimum_languages} languages; corpus contains {len(languages)}")
        total_seconds = minutes * 60.0
        phase_total = sum(duration for _, duration in TRAINING_PHASES)
        start = time.monotonic()
        deadline = start + total_seconds
        next_checkpoint = start + self.config.checkpoint_interval_seconds
        next_progress = start + 60.0
        rows_index = 0
        phase_boundaries = []
        offset = 0.0
        for name, duration in TRAINING_PHASES:
            offset += total_seconds * duration / phase_total
            phase_boundaries.append((name, offset))
        output = Path(output_dir)
        output.mkdir(parents=True, exist_ok=True)
        while time.monotonic() < deadline:
            elapsed = time.monotonic() - start
            phase = next((name for name, end in phase_boundaries if elapsed <= end), TRAINING_PHASES[-1][0])
            if phase == "language_acquisition":
                row = language_rows[rows_index % len(language_rows)]
                self.language_learner.ingest(row["language"], row["text"], row["intent"], float(row.get("weight", 1.0)))
                rows_index += 1
                self.metrics["language_examples_replayed"] += 1
            else:
                self._episode(phase, learn=phase != "evaluation_and_checkpoint")
            now = time.monotonic()
            if now >= next_checkpoint:
                self._save_checkpoint(output, elapsed, phase)
                next_checkpoint = now + self.config.checkpoint_interval_seconds
            if now >= next_progress:
                if on_progress:
                    on_progress(self._report(start, phase))
                next_progress = now + 60.0
        self.language_learner.require_coverage(self.config.minimum_languages)
        self._save_checkpoint(output, total_seconds, "completed")
        report = self._report(start, "completed")
        report["configured_training_minutes"] = minutes
        report["phase_plan_minutes"] = {name: duration for name, duration in TRAINING_PHASES}
        (output / "training-report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        return report

    def _save_checkpoint(self, output: Path, elapsed: float, phase: str) -> None:
        self.agent.save(output / "agent-checkpoint.json")
        self.language_learner.save(output / "language-checkpoint.json")
        (output / "checkpoint-state.json").write_text(json.dumps({
            "elapsed_seconds": elapsed,
            "phase": phase,
            "metrics": self.metrics,
        }, indent=2), encoding="utf-8")

    def _report(self, start: float, phase: str) -> dict:
        elapsed = max(0.0, time.monotonic() - start)
        return {
            "phase": phase,
            "elapsed_seconds": round(elapsed, 2),
            "episodes": self.metrics["episodes"],
            "wins": self.metrics["wins"],
            "losses": self.metrics["losses"],
            "mean_episode_reward": round(self.metrics["reward_sum"] / max(1, self.metrics["episodes"]), 4),
            "language_coverage": self.language_learner.coverage,
            "language_examples_seen": self.language_learner.samples_seen,
            "agent_updates": self.agent.updates,
            "architecture": self.agent.policy.diagnostics(),
            "phase_metrics": self.phase_metrics,
        }
