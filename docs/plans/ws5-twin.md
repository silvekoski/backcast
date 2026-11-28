# ws5 part 2 plan: the 3D twin page

Spec: 7.8, 0.6, 10.4 (page 6).

## Inputs

- `ui/public/data/buildings/<id>/building.json`, `items.json`, `events.json`, and the plan, ink and walls images per floor.
- Optional: `chains.json`, `cards.json`, `suppliers.json` (evidence and supplier names). The page works without them.
- `meta.json` `default_building`, else `buildings/index.json` (a list of building ids).

## Outputs

- `ui/src/pages/Buildings.tsx` (page shell, data loading, lazy twin).
- `ui/src/twin/` (three.js engine, procedural items, homography, item states, facts panel, overlays).
- `ui/public/data/buildings/index.json`.
- `docs/decisions/ws5-twin.md` (decisions and copied code with licenses).

## Steps

1. Pure model: item state at a date, room state, date range, item layout in a room. Self-check test with `bun test`.
2. Engine: WebGPU renderer with WebGL fallback. One canvas texture per floor (paper, soft wall shadow, ink, room tints). Walls raised from the walls layer as instanced boxes. Floors stacked.
3. Camera: starts from above. Drag pans from above and orbits in 3D. Wheel zooms at the pointer.
4. Hit test: homography from four projected plan points, then point in polygon.
5. Items: procedural low-poly objects per item class, four states.
6. Modes: replay (time slider and event strip), room view (facts panel), walk-through (WASD, pointer lock, minimap, F1, rings), photo (P).
7. URL params and `window.__twin` for scripted recordings.

## Checks

- Playwright headless screenshots of each mode at 1280x800 and 1920x1080 in `/tmp/twin-shots/`.
- No console errors. One floor texture per floor.
- `bun run build` passes.
