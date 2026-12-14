# Violet District

Independent Roblox experience foundation in Security-lab, branch feature/violet-district.

## Game foundation

- Rojo project with Luau server and client code.
- Procedural combat arena, long bridge and separate town district.
- Classic Roblox-inspired construction style: bold block geometry, square foundations larger than each building, clean façades, repeated rectangular windows, strong rooflines and coordinated material palettes.
- Town Hall, Police HQ, Medical Center, Market Hall, apartments, warehouse, bandit depot, arena towers, street lamps, fountain plaza and a structurally detailed bridge.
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

## Architecture assets

The world uses native Roblox Parts arranged into complete, named building models. Every building receives a square foundation plinth with visible overhang beyond its walls. The procedural versions are the playable fallback for mobile and for any failed imported asset.

The Meshy and Tripo 3D generation briefs are in violet-district/assets/3d-generation/ASSET_BRIEF.md. No imported GLB is claimed as generated yet. The connected Meshy account reported 0 available generation credits on 2026-12-14; Tripo generation requires a TRIPO_API_KEY repository secret. The manual generation workflow is prepared but has not been run.

### Generate 3D buildings

Run the **Violet District 3D Asset Generation** workflow on this branch. Choose one building or all eight architecture types, then choose Meshy, Tripo, or both. The workflow requests game-ready low-poly GLB models, validates their binary format and 20 MB upload ceiling, uploads each model through Roblox Open Cloud, waits for each Roblox asset operation to finish, and saves the returned asset IDs to assets/manifest.json and src/shared/GeneratedAssets.lua.

Required GitHub Actions repository secrets:

- MESHY_API_KEY
- TRIPO_API_KEY
- ROBLOX_API_KEY
- ROBLOX_USER_ID

The Roblox API key must have permission to create Model assets for the selected creator. Do not place API keys in source files or commit them. The workflow includes an explicit confirmation input because the 3D generation providers may consume paid credits. Choose provider=both to register both results; runtime prefers Tripo and falls back to Meshy. Each generated building is loaded by WorldBuilder using AssetService:LoadAssetAsync. When no uploaded asset ID exists or loading fails, the detailed procedural building remains active.

The current session's Meshy connector reported zero available credits on 2026-12-14. No Tripo API key was provided in this repository during implementation, so no external model generation or Roblox asset upload has been performed.

### Architecture design rules

- Classic Roblox proportions, low-poly block shapes and clean silhouettes.
- Every structure has a broad square/quadrangular foundation that visibly extends past the walls on all four sides.
- Strong plinths, rectangular windows, clear entrances, roof parapets, corner columns and simple readable details.
- Separate visual identity for civic, police, medical, market, residential, warehouse and bandit structures.
- Target about 12,000 faces per imported building and keep every GLB under Roblox's 20 MB per-model upload ceiling.
- Keep procedural architecture as the reliable mobile fallback.

## Neural training

The training suite contains a 2D simulation with seven scenarios: pursuit, escape, combat, patrol, protection, rescue and obstacle avoidance. The action space has six decisions: approach, retreat, strafe left, strafe right, interact and recover.

The primary model has **20 hidden layers with 20,000 neuron positions per layer** (400,000 hidden neuron positions). Its latest committed metrics record **93.24%** validation action accuracy; the compact NPC policy records **94.84%**. Each layer uses a circular three-neighbor convolution with shared weights. This weight-sharing design preserves the requested width and depth without allocating a fully dense 7.6-billion-weight network. The model learns action selection and a state-value estimate from simulation trajectories.

A separate 24-input, 32-hidden-unit policy is trained on the same simulated experiences and exported to src/shared/NeuralPolicy.lua. NPCService uses this compact policy at runtime. The full 20K × 20 model is a training/evaluation model; the compact policy is the Roblox runtime model. This is the current per-NPC policy, not a separately trained strategic supervisor coordinating three independent agent policies.

## Training files

- training/simulator.py: multi-scenario 2D environment and teacher controller.
- training/train.py: 20K × 20 sparse/shared-weight neural training, runtime policy training, metrics and model export.
- training/tests.py: deterministic simulation and neural-network tests.
- training/sim.lua: standalone Lua baseline simulation.
- training/train.lua: Lua baseline policy export.
- training/artifacts/wide_network.npz: trained primary network weights.
- training/artifacts/student_model.json: compact runtime model data.
- training/artifacts/metrics.json: dataset, validation and scenario metrics.

The recorded validation scores are simulation-teacher agreement: pursuit 94.57%, escape 95.36%, combat 92.42%, patrol 94.82%, protection 92.99%, rescue 96.63% and obstacle avoidance 97.28%. These are not real-player win rates.

## Local training

Install Python 3.12 and NumPy, then run: python -m pip install numpy==2.2.6; python violet-district/training/tests.py; python violet-district/training/train.py --episodes 640 --steps 12 --epochs 3.

The trainer regenerates src/shared/NeuralPolicy.lua and writes the trained model and metrics under training/artifacts. Then build the Roblox place with: rojo build violet-district/default.project.json -o VioletDistrict.rbxlx.

GitHub Actions runs the Lua and Python tests, trains both policies, commits the generated runtime policy and validation metrics to this branch, then builds and uploads the Roblox place plus neural artifacts.

## Publishing

The manual publishing workflow requires ROBLOX_API_KEY, ROBLOX_UNIVERSE_ID and ROBLOX_PLACE_ID repository secrets. It publishes only to the explicitly configured Roblox place.

Roblox must issue the Universe ID, Place ID, badge IDs, game-pass IDs and Developer Product IDs. The current repository has working server-side purchase/receipt handlers and award hooks, but the IDs are placeholders until configured in Roblox Creator Dashboard. Publishing remains disabled until the required IDs and API key are configured. The project uses stylized violet impact effects rather than anatomical gore.
