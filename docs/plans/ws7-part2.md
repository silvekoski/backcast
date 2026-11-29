# ws7 part 2: CLI, MCP server, read API, export, integration guide

Spec: 10.1, 10.2, 10.3, 7.10, 7.12 (doc only), 0.6 (banner), 6.2 (budget), 2.1 (R9, R11, R12). Time box 2 hours. No OpenRouter use.

## Inputs

- Tables through `db/store.py`, the LLM ledger, `cases/*.yaml`, `suppliers/*.yaml`, `playbooks/*/*.yaml`.
- Workstream functions: ws1 ingest and link, ws2 connectors and the detective, ws3 papers, ws4 factory and backtest, ws5 cascade, ws6 desk and brief.
- `brand/backcast-logo.txt` for the banner.

## Outputs

- `engine/backcast/banner.py`: the ASCII logo in `#4a90f0`.
- `engine/backcast/cli.py`: the typer app `backcast` with every command in spec 10.1.
- `engine/backcast/funnel.py`: stage names, `record()` for `funnel_runs`, and a system funnel from the tables.
- `engine/backcast/export.py`: `backcast export ui` writes the files in `models.EXPORT_MODELS` to `ui/public/data/`.
- `engine/backcast/mcp_server.py`: the 12 MCP tools and the `playbook://<id>` resources (stdio).
- `engine/backcast/api.py`: the read-only FastAPI app over `data/backcast.duckdb`, plus `GET /data/<file>`.
- `docs/INTEGRATION.md`, `.mcp.json.example`, `docs/plans/mcp-test.md`.
- Tests `engine/tests/test_ws7_*.py`.

## Steps

1. Banner, funnel and export, with tests.
2. CLI. A command whose workstream function is not there yet prints a clear message.
3. MCP server and the read API, with tests over an in-process client.
4. INTEGRATION.md. Test it with a fresh headless Claude Code session.
5. Check again for the ws2, ws4 and ws6 functions before the report.

## Checks

- Every export file validates against its model. Two runs give the same bytes.
- `backcast --version` prints the banner and the version. `--quiet` hides the banner.
- The MCP server lists 12 tools. `explain_signal` returns source, quote, rule, playbook, score and funnel stage.
- The read API refuses table names outside `store.TABLES` and paths outside `ui/public/data/`.
