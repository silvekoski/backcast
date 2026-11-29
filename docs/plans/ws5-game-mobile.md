# ws5 game, mobile plan

Inputs: the Walk mode game (`ui/src/twin/`), the app shell. Output: the game plays with touch only on phones and tablets. The desktop stays as it is.

Steps: a touch flag, touch controls, a compact HUD, a bottom sheet for the evidence, safe areas, page lock, phone speed settings, a header menu under 1024 px.

Checks: tsc, `bun run build`, `bun src/twin/model.check.ts`, `node src/twin/shots.mjs`, `node src/twin/game-shots.mjs`, the smoke test, and the new `node src/twin/mobile-shots.mjs`.
