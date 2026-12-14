# Violet District — 3D Architecture Asset Brief

## Visual direction

All buildings must use the same classic Roblox-inspired visual language:

- A broad, clearly square/quadrangular foundation that is larger than the footprint of the building above it.
- Strong block-based silhouettes, flat faces, straight edges and readable proportions.
- Large ground-floor entrance, symmetrical window rhythm, visible roofline and clear floor separation.
- Smooth-plastic, painted-concrete, brick, slate, metal and colored-glass materials.
- Distinct but coordinated accent colors for municipal, police, medical, commercial, residential and hostile-faction buildings.
- Game-ready geometry with clean UVs, baked or simple PBR textures, no scenery attached to the model and no tiny details that disappear on a mobile screen.
- No photorealism, rounded organic architecture, floating pieces, text baked into textures, hidden interiors or external ground planes.

The square base is mandatory for every individual building asset. It must remain visually wider than the main building block on all four sides.

## Asset list and target paths

| Roblox model | Intended use | Target path |
|---|---|---|
| TownHall | Municipal landmark with clock tower | assets/3d-generation/TownHall.glb |
| PoliceHQ | Blue civic building with rooftop siren | assets/3d-generation/PoliceHQ.glb |
| MedicalClinic | White and green health building | assets/3d-generation/MedicalClinic.glb |
| MarketHall | Warm-colored market with modular awnings | assets/3d-generation/MarketHall.glb |
| WestApartments | Three-storey residential block | assets/3d-generation/WestApartments.glb |
| EastWarehouse | Industrial storage building | assets/3d-generation/EastWarehouse.glb |
| BanditHideout | Dark faction depot | assets/3d-generation/BanditHideout.glb |
| ArenaTower | Reusable square watchtower | assets/3d-generation/ArenaTower.glb |

## Meshy prompt — TownHall

A complete standalone low-poly 3D game building for a classic Roblox-inspired world: a beautiful civic town hall, three chunky rectangular storeys, a very wide perfectly square stone foundation plinth extending visibly beyond all four walls, a centered oversized entrance with broad stairs and a simple canopy, evenly spaced large blue glass rectangular windows, contrasting stone corner columns, clear horizontal floor bands, a bold block-built rooftop clock tower and clean parapets. Warm cream painted walls, dark stone trim, restrained violet and gold accents. Orthogonal geometry, flat planes, crisp right angles, strong silhouette, readable from a mobile third-person camera, optimized game mesh, clean UVs, textured PBR materials, isolated object, centered origin at the bottom of the square foundation. No people, no environment, no road, no trees, no lettering, no floating parts, no photorealism, no rounded organic shapes.

## Tripo 3D prompt — PoliceHQ

Create one complete standalone low-poly 3D building for a classic Roblox-style game: a striking police headquarters with two to three blocky floors, a broad square foundation platform larger than the building on every side, a centered double-height main entrance, strong rectangular blue-tinted windows in a regular symmetrical grid, chunky corner pillars, horizontal floor trim, a flat accessible roof with a simple two-color red/blue siren feature, and a large clean sign panel with no text. Use painted blue-gray walls, deep navy trim, light concrete and glass. Make the silhouette attractive and instantly recognizable at mobile-game distance. Strictly orthogonal block geometry, square base, clean game-ready topology, readable PBR textures, centered at the base origin. Isolated asset only: no ground plane, no characters, no props, no scenery, no logos, no text, no rounded organic architecture.

## Reusable prompts for the remaining buildings

### MedicalClinic
A classic Roblox-inspired medical center, two blocky floors, broad square foundation wider than the building, white and pale gray walls, clean green trim, large symmetrical cyan glass windows, oversized centered entrance, cross-shaped green architectural emblem built from simple blocks, flat roof and clear cornices, orthogonal geometry, game-ready low-poly asset, isolated, no text or environment.

### MarketHall
A colorful classic Roblox market building, one large blocky floor, wide square foundation, warm sand-colored walls, broad shopfront windows, three clean rectangular awnings, strong dark trim, simple flat rooftop parapet, orange and violet accents, large readable entrance, low-poly game-ready geometry, isolated object, no text or environment.

### WestApartments
A three-storey classic Roblox apartment block with a broad square base, large symmetrical rectangular windows, repeated balconies made from simple blocks, muted lavender walls, deep violet corner columns and clear floor bands, flat roof, orthogonal block geometry, mobile-readable silhouette, game-ready low-poly asset, isolated, no people or environment.

### EastWarehouse
A two-storey industrial warehouse in classic Roblox block style, oversized square concrete foundation, wide rectangular loading doors, strong steel corner supports, roof vents and broad flat parapet, gray painted metal walls with gold safety accents, orthogonal low-poly geometry, game-ready isolated asset, no labels or environment.

### BanditHideout
A rugged but stylized classic Roblox faction depot, two chunky floors, oversized square dark-stone foundation, asymmetrical block volumes that still sit on the square base, reinforced rectangular windows, steel shutters, broad entrance canopy, dark plum and charcoal walls with muted crimson accents, flat roof, mobile-readable low-poly geometry, isolated asset, no weapons, no people, no environment.

### ArenaTower
A compact square watchtower for a classic Roblox arena, very wide square stone base, thick four-sided tower shaft, upper square observation deck, simple block battlements and tall rectangular windows, dark slate stone with violet trim, orthogonal low-poly game mesh, centered bottom origin, isolated object, no scenery.

## Generation status

- Meshy: generation not started. The connected account returned 0 available generation credits on 2026-12-14.
- Tripo 3D: generation not started. The connected workspace is authenticated, but its current Mesh generation capability reports unavailable.
- The world currently uses native Roblox Parts arranged by WorldBuilder.lua in the required square-base block style. These are real in-game structures, not imported GLB assets.
- Replace a procedural landmark with its corresponding GLB only after a generator returns a completed model and the Roblox asset-upload/publishing route has been tested. Keep the native-Part version as a fallback for mobile and failed imports.
