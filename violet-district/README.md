# Violet District

Independent Roblox experience foundation in Security-lab, branch `feature/violet-district`.

## Game foundation

- Rojo project with Luau server and client code.
- Procedural combat arena, long bridge and separate town district.
- Citizen, bandit and police NPC archetypes.
- Server-controlled NPC movement, pursuit, retreat and close-range attacks.
- Thirty functional server-issued tools: 10 melee weapons, 10 firearms and 10 medical items. Damage, range, cooldowns and target checks are enforced on the server.
- Mobile tool activation, raycast-based hit detection, medical effects and optional violet impact effects.
- Server-validated palette access, game-pass purchase prompts and repeatable palette expansion products.
- First-combat, bridge-crossing, town-arrival and bandit-hunter badge award hooks.
- A generated neural-policy module used by NPCService.
- Mobile settings panel and configurable visual palettes.
- Server-side game-pass ownership checks, persistent Developer Product receipts and badge-awarding helpers.
- GitHub Actions place build and opt-in Roblox publishing workflow.

## Neural training

The training suite contains a 2D simulation with seven scenarios: pursuit, escape, combat, patrol, protection, rescue and obstacle avoidance. The action space has six decisions: approach, retreat, strafe left, strafe right, interact and recover.

The primary model has **20 hidden layers with 20,000 neuron positions per layer** (400,000 hidden neuron positions). The first recorded run achieved 93.16% validation action accuracy; the compact NPC policy achieved 94.84%. Each layer uses a circular three-neighbor convolution with shared weights. This weight-sharing design preserves the requested width and depth without allocating a fully dense 7.6-billion-weight network. The model learns action selection and a state-value estimate from simulation trajectories.

A separate 24-input, 32-hidden-unit policy is trained on the same simulated experiences and exported to `src/shared/NeuralPolicy.lua`. NPCService uses this compact policy at runtime. The full 20K × 20 model is a training/evaluation model; the compact policy is the Roblox runtime model.

## Training files

- `training/simulator.py`: multi-scenario 2D environment and teacher controller.
- `training/train.py`: 20K × 20 sparse/shared-weight neural training, runtime policy training, metrics and model export.
- `training/tests.py`: deterministic simulation and neural-network tests.
- `training/sim.lua`: standalone Lua baseline simulation.
- `training/train.lua`: Lua baseline policy export.
- `training/artifacts/wide_network.npz`: trained primary network weights.
- `training/artifacts/student_model.json`: compact runtime model data.
- `training/artifacts/metrics.json`: dataset, validation and scenario metrics.

The recorded validation scores are simulation-teacher agreement: pursuit 94.57%, escape 95.36%, combat 92.42%, patrol 94.82%, protection 92.99%, rescue 96.63% and obstacle avoidance 97.28%. These are not real-player win rates.

## Local training

Install Python 3.12 and NumPy, then run:

```bash
python -m pip install numpy==2.2.6
python violet-district/training/tests.py
python violet-district/training/train.py --episodes 640 --steps 12 --epochs 3
```

The trainer regenerates `src/shared/NeuralPolicy.lua` and writes the trained model and metrics under `training/artifacts`. Then build the Roblox place:

```bash
rojo build violet-district/default.project.json -o VioletDistrict.rbxlx
```

GitHub Actions runs the Lua and Python tests, trains both policies, commits the generated runtime policy and validation metrics to this branch, then builds and uploads the Roblox place plus model artifacts.

## Publishing

The manual publishing workflow requires `ROBLOX_API_KEY`, `ROBLOX_UNIVERSE_ID` and `ROBLOX_PLACE_ID` repository secrets. It publishes only to the explicitly configured Roblox place.

Roblox must issue the Universe ID, Place ID, badge IDs, game-pass IDs and Developer Product IDs. The current repository has working server-side purchase/receipt handlers and award hooks, but the IDs are placeholders until configured in Roblox Creator Dashboard. Publishing remains disabled until the required IDs and API key are configured. The project uses stylized violet impact effects rather than anatomical gore.
