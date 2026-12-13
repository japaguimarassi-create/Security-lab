from __future__ import annotations

import json
import math
import os
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable


class CycleBusyError(RuntimeError):
    pass


class ContinuousController:
    """Serializes one-hour training windows and quality-gated checkpoint promotion."""

    def __init__(
        self,
        state_path: Path,
        cycle_seconds: int = 3600,
        learning_rate: float = 1e-5,
        minimum_improvement: float = 0.05,
        max_domain_regression: float = 2.0,
        max_non_improving_cycles: int = 5,
        minimum_absolute_score: float = 50.0,
        minimum_domain_score: float = 25.0,
        minimum_examples: int = 200,
    ) -> None:
        if cycle_seconds < 60:
            raise ValueError("cycle_seconds must be at least 60")
        if learning_rate <= 0:
            raise ValueError("learning_rate must be positive")
        if minimum_improvement < 0 or max_domain_regression < 0:
            raise ValueError("quality thresholds cannot be negative")
        if max_non_improving_cycles < 1:
            raise ValueError("max_non_improving_cycles must be positive")
        self.state_path = Path(state_path)
        self.lock_path = self.state_path.with_suffix(self.state_path.suffix + ".lock")
        self.cycle_seconds = cycle_seconds
        self.learning_rate = learning_rate
        self.minimum_improvement = minimum_improvement
        self.max_domain_regression = max_domain_regression
        self.max_non_improving_cycles = max_non_improving_cycles
        if not 0 <= minimum_absolute_score <= 100 or not 0 <= minimum_domain_score <= 100:
            raise ValueError("absolute score thresholds must be between 0 and 100")
        self.minimum_absolute_score = minimum_absolute_score
        self.minimum_domain_score = minimum_domain_score
        if minimum_examples < 1:
            raise ValueError("minimum_examples must be positive")
        self.minimum_examples = minimum_examples

    def _read_state(self) -> dict[str, Any]:
        if not self.state_path.is_file():
            return {
                "schema_version": 1,
                "cycle_index": 0,
                "status": "idle",
                "stable_checkpoint": None,
                "stable_metrics": None,
                "non_improving_cycles": 0,
                "learning_rate": self.learning_rate,
                "objective_weights": {},
                "domain_weights": {},
                "history": [],
            }
        try:
            value = json.loads(self.state_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"Cannot read controller state: {self.state_path}") from exc
        if value.get("schema_version") != 1:
            raise RuntimeError("Unsupported NEXUS controller state version")
        return value

    def _write_state(self, state: dict[str, Any]) -> None:
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.state_path.with_suffix(self.state_path.suffix + ".tmp")
        temporary.write_text(
            json.dumps(state, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        os.replace(temporary, self.state_path)

    @contextmanager
    def _exclusive_lock(self):
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            descriptor = os.open(str(self.lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError as exc:
            raise CycleBusyError("Another NEXUS controller is already running") from exc
        try:
            os.write(descriptor, f"{os.getpid()} {time.time()}".encode("ascii"))
            os.close(descriptor)
            yield
        finally:
            try:
                self.lock_path.unlink(missing_ok=True)
            except OSError:
                pass

    def _passes(self, candidate: dict[str, Any], stable: dict[str, Any] | None) -> bool:
        if candidate.get("passed") is not True:
            return False
        examples = candidate.get("example_count")
        if not isinstance(examples, int) or isinstance(examples, bool) or examples < self.minimum_examples:
            return False
        try:
            score = float(candidate["overall_score"])
        except (KeyError, TypeError, ValueError):
            return False
        if not math.isfinite(score) or not self.minimum_absolute_score <= score <= 100:
            return False
        candidate_domains = candidate.get("domain_scores", {})
        if not isinstance(candidate_domains, dict) or not candidate_domains:
            return False
        for domain_score in candidate_domains.values():
            try:
                value = float(domain_score)
            except (TypeError, ValueError):
                return False
            if not math.isfinite(value) or not self.minimum_domain_score <= value <= 100:
                return False
        if stable is None:
            return True
        try:
            stable_score = float(stable["overall_score"])
        except (KeyError, TypeError, ValueError):
            return False
        if score < stable_score + self.minimum_improvement:
            return False
        stable_domains = stable.get("domain_scores", {})
        if not isinstance(candidate_domains, dict) or not isinstance(stable_domains, dict):
            return False
        for domain, old_score in stable_domains.items():
            if domain not in candidate_domains:
                return False
            try:
                new_score = float(candidate_domains[domain])
                previous_score = float(old_score)
                if not math.isfinite(new_score) or not 0 <= new_score <= 100:
                    return False
                if not math.isfinite(previous_score) or not 0 <= previous_score <= 100:
                    return False
            except (TypeError, ValueError):
                return False
            if new_score < previous_score - self.max_domain_regression:
                return False
        return True

    def _adapt_controls(self, state: dict[str, Any], report: dict[str, Any] | None) -> None:
        current = float(state.get("learning_rate", self.learning_rate))
        state["learning_rate"] = max(1e-7, current * 0.7)
        if report and isinstance(report.get("domain_scores"), dict):
            scores = report["domain_scores"]
            numeric = []
            for domain, score in scores.items():
                try:
                    numeric.append((float(score), str(domain)))
                except (TypeError, ValueError):
                    continue
            if numeric:
                _, weakest = min(numeric)
                weights = state.setdefault("domain_weights", {})
                weights[weakest] = min(5.0, float(weights.get(weakest, 1.0)) * 1.25)

    def run_cycle(
        self,
        train_fn: Callable[[int, dict[str, Any]], str],
        evaluate_fn: Callable[[str, str | None], dict[str, Any]],
        promote_fn: Callable[[str], None],
        rollback_fn: Callable[[str | None], None],
    ) -> dict[str, Any]:
        with self._exclusive_lock():
            state = self._read_state()
            cycle_id = f"nexus-{state['cycle_index'] + 1:06d}-{uuid.uuid4().hex[:8]}"
            state["status"] = "training"
            state["active_cycle"] = cycle_id
            state["cycle_index"] += 1
            self._write_state(state)
            started = time.time()
            candidate_path = None
            report = None
            try:
                controls = {
                    "learning_rate": float(state.get("learning_rate", self.learning_rate)),
                    "objective_weights": dict(state.get("objective_weights", {})),
                    "domain_weights": dict(state.get("domain_weights", {})),
                    "resume_from_checkpoint": state.get("stable_checkpoint"),
                    "cycle_id": cycle_id,
                }
                candidate_path = train_fn(self.cycle_seconds, controls)
                if not candidate_path:
                    raise RuntimeError("Training callback did not return a candidate checkpoint")
                state["status"] = "evaluating"
                self._write_state(state)
                report = evaluate_fn(candidate_path, state.get("stable_checkpoint"))
                accepted = self._passes(report, state.get("stable_metrics"))
                if accepted:
                    promote_fn(candidate_path)
                    state["stable_checkpoint"] = candidate_path
                    state["stable_metrics"] = report
                    state["non_improving_cycles"] = 0
                    decision = "promoted"
                else:
                    rollback_fn(state.get("stable_checkpoint"))
                    state["non_improving_cycles"] = int(state.get("non_improving_cycles", 0)) + 1
                    self._adapt_controls(state, report)
                    decision = "rejected"
                result = {
                    "cycle_id": cycle_id,
                    "decision": decision,
                    "candidate_checkpoint": candidate_path,
                    "elapsed_seconds": round(time.time() - started, 2),
                    "evaluation": report,
                    "learning_rate_next": state["learning_rate"],
                }
                state.setdefault("history", []).append(result)
                state["history"] = state["history"][-100:]
                state["status"] = "stable" if accepted else "needs_improvement"
                state["active_cycle"] = None
                self._write_state(state)
                return result
            except Exception as exc:
                rollback_fn(state.get("stable_checkpoint"))
                state["non_improving_cycles"] = int(state.get("non_improving_cycles", 0)) + 1
                self._adapt_controls(state, report)
                result = {
                    "cycle_id": cycle_id,
                    "decision": "failed",
                    "candidate_checkpoint": candidate_path,
                    "elapsed_seconds": round(time.time() - started, 2),
                    "error": f"{type(exc).__name__}: {str(exc)[:500]}",
                }
                state.setdefault("history", []).append(result)
                state["history"] = state["history"][-100:]
                state["status"] = "needs_improvement"
                state["active_cycle"] = None
                self._write_state(state)
                return result

    def should_continue(self) -> bool:
        state = self._read_state()
        return int(state.get("non_improving_cycles", 0)) < self.max_non_improving_cycles

    def status(self) -> dict[str, Any]:
        return self._read_state()


    def run_forever(
        self,
        train_fn: Callable[[int, dict[str, Any]], str],
        evaluate_fn: Callable[[str, str | None], dict[str, Any]],
        promote_fn: Callable[[str], None],
        rollback_fn: Callable[[str | None], None],
        max_cycles: int | None = None,
        stop_requested: Callable[[], bool] | None = None,
        on_cycle: Callable[[dict[str, Any]], None] | None = None,
    ) -> list[dict[str, Any]]:
        """Run complete 60-minute cycles until stopped or the quality guard trips."""
        if max_cycles is not None and max_cycles < 1:
            raise ValueError("max_cycles must be positive when provided")
        results: list[dict[str, Any]] = []
        while self.should_continue():
            if max_cycles is not None and len(results) >= max_cycles:
                break
            if stop_requested is not None and stop_requested():
                break
            result = self.run_cycle(
                train_fn=train_fn,
                evaluate_fn=evaluate_fn,
                promote_fn=promote_fn,
                rollback_fn=rollback_fn,
            )
            results.append(result)
            if on_cycle is not None:
                on_cycle(result)
        return results
