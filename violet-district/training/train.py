import argparse
import json
import math
import os
import time
import numpy as np
from simulator import ACTIONS, FEATURE_COUNT, SCENARIOS, generate_dataset

WIDTH = 20000
DEPTH = 20
POOL_COUNT = 128
ACTION_COUNT = len(ACTIONS)

def softmax(values):
    shifted = values - np.max(values, axis=1, keepdims=True)
    exp = np.exp(shifted)
    return exp / np.sum(exp, axis=1, keepdims=True)

class Adam:
    def __init__(self, beta1=0.9, beta2=0.999, epsilon=1e-8):
        self.beta1 = beta1
        self.beta2 = beta2
        self.epsilon = epsilon
        self.step_count = 0
        self.moments = {}
        self.variances = {}

    def update(self, params, gradients, learning_rate):
        self.step_count += 1
        for name, parameter in params.items():
            gradient = np.clip(gradients[name], -5.0, 5.0)
            if name not in self.moments:
                self.moments[name] = np.zeros_like(parameter)
                self.variances[name] = np.zeros_like(parameter)
            moment = self.moments[name]
            variance = self.variances[name]
            moment *= self.beta1
            moment += (1.0 - self.beta1) * gradient
            variance *= self.beta2
            variance += (1.0 - self.beta2) * gradient * gradient
            corrected_moment = moment / (1.0 - self.beta1 ** self.step_count)
            corrected_variance = variance / (1.0 - self.beta2 ** self.step_count)
            parameter -= learning_rate * corrected_moment / (np.sqrt(corrected_variance) + self.epsilon)

class WideNeuralNetwork:
    def __init__(self, width=WIDTH, depth=DEPTH, seed=90817):
        self.width = width
        self.total_layers = depth
        self.depth = max(0, depth - 1)
        rng = np.random.default_rng(seed)
        self.input_weights = rng.normal(0.0, math.sqrt(1.0 / FEATURE_COUNT), (FEATURE_COUNT, width)).astype(np.float32)
        self.input_bias = rng.normal(0.0, 0.002, width).astype(np.float32)
        self.kernels = np.zeros((depth, 3), dtype=np.float32)
        self.kernels[:, 0] = 0.12
        self.kernels[:, 1] = 0.76
        self.kernels[:, 2] = 0.12
        self.layer_bias = np.zeros(depth, dtype=np.float32)
        self.head_weights = rng.normal(0.0, 0.025, (POOL_COUNT, ACTION_COUNT + 1)).astype(np.float32)
        self.head_bias = np.zeros(ACTION_COUNT + 1, dtype=np.float32)
        self.pools = []
        boundaries = np.linspace(0, width, POOL_COUNT + 1, dtype=np.int64)
        for index in range(POOL_COUNT):
            self.pools.append((int(boundaries[index]), int(boundaries[index + 1])))
        self.optimizer = Adam()

    def parameters(self):
        return {
            "input_weights": self.input_weights,
            "input_bias": self.input_bias,
            "kernels": self.kernels,
            "layer_bias": self.layer_bias,
            "head_weights": self.head_weights,
            "head_bias": self.head_bias,
        }

    def forward(self, features, cache=False):
        activations = [np.tanh(features @ self.input_weights + self.input_bias).astype(np.float32)]
        for layer in range(self.depth):
            previous = activations[-1]
            z = (
                self.kernels[layer, 0] * np.roll(previous, 1, axis=1)
                + self.kernels[layer, 1] * previous
                + self.kernels[layer, 2] * np.roll(previous, -1, axis=1)
                + self.layer_bias[layer]
            )
            activations.append(np.tanh(z).astype(np.float32))
        final = activations[-1]
        pooled = np.stack([final[:, start:end].mean(axis=1) for start, end in self.pools], axis=1)
        output = pooled @ self.head_weights + self.head_bias
        if cache:
            return output, activations, pooled
        return output

    def train_batch(self, features, labels, values, learning_rate):
        output, activations, pooled = self.forward(features, cache=True)
        probabilities = softmax(output[:, :ACTION_COUNT])
        batch_size = len(features)
        row_indices = np.arange(batch_size)
        chosen = np.maximum(probabilities[row_indices, labels], 1e-9)
        action_loss = float(-np.mean(np.log(chosen)))
        value_error = output[:, ACTION_COUNT] - values
        value_loss = float(0.05 * np.mean(value_error * value_error))
        gradients = {}
        d_output = np.zeros_like(output)
        d_output[:, :ACTION_COUNT] = probabilities
        d_output[row_indices, labels] -= 1.0
        d_output[:, :ACTION_COUNT] /= batch_size
        d_output[:, ACTION_COUNT] = 0.1 * value_error / batch_size
        gradients["head_weights"] = pooled.T @ d_output
        gradients["head_bias"] = np.sum(d_output, axis=0)
        d_pooled = d_output @ self.head_weights.T
        d_activation = np.zeros_like(activations[-1])
        for index, (start, end) in enumerate(self.pools):
            d_activation[:, start:end] = d_pooled[:, index:index + 1] / float(end - start)
        gradients["kernels"] = np.zeros_like(self.kernels)
        gradients["layer_bias"] = np.zeros_like(self.layer_bias)
        for layer in range(self.depth - 1, -1, -1):
            previous = activations[layer]
            current = activations[layer + 1]
            d_z = d_activation * (1.0 - current * current)
            gradients["kernels"][layer, 0] = np.sum(d_z * np.roll(previous, 1, axis=1))
            gradients["kernels"][layer, 1] = np.sum(d_z * previous)
            gradients["kernels"][layer, 2] = np.sum(d_z * np.roll(previous, -1, axis=1))
            gradients["layer_bias"][layer] = np.sum(d_z)
            d_activation = (
                self.kernels[layer, 0] * np.roll(d_z, -1, axis=1)
                + self.kernels[layer, 1] * d_z
                + self.kernels[layer, 2] * np.roll(d_z, 1, axis=1)
            )
        input_z_gradient = d_activation * (1.0 - activations[0] * activations[0])
        gradients["input_weights"] = features.T @ input_z_gradient
        gradients["input_bias"] = np.sum(input_z_gradient, axis=0)
        self.optimizer.update(self.parameters(), gradients, learning_rate)
        return action_loss + value_loss, action_loss, value_loss

    def accuracy(self, features, labels, batch_size=32):
        correct = 0
        total = 0
        for start in range(0, len(features), batch_size):
            end = min(start + batch_size, len(features))
            output = self.forward(features[start:end])
            predicted = np.argmax(output[:, :ACTION_COUNT], axis=1)
            correct += int(np.sum(predicted == labels[start:end]))
            total += end - start
        return correct / max(total, 1)

class RuntimeStudent:
    def __init__(self, feature_mean, feature_std, hidden=32, seed=127):
        rng = np.random.default_rng(seed)
        self.mean = feature_mean.astype(np.float32)
        self.std = np.maximum(feature_std, 0.08).astype(np.float32)
        self.w1 = rng.normal(0.0, math.sqrt(2.0 / FEATURE_COUNT), (FEATURE_COUNT, hidden)).astype(np.float32)
        self.b1 = np.zeros(hidden, dtype=np.float32)
        self.w2 = rng.normal(0.0, math.sqrt(2.0 / hidden), (hidden, ACTION_COUNT)).astype(np.float32)
        self.b2 = np.zeros(ACTION_COUNT, dtype=np.float32)
        self.optimizer = Adam()

    def forward(self, features, cache=False):
        normalized = (features - self.mean) / self.std
        hidden = np.tanh(normalized @ self.w1 + self.b1)
        logits = hidden @ self.w2 + self.b2
        if cache:
            return logits, normalized, hidden
        return logits

    def train(self, features, labels, epochs=110, batch_size=128):
        rng = np.random.default_rng(52217)
        for epoch in range(epochs):
            order = rng.permutation(len(features))
            for start in range(0, len(order), batch_size):
                indices = order[start:start + batch_size]
                batch = features[indices]
                targets = labels[indices]
                logits, normalized, hidden = self.forward(batch, cache=True)
                probabilities = softmax(logits)
                d_logits = probabilities
                d_logits[np.arange(len(indices)), targets] -= 1.0
                d_logits /= len(indices)
                gradients = {
                    "w2": hidden.T @ d_logits,
                    "b2": np.sum(d_logits, axis=0),
                }
                d_hidden = (d_logits @ self.w2.T) * (1.0 - hidden * hidden)
                gradients["w1"] = normalized.T @ d_hidden
                gradients["b1"] = np.sum(d_hidden, axis=0)
                params = {"w1": self.w1, "b1": self.b1, "w2": self.w2, "b2": self.b2}
                self.optimizer.update(params, gradients, 0.0015)

    def accuracy(self, features, labels):
        return float(np.mean(np.argmax(self.forward(features), axis=1) == labels))

    def export(self, output_dir):
        payload = {
            "architecture": {"type": "runtime_student_mlp", "inputs": FEATURE_COUNT, "hidden": int(self.w1.shape[1]), "outputs": ACTION_COUNT},
            "actions": list(ACTIONS),
            "input_mean": self.mean.tolist(),
            "input_std": self.std.tolist(),
            "w1": self.w1.tolist(),
            "b1": self.b1.tolist(),
            "w2": self.w2.tolist(),
            "b2": self.b2.tolist(),
        }
        with open(os.path.join(output_dir, "student_model.json"), "w", encoding="utf-8") as handle:
            json.dump(payload, handle, separators=(",", ":"))
        write_luau_policy(payload, os.path.join(os.path.dirname(__file__), "../src/shared/NeuralPolicy.lua"))

def lua_number(value):
    return format(float(value), ".8g")

def lua_vector(values):
    return "{ " + ", ".join(lua_number(value) for value in values) + " }"

def lua_matrix(matrix):
    return "{\n" + ",\n".join("    " + lua_vector(row) for row in matrix) + "\n}"

def write_luau_policy(payload, path, actions=ACTIONS):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    lines = [
        "local Mean = " + lua_vector(payload["input_mean"]),
        "local Std = " + lua_vector(payload["input_std"]),
        "local B1 = " + lua_vector(payload["b1"]),
        "local B2 = " + lua_vector(payload["b2"]),
        "local W1 = " + lua_matrix(payload["w1"]),
        "local W2 = " + lua_matrix(payload["w2"]),
        "local Policy = {}",
        "",
        "function Policy.Predict(features)",
        "    local hidden = table.create(#B1, 0)",
        "    for j = 1, #B1 do",
        "        local value = B1[j]",
        "        for i = 1, #Mean do",
        "            local raw = tonumber(features[i]) or 0",
        "            value += ((raw - Mean[i]) / Std[i]) * W1[i][j]",
        "        end",
        "        hidden[j] = math.tanh(value)",
        "    end",
        "    local bestIndex, bestValue = 1, -math.huge",
        "    for action = 1, #B2 do",
        "        local value = B2[action]",
        "        for j = 1, #hidden do value += hidden[j] * W2[j][action] end",
        "        if value > bestValue then bestValue, bestIndex = value, action end",
        "    end",
        "    return bestIndex",
        "end",
        "",
        "Policy.Actions = { " + ", ".join('"' + action + '"' for action in actions) + " }",
        "Policy.Architecture = { Inputs = " + str(len(payload["input_mean"])) + ", Hidden = " + str(len(payload["b1"])) + ", Outputs = " + str(len(actions)) + " }",
        "",
        "return Policy",
        "",
    ]
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--episodes", type=int, default=640)
    parser.add_argument("--steps", type=int, default=12)
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--width", type=int, default=WIDTH)
    parser.add_argument("--depth", type=int, default=DEPTH)
    args = parser.parse_args()
    np.random.seed(41721)
    output_dir = os.path.join(os.path.dirname(__file__), "artifacts")
    os.makedirs(output_dir, exist_ok=True)
    started = time.time()
    features, labels, values, scenario_ids = generate_dataset(args.episodes, args.steps, 41721)
    rng = np.random.default_rng(41721)
    order = rng.permutation(len(features))
    split = max(1, int(len(order) * 0.82))
    train_indices, validation_indices = order[:split], order[split:]
    x_train, y_train, v_train = features[train_indices], labels[train_indices], values[train_indices]
    x_validation, y_validation = features[validation_indices], labels[validation_indices]
    network = WideNeuralNetwork(args.width, args.depth)
    history = []
    for epoch in range(args.epochs):
        epoch_order = rng.permutation(len(x_train))
        batch_losses = []
        for start in range(0, len(epoch_order), args.batch_size):
            indices = epoch_order[start:start + args.batch_size]
            loss, action_loss, value_loss = network.train_batch(
                x_train[indices], y_train[indices], v_train[indices], 0.0012
            )
            batch_losses.append((loss, action_loss, value_loss))
        history.append({
            "epoch": epoch + 1,
            "loss": float(np.mean([row[0] for row in batch_losses])),
            "action_loss": float(np.mean([row[1] for row in batch_losses])),
            "value_loss": float(np.mean([row[2] for row in batch_losses])),
            "validation_accuracy": network.accuracy(x_validation, y_validation),
        })
    wide_accuracy = network.accuracy(x_validation, y_validation)
    feature_mean = np.mean(x_train, axis=0)
    feature_std = np.std(x_train, axis=0)
    student = RuntimeStudent(feature_mean, feature_std)
    student.train(x_train, y_train)
    student_accuracy = student.accuracy(x_validation, y_validation)
    student.export(output_dir)
    np.savez_compressed(
        os.path.join(output_dir, "wide_network.npz"),
        input_weights=network.input_weights,
        input_bias=network.input_bias,
        kernels=network.kernels,
        layer_bias=network.layer_bias,
        head_weights=network.head_weights,
        head_bias=network.head_bias,
        width=np.asarray([network.width], dtype=np.int32),
        depth=np.asarray([network.total_layers], dtype=np.int32),
    )
    scenario_accuracy = {}
    student_predictions = np.argmax(student.forward(x_validation), axis=1)
    validation_scenarios = scenario_ids[validation_indices]
    for index, name in enumerate(SCENARIOS):
        mask = validation_scenarios == index
        if np.any(mask):
            scenario_accuracy[name] = float(np.mean(student_predictions[mask] == y_validation[mask]))
    metrics = {
        "architecture": {
            "name": "VioletSparseDeep20K",
            "neurons_per_layer": args.width,
            "layers": args.depth,
            "total_hidden_neuron_slots": args.width * args.depth,
            "connectivity": "circular 3-neighbor shared kernels",
            "parameter_sharing": "position-shared convolution kernels",
            "runtime_policy": "32-unit student MLP exported to Luau",
        },
        "training": {
            "episodes": args.episodes,
            "steps_per_episode_max": args.steps,
            "samples": int(len(features)),
            "train_samples": int(len(x_train)),
            "validation_samples": int(len(x_validation)),
            "epochs": args.epochs,
            "batch_size": args.batch_size,
            "seed": 41721,
            "wide_validation_accuracy": float(wide_accuracy),
            "runtime_policy_validation_accuracy": float(student_accuracy),
            "scenario_validation_accuracy": scenario_accuracy,
            "history": history,
            "elapsed_seconds": round(time.time() - started, 2),
        },
        "tasks": list(SCENARIOS),
        "actions": list(ACTIONS),
    }
    with open(os.path.join(output_dir, "metrics.json"), "w", encoding="utf-8") as handle:
        json.dump(metrics, handle, indent=2)
    print(json.dumps(metrics, indent=2))
    print("Saved wide neural network, runtime student, metrics and Luau policy.")

if __name__ == "__main__":
    main()
