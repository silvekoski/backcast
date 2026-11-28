# ws7 part 1 decisions (UI app)

- **Kit copy.** The kit components and charts are copied as they are. Removed: `VENTURE_COLORS`, `CHANNEL_COLORS`, `VentureMark` and `public/ventures/`. Also removed: the `channel-*` icons, the demo page, `TypeIcon` and the `/api/images` avatar lookup.
- **Base path.** Vite uses `base: './'`. The kit used absolute paths such as `/empty/x.png`. These now go through `asset()` in `src/lib.ts`, which prefixes `import.meta.env.BASE_URL`. The same build works at `/` and under `/backcast/`.
- **Page icons.** `page-icon.tsx` maps each route to a 3D icon from the kit. Cases use meetings, signals use suggestions and playbooks use pipeline. Backtest uses analytics, funnel uses dashboard, buildings use type-cvc and about uses answers.
- **Missing files.** The data layer sends `Accept: application/json`. It treats a 404 or a non-JSON body as "missing", because the Vite dev server answers unknown paths with index.html. A missing file shows the kit "not-found" empty state with the file name.
- **Shape check.** The loader checks that list files are arrays and object files are objects. A bad export shows an error state, not a crash.
- **Optional files.** Each page needs one file. Other files (suppliers, playbooks, chains, budget) only add names and links. When they are missing, the page still renders.
- **Signal detail timeline.** A desk card has no tender yet. The timeline ends with the expected tender window. When a chain in chains.json shares a signal with the card, the timeline ends with that real tender.
- **Cap.** The Signals queue shows the top 20 cards by rank for the selected supplier and week. A line under the list gives the count of the remaining cards.
- **Synthetic label.** Signals and supplier profiles with `synthetic: true` show a "Synthetic" badge. A card shows it when any of its signals is synthetic.
- **External links.** Only http and https URLs become links. Other values show as text.
- **Note markdown.** `react-markdown` renders the playbook notes. It does not render raw HTML.
- **Lead time chart.** The kit charts have no reference lines. So the Backtest page draws its own SVG histogram in the kit tokens. It uses 30-day bins and has lines at 180 and 365 days.
- **Smoke test.** It uses `playwright-core` and the system chromium. It fails on console errors, page errors, HTTP errors for assets, horizontal overflow and pages with no h1. With `--allow-missing-data` it ignores 404 for data files. Then a run with no export also passes.
- **Port.** Another project on this machine holds port 5180. The smoke test reads `SMOKE_PORT` (default 5180) and checks that the server answers with the Backcast title.
- **Fixtures.** `ui/dev-fixtures/make_fixtures.py` builds the fixtures from the pydantic models and validates them on the way out. The app does not import them.
