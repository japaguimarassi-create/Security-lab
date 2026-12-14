import argparse
import json
import os
import time
import numpy as np

from multiagent import (
    SUPERVISOR_ACTIONS,
    SUPERVISOR_FEATURES,
    generate_role_datasets,
    generate_supervisor_dataset,
)
from simulator import ACTIONS
from train import RuntimeStudent, WideNeuralNetwork, write_luau_policy

BASE = os.path.dirname(__file__)
OUTPUT = os.path.join(BASE, "artifacts")
SHARED = os.path.join(BASE, "../src/shared")

def split_dataset(features, labels, values, seed):
    rng = np.random.default_rng(seed)
    order = rng.permutation(len(features))
    split = max(1, int(len(order) * 0.82))
    train_ids = order[:split]
    validation_ids = order[split:]
    return (
        features[train_ids],
        labels[train_ids],
        values[train_ids],
        features[validation_ids],
        labels[validation_ids],
        values[validation_ids],
    )

def student_payload(student, actions):
    return {
        "architecture": {
            "type": "runtime_agent_mlp",
            "inputs": len(student.mean),
            "hidden": int(student.w1.shape[1]),
            "outputs": len(actions),
        },
        "actions": list(actions),
        "input_mean": student.mean.tolist(),
        "input_std": student.std.tolist(),
        "w1": student.w1.tolist(),
        "b1": student.b1.tolist(),
        "w2": student.w2.tolist(),
        "b2": student.b2.tolist(),
    }

def train_wide_supervisor(features, labels, values, epochs, batch_size, seed):
    x_train, y_train, v_train, x_val, y_val, _ = split_dataset(features, labels, values, seed)
    network = WideNeuralNetwork(seed=seed)
    rng = np.random.default_rng(seed)
    history = []
    started = time.time()
    for epoch in range(epochs):
        order = rng.permutation(len(x_train))
        losses = []
        for start in range(0, len(order), batch_size):
            indices = order[start:start + batch_size]
            losses.append(network.train_batch(x_train[indices], y_train[indices], v_train[indices], 0.0012))
        history.append({
            "epoch": epoch + 1,
            "loss": float(np.mean([item[0] for item in losses])),
            "action_loss": float(np.mean([item[1] for item in losses])),
            "value_loss": float(np.mean([item[2] for item in losses])),
            "validation_accuracy": float(network.accuracy(x_val, y_val)),
        })
    wide_accuracy = float(network.accuracy(x_val, y_val))
    np.savez_compressed(
        os.path.join(OUTPUT, "supervisor_wide.npz"),
        input_weights=network.input_weights,
        input_bias=network.input_bias,
        kernels=network.kernels,
        layer_bias=network.layer_bias,
        head_weights=network.head_weights,
        head_bias=network.head_bias,
        width=np.asarray([network.width], dtype=np.int32),
        depth=np.asarray([network.total_layers], dtype=np.int32),
    )
    student = RuntimeStudent(
        np.mean(x_train, axis=0),
        np.std(x_train, axis=0),
        seed=seed + 1,
    )
    student.train(x_train, y_train, epochs=110, batch_size=128)
    student_accuracy = float(student.accuracy(x_val, y_val))
    payload = student_payload(student, SUPERVISOR_ACTIONS)
    with open(os.path.join(OUTPUT, "supervisor_student.json"), "w", encoding="utf-8") as handle:
        json.dump(payload, handle, separators=(",", ":"))
    write_luau_policy(payload, os.path.join(SHARED, "SupervisorPolicy.lua"), actions=SUPERVISOR_ACTIONS)
    return {
        "wide_validation_accuracy": wide_accuracy,
        "runtime_validation_accuracy": student_accuracy,
        "history": history,
        "train_samples": int(len(x_train)),
        "validation_samples": int(len(x_val)),
        "elapsed_seconds": round(time.time() - started, 2),
    }

def train_role_policies(datasets, epochs):
    results = {}
    for index, role in enumerate(("Citizen", "Bandit", "Police")):
        features, labels, values, scenario_ids = datasets[role]
        x_train, y_train, _, x_val, y_val, _ = split_dataset(features, labels, values, 9300 + index)
        student = RuntimeStudent(
            np.mean(x_train, axis=0),
            np.std(x_train, axis=0),
            seed=1200 + index,
        )
        started = time.time()
        student.train(x_train, y_train, epochs=epochs, batch_size=128)
        accuracy = float(student.accuracy(x_val, y_val))
        payload = student_payload(student, ACTIONS)
        with open(os.path.join(OUTPUT, "agent_" + role.lower() + ".json"), "w", encoding="utf-8") as handle:
            json.dump(payload, handle, separators=(",", ":"))
        write_luau_policy(
            payload,
            os.path.join(SHARED, "AgentPolicy" + role + ".lua"),
            actions=ACTIONS,
        )
        results[role] = {
            "samples": int(len(features)),
            "train_samples": int(len(x_train)),
            "validation_samples": int(len(x_val)),
            "validation_agreement": accuracy,
            "scenarios": sorted(set(int(value) for value in scenario_ids.tolist())),
            "epochs": epochs,
            "elapsed_seconds": round(time.time() - started, 2),
        }
    return results

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--episodes", type=int, default=960)
    parser.add_argument("--steps", type=int, default=14)
    parser.add_argument("--supervisor-samples", type=int, default=12000)
    parser.add_argument("--supervisor-epochs", type=int, default=3)
    parser.add_argument("--agent-epochs", type=int, default=100)
    parser.add_argument("--batch-size", type=int, default=64)
    args = parser.parse_args()

    os.makedirs(OUTPUT, exist_ok=True)
    os.makedirs(SHARED, exist_ok=True)
    started = time.time()

    supervisor_features, supervisor_labels, supervisor_values, regimes = generate_supervisor_dataset(
        args.supervisor_samples,
        seed=41731,
    )
    supervisor = train_wide_supervisor(
        supervisor_features,
        supervisor_labels,
        supervisor_values,
        args.supervisor_epochs,
        args.batch_size,
        41731,
    )

    role_datasets = generate_role_datasets(args.episodes, args.steps, seed=41721)
    roles = train_role_policies(role_datasets, args.agent_epochs)

    metrics = {
        "architecture": {
            "supervisor": "VioletSparseDeep20K",
            "supervisor_neurons_per_layer": 20000,
            "supervisor_layers": 20,
            "supervisor_hidden_neuron_slots": 400000,
            "supervisor_runtime_student_hidden": 32,
            "specialist_agents": ["Citizen", "Bandit", "Police"],
            "specialist_runtime_hidden": 32,
            "shared_observation_features": len(SUPERVISOR_FEATURES),
            "supervisor_actions": list(SUPERVISOR_ACTIONS),
            "specialist_actions": list(ACTIONS),
        },
        "supervisor": {
            **supervisor,
            "samples": int(len(supervisor_features)),
            "teacher_regime_counts": {
                name: int(np.sum(regimes == index))
                for index, name in enumerate(SUPERVISOR_ACTIONS)
            },
            "teacher": "synthetic strategic rules over generated district states",
        },
        "specialists": roles,
        "total_elapsed_seconds": round(time.time() - started, 2),
    }
    with open(os.path.join(OUTPUT, "multiagent_metrics.json"), "w", encoding="utf-8") as handle:
        json.dump(metrics, handle, indent=2)
    print(json.dumps(metrics, indent=2))
    print("Saved the 20K x 20 strategic supervisor, compact supervisor and three specialist NPC policies.")

if __name__ == "__main__":
    main()
