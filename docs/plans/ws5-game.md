# ws5 game plan (field shift in Walk mode)

## Inputs

- The twin (`ui/src/twin/*`) and its export files under `ui/public/data/buildings/tuni-sahkotalo-noodi/`.
- `cards.json` and `backtest.json` for the win card.
- refs/yard-simulation and refs/nightshift (same author): player, follow camera, minimap, HUD, sky.
- Assets: the Rocketbox technician, the spruce and two Poly Haven textures.

## Outputs

- `ui/src/twin/game.ts` (world, player, camera, rings, lift, minimap), `GameHud.tsx` (HUD), `tickets.ts` (tickets from the data).
- Engine and Twin changes: outline, entrances, game hooks, `window.__twin.game`.
- `ui/public/game/` (3.3 MB), `ui/src/twin/game-shots.mjs`, `docs/decisions/ws5-game.md`, CREDITS.md rows.

## Steps

1. Tickets from the building chains with accepted links. Radio signals from the chain signals.
2. Building outline, facade and entrances from the walls layer.
3. Campus ground, trees, sky, day and night, flashlight.
4. Player, follow camera, collisions, rings, lift, minimap.
5. HUD: ticket, radio, prompt, toasts, key hints, win card, controls overlay.
6. Scripting API and checks.

## Checks

- `tsc`, `bun run build`, `bun src/twin/model.check.ts`, `node src/twin/shots.mjs`, `node src/twin/game-shots.mjs`, the ws7 smoke test.
- Look at each screenshot in `/tmp/game-shots/`.
