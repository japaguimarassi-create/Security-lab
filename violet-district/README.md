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
- Responsive mobile/desktop combat HUD, mobile settings panel and configurable visual palettes.
- Civilian emergency rescue: nearby Citizens or Police escort injured civilians to a curb, call a visible ambulance and load the patient for transport.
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

The NPC controller is hierarchical. A separate 20K × 20 strategic supervisor observes 24 district-wide signals and selects among PATROL, EVACUATE, INTERCEPT, PROTECT, BANDIT_PRESSURE and REGROUP. Its compact 32-unit student is exported to src/shared/SupervisorPolicy.lua. Three separately trained 24-input, 32-hidden-unit specialist policies control Citizens, Bandits and Police through AgentPolicyCitizen.lua, AgentPolicyBandit.lua and AgentPolicyPolice.lua. AgentPolicies.lua routes each NPC archetype to its own policy, while NPCService applies the supervisor's global strategy. The older NeuralPolicy.lua remains a fallback. Supervisor training currently uses synthetic strategic state regimes and a rule-based teacher; specialist training uses scenario-filtered simulation trajectories. Their reported validation agreement is teacher agreement, not real player win rates or proof of live-game performance.

## Training files

- training/simulator.py: multi-scenario 2D environment and teacher controller.
- training/train.py: primary 20K × 20 sparse/shared-weight neural training and compact action-policy export.
- training/multiagent.py: 24-feature strategic supervisor scenarios and separate citizen, bandit and police training datasets.
- training/train_agents.py: 20K × 20 supervisor training, compact supervisor distillation and three specialist policy training.
- training/tests.py: deterministic simulation and neural-network tests.
- training/sim.lua: standalone Lua baseline simulation.
- training/train.lua: Lua baseline policy export.
- training/artifacts/wide_network.npz: trained primary network weights.
- training/artifacts/student_model.json: compact runtime model data.
- training/artifacts/metrics.json: main-network dataset, validation and scenario metrics.
- training/artifacts/multiagent_metrics.json: supervisor and specialist validation metrics.
- training/artifacts/supervisor_wide.npz and supervisor_student.json: strategic supervisor weights and runtime student.
- training/artifacts/agent_citizen.json, agent_bandit.json and agent_police.json: specialist policy weights.

The recorded validation scores are simulation-teacher agreement: pursuit 94.57%, escape 95.36%, combat 92.42%, patrol 94.82%, protection 92.99%, rescue 96.63% and obstacle avoidance 97.28%. These are not real-player win rates.

## Local training

Install Python 3.12 and NumPy, then run: python -m pip install numpy==2.2.6; python violet-district/training/tests.py; python violet-district/training/train.py --episodes 640 --steps 12 --epochs 3.

The trainer regenerates src/shared/NeuralPolicy.lua and writes the trained model and metrics under training/artifacts. Then build the Roblox place with: rojo build violet-district/default.project.json -o VioletDistrict.rbxlx.

GitHub Actions runs Lua/Python tests, trains the primary network, the wide strategic supervisor and the three specialist policies, commits their generated Luau modules and metrics to this branch, then builds and uploads the Roblox place plus neural artifacts.

## Publishing

The publishing workflow uses the Roblox Assets API to update the explicitly configured existing place. It requires these GitHub Actions repository secrets:

- ROBLOX_API_KEY
- ROBLOX_PLACE_ID

Create the API key under your Roblox user account in Creator Dashboard. Add the target experience under Access Permissions and grant the publish operation (universe:publish). Group-owned API keys cannot be granted this permission. The Place ID is the number after /places/ in the experience's Creator Dashboard URL. Keep the key only in GitHub Actions Secrets; never commit it.

The release commit on this branch makes one guarded publication attempt. Later normal commits do not publish automatically. To publish another version manually, run **Violet District Publish** and type PUBLISH into its confirmation input. The workflow waits for Roblox's asynchronous operation and only reports success when Roblox confirms isPublished=true.

Publishing a place version does not by itself change the experience's audience visibility. For a public launch, set the experience's access/visibility to Public in Creator Dashboard and complete any Roblox eligibility or content-review steps shown there. Badge IDs, game-pass IDs and Developer Product IDs remain zero placeholders until configured in Creator Dashboard. The project uses stylized violet impact effects rather than anatomical gore.
