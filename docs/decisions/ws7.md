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

# ws7 part 2 decisions (CLI, MCP server, read API, export)

- **MCP SDK.** The installed `mcp` is 2.3.0. In mcp 2, `FastMCP` is `mcp.server.mcpserver.MCPServer` with the same decorators. The server uses it over stdio.
- **Workstream hooks.** The CLI, the export and the MCP server find ws2, ws4 and ws6 functions by name lists (`HOOKS` in each file). The first name that exists wins. A missing function gives "not available yet" and exit code 2. It does not crash.
- **Dry run safety.** `export.call()` passes only the keyword arguments that a function accepts. It refuses `dry_run=True` when the function has no `dry_run` option. So a dry run never turns into a real LLM run.
- **Banner.** `--quiet` is a global option: `backcast --quiet <command>`. `BACKCAST_QUIET=1` does the same. rich drops the color when the output is not a color terminal.
- **Deterministic export.** Files have sorted keys and a stable order. `generated_at` in meta.json is the newest input file time (tables, cases, suppliers, playbooks), not the clock. Two runs on the same inputs give the same bytes.
- **Other owners.** backtest.json and playbooks.json come from the ws4 report function. cards.json comes from `desk.run.write_cards_export`. The export rewrites a file that another function wrote, with sorted keys, after it validates it. suppliers.json is written after the ws6 export, because that export also writes it. Buildings files come from ws5. The export only validates them.
- **System funnel.** funnel.json holds every recorded run plus one "system" funnel over the current tables: sources, fetched items, LLM reads (non-cached ledger rows), signals, signals with a buyer, predictions and hits. The UI has a funnel before any run records one.
- **Fetch funnel.** `backcast fetch` records one funnel run per connector run (part `fetch`), from the counts that the connector reports.
- **explain_signal.** The rule is the extractor (module and prompt version) plus the playbook rule text of the best card. The funnel stage is the furthest stage that the signal reached: extracted, linked to a buyer, prediction, ranked, after the cap, or removed at the review pass.
- **Read API.** `store.build_duckdb()` fails on DuckDB 2.0.1 (`.arrow()` is gone). `api.py` builds the same file with `ATTACH` until the store is fixed (contract request filed). The API opens the file read-only and rebuilds it when a table part is newer. Table and column names come only from `store.TABLES`. Values are bound parameters. `/data/<file>` serves only `.json` files inside `ui/public/data/`.
- **MCP test.** A headless Claude Code session in an empty temp folder got only the path of docs/INTEGRATION.md. It connected, listed the playbooks and explained a signal in 7 turns. The transcript is in docs/plans/mcp-test.md. The session runs on Claude Code, not on OpenRouter.
- **run_playbook and propose_playbooks.** ws4 has no single function for them yet. The MCP server composes the ws4 parts: `harness.triggered` and `runtime.fire` for a run as of a date, and `loop.jobs_for` and `loop._parse` for a proposal. Neither writes a table or a playbook file. A ws4 function with the hook name replaces each one.
- **backtest_playbook** calls `report.backtest_run(playbook=id, write=False, refresh_yaml=False)`. So it changes no table and no YAML file.
