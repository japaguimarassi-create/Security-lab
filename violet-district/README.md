# Violet District

Independent Roblox experience foundation in Security-lab, branch feature/violet-district.

## Included
- Rojo project layout and Luau server/client code.
- Procedural industrial arena, bridge, and distant town.
- Citizens, bandits, and police NPC archetypes.
- Stylized, non-graphic violet impact effects.
- Mobile settings panel with local visual preferences.
- Standalone Lua 5.4 2D simulation and deterministic baseline learner.
- GitHub Actions validation and opt-in Roblox publishing.

## Architecture
- src/shared/Config.lua: constants, NPC probabilities, weapons and monetization catalog.
- src/server/WorldBuilder.lua: procedural world.
- src/server/NPCService.lua: server-owned NPC behavior.
- src/server/MonetizationService.lua: server-side game pass checks, persistent repeatable-product receipts, and badge awarding.
- src/server/Bootstrap.server.lua: startup and bridge transition.
- src/client/Settings.client.lua: mobile settings.
- training/sim.lua: pure Lua 2D simulation and tabular learner.
- training/tests.lua: deterministic smoke tests.
- training/train.lua: 20,000-episode baseline training and policy artifact export.

The 20,000-neurons × 20-layer network is a research target, not the runtime model. A fully dense adjacent-layer network would require 7.6 billion weights. The first trainer uses a compact tabular baseline to establish observations, actions, rewards and repeatable evaluation.

## Build and test
    rojo build violet-district/default.project.json -o VioletDistrict.rbxlx
    lua5.4 violet-district/training/tests.lua
    mkdir -p violet-district/training/artifacts
    lua5.4 violet-district/training/train.lua 20000

## Publishing
GitHub Actions CI builds a Rojo place artifact. The manual publish workflow requires ROBLOX_API_KEY, ROBLOX_UNIVERSE_ID and ROBLOX_PLACE_ID repository secrets. It publishes only to the explicitly configured place through Roblox's official place-version endpoint.

Universe IDs, Place IDs, badge IDs, game pass IDs and Developer Product IDs must be issued by Roblox. The repository contains a catalog specification, not fabricated IDs. Repeatable purchases are Developer Products; game passes are one-time entitlements.

This branch does not yet contain Roblox-issued IDs, published assets, live badges, game passes or Developer Products. Publishing remains disabled until valid IDs and an API key are configured. Paid palette access must be validated server-side. The prototype uses stylized impacts rather than anatomical gore.
