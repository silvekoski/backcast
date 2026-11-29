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

# ws7 review fixes (CLI and MCP)

- **MCP command of the video.** `record_all.sh` starts the server with `python -m backcast.mcp_server`, the same command as docs/INTEGRATION.md. There is no `backcast mcp` command, because the CLI banner must never go to stdout of the JSON-RPC stream. Item 11 of docs/decisions/ws10.md still names the old default.
- **Desk rules without a playbook file.** The B1 and B2 baselines and the FIRI roadmap rule stay out of `playbooks/`. As files, they would join the backtest and the factory loop. `explain_signal` returns them as a rule object with `kind` (`baseline` or `roadmap`), `name` and `rule_text`. A playbook file gives `kind: playbook`.
- **Roadmap signals.** The desk builds the roadmap signals in memory, so they are only on the cards. `explain_signal` reads such a signal from the card when the signals table has no row.
- **Week format.** `export.iso_week()` accepts `2026-W48` and `2026-48` (spec 10.1) and rejects other values. The CLI turns the error into a usage error. The MCP server turns it into a ToolError.
- **Brief.** `export.brief_for()` reads the exported cards.json, filters by supplier and picks the latest week, then the best rank. When there is no brief, it gives the reason: no card, a removed card with its reason, or a card under the cap. The CLI and the MCP server both use it. `backcast brief` has no `--dry-run`, because it calls no LLM.
- **Backtest dry run.** `report.backtest_run` has no dry run. The CLI counts the triggered signals of each playbook with LLM steps up to the end of the last fold. Then it adds up `runtime.run_llm_steps(dry_run=True)`. A ws4 dry run replaces this.
- **Banner and quiet.** A custom root group prints the banner on `backcast`, `backcast --help` and every command. It takes `-q` and `--quiet` from any position on the line.
- **Budget slices.** `SLICES` in cli.py maps each ledger workstream to a slice in config.yaml. The detective, ws1, ws2 and ws3 count as extraction. Steps with the same prefix before a colon share one row.
- **Errors.** A bad id or value in the CLI gives one line. A KeyError or ValueError of a workstream function exits with code 1. A usage error exits with code 2. The MCP tools check the date, the fold, the supplier and the week and give a ToolError with the reason.

# ws7 review fixes (area ui)

- **One definition per metric.** A hit is a prediction that hit. The gate and the baseline table count distinct tenders, and the UI says so. Cost per signal and cost per hit come only from the backtest report. `funnel.to_export` copies them into the system and desk runs. Other runs get none.
- **System funnel.** Its predictions and hits are the backtest headline (live playbooks, test period). Its sources count is the distinct sources of table `signals`, the same count as `signal_sources` in meta.json. The export writes funnel.json after backtest.json.
- **Funnel chart.** A conversion pill shows only when the count falls and the stage before it is not empty. False alarms and pending stay in the table. A note gives them as shares of the predictions. The page opens on the system run.
- **Signal detail.** A chain ends the timeline only through an accepted link, and only when its tender came after the last signal of the card. A TED tender reference links to the TED page. A Hilma URL needs the procedure id, which the chain export does not hold, so a Hilma reference stays text.
- **Dates.** `date()` formats the date part as written, so a timestamp without an offset does not move by one day.
- **Export text.** `prose()` in format.ts formats ISO dates and removes spec and workstream references from export text. The backtest and desk code still writes these references. The UI never applies it to quotes.
- **Twin slot.** The cover and the deck show a faded logo until the twin draws. Only the export scripts see the marked slot.
