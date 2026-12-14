import os
import sys
import tempfile
import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
from simulator import ACTIONS, FEATURE_COUNT, SCENARIOS, generate_dataset
from train import DEPTH, WIDTH, WideNeuralNetwork, RuntimeStudent

def main():
    first = generate_dataset(episodes=35, steps=5, seed=1234)
    second = generate_dataset(episodes=35, steps=5, seed=1234)
    assert np.array_equal(first[0], second[0])
    assert np.array_equal(first[1], second[1])
    assert first[0].shape[1] == FEATURE_COUNT
    assert set(first[1].tolist()).issubset(set(range(len(ACTIONS))))
    assert set(first[3].tolist()).issubset(set(range(len(SCENARIOS))))
    assert WIDTH == 20000 and DEPTH == 20
    network = WideNeuralNetwork(width=256, depth=3, seed=9)
    batch_x, batch_y = first[0][:8], first[1][:8]
    batch_v = first[2][:8]
    before, activation_layers, _ = network.forward(batch_x, cache=True)
    assert before.shape == (8, len(ACTIONS) + 1)
    assert len(activation_layers) == 3 and network.total_layers == 3
    loss, action_loss, value_loss = network.train_batch(batch_x, batch_y, batch_v, 0.001)
    after = network.forward(batch_x)
    assert np.isfinite(loss) and np.isfinite(action_loss) and np.isfinite(value_loss)
    assert np.all(np.isfinite(after))
    student = RuntimeStudent(np.mean(first[0], axis=0), np.std(first[0], axis=0))
    student.train(first[0][:128], first[1][:128], epochs=2, batch_size=32)
    assert student.forward(first[0][:4]).shape == (4, len(ACTIONS))
    assert 0.0 <= student.accuracy(first[0], first[1]) <= 1.0
    print("PASS: deterministic 2D scenarios, 20K x 20 architecture contract, deep-network backprop, runtime student.")

if __name__ == "__main__":
    main()
