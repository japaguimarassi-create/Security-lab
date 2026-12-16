from __future__ import annotations

from typing import Any


BRAIN_PRESETS: dict[str, dict[str, Any]] = {
    "executive_cortex": {
        "analogy": "prefrontal and association cortex",
        "purpose": "task planning, goal maintenance and cross-map coordination",
        "routing_bias": {"planning": 1.0, "integration": 0.9},
    },
    "sensory_cortex": {
        "analogy": "sensory cortical systems",
        "purpose": "feature extraction and multimodal input classification",
        "routing_bias": {"perception": 1.0, "classification": 0.8},
    },
    "hippocampal_memory": {
        "analogy": "hippocampal formation",
        "purpose": "episodic indexing, association and retrieval",
        "routing_bias": {"memory_write": 0.9, "memory_recall": 1.0},
    },
    "cerebellar_predictor": {
        "analogy": "cerebellum",
        "purpose": "prediction, error correction and sequence refinement",
        "routing_bias": {"prediction": 1.0, "error_correction": 1.0},
    },
    "basal_ganglia_selector": {
        "analogy": "basal ganglia loops",
        "purpose": "candidate selection and reward-weighted action ranking",
        "routing_bias": {"selection": 1.0, "reward_update": 0.8},
    },
    "brainstem_reflex": {
        "analogy": "brainstem and spinal reflex circuits",
        "purpose": "fast bounded responses and state monitoring",
        "routing_bias": {"fast_path": 1.0, "state_monitoring": 0.8},
    },
    "limbic_value": {
        "analogy": "limbic and valuation systems",
        "purpose": "salience, relevance and value estimation",
        "routing_bias": {"salience": 0.9, "value_estimation": 1.0},
    },
    "motor_sequence": {
        "analogy": "motor cortex and premotor systems",
        "purpose": "ordered action and program-step sequencing",
        "routing_bias": {"sequence": 1.0, "execution_plan": 0.8},
    },
    "insect_mushroom_body": {
        "analogy": "insect mushroom bodies",
        "purpose": "sparse associative learning and context-dependent recall",
        "routing_bias": {"association": 1.0, "sparse_activation": 0.9},
    },
    "insect_central_complex": {
        "analogy": "insect central complex",
        "purpose": "orientation, state estimation and navigation-like planning",
        "routing_bias": {"orientation": 1.0, "state_estimation": 0.8},
    },
    "cephalopod_distributed_control": {
        "analogy": "distributed cephalopod nervous systems",
        "purpose": "parallel local processing with higher-level coordination",
        "routing_bias": {"local_control": 1.0, "global_coordination": 0.7},
    },
}


def get_preset(name: str) -> dict[str, Any]:
    try:
        return BRAIN_PRESETS[name]
    except KeyError as exc:
        raise ValueError(f"Unknown neural preset: {name}") from exc
