# ws7 part 1: the UI app

## Inputs

- refs/ui-starter-kit (tokens, fonts, components, charts, icons, empty images).
- ui/src/types/backcast.ts (generated from engine/backcast/models.py).
- brand/backcast.svg (header and favicon).
- Static JSON in ui/public/data/ (written by `backcast export ui`), or the read API when VITE_API_URL is set.

## Outputs

- ui/: Vite 7 + React 19 + Tailwind 4 app. Base './' and hash routes. `bun run build` writes ui/dist.
- ui/src/lib/data.ts: typed loaders with loading, missing and error states.
- Pages: Cases (default), Signals, Signal detail, Playbooks, Playbook detail, Backtest, Funnel, Buildings (placeholder), About, and the hidden routes Deck and Cover (placeholders).
- ui/scripts/smoke.mjs: Playwright smoke test over every route at 1280x800 and 1920x1080.
- ui/dev-fixtures/: fixtures for local checks only. The app does not import them and Vite does not serve them.

## Steps

1. Copy the kit. Remove venture names, logos and the demo page.
2. Set the brand, the title, the favicon and the Vite base.
3. Write the data layer and the router.
4. Build each page from kit components and charts.
5. Write fixtures from the pydantic models and run the smoke test on a temp copy of dist.

## Checks

- `bun run typecheck` and `bun run build` pass.
- `node scripts/smoke.mjs <dist dir>` opens every route at both sizes with no console errors.
- With no data files, every page shows an empty state and no console errors.
