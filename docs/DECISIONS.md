# Decisions

Each entry: the decision, then the reason. Newest at the bottom.

## D1. One parquet file per table, DuckDB views on top
Each analytical table is `data/tables/<name>.parquet` with one owner workstream. `backcast.db.store.write_table` writes it atomically. `connect()` gives an in-memory DuckDB with one view per table. `build_duckdb()` copies all tables into `data/backcast.duckdb` for the read API.
Reason: many subagents work at the same time. A DuckDB file allows only one writer process, so a shared file would block them.

## D2. CLI, MCP server and read API live inside the package
`engine/backcast/cli.py`, `engine/backcast/mcp_server.py` and `engine/backcast/api.py` instead of `engine/cli.py`.
Reason: one importable package gives one `backcast` entry point with `uv`, and no path tricks.

## D3. uv-managed Python
`pyproject.toml` sets `python-preference = "only-managed"`.
Reason: on NixOS the system Python cannot load the manylinux wheels of DuckDB and PyArrow. The managed Python works on every machine.

## D4. Model tiers
`cheap` and `vision`: `anthropic/claude-haiku-5.5` (USD 0.10 in, 0.50 out per million tokens). `strong`: `anthropic/claude-sonnet-5.5` (USD 2 in, 10 out).
Reason: the spec prefers Claude for `strong`. Haiku 5.5 reads images and is the cheapest Claude model.

## D5. Time box
The PromptHack deadline is 2026-11-29 13:00 UTC. The build started at 22:10 UTC the night before. Order of work: data and contracts, engine workstreams in parallel, UI and twin, video and deck, release, submission draft. When time is short, a part shrinks but stays real. Nothing is mocked.

## D6. Dataset access
The token account had no access to the gated dataset. The dataset uses automatic approval, so the lead sent the access form for the account (hackathon and research use, no outreach). Access came at once.

## D7. Floor plan source for the 3D twin
The twin uses the floor plans of Sähkötalo (Tampere University, Hervanta campus). Noodi is the new extension of this building. The plans come from a public planning document of the City of Tampere (zoning plan 8757, building history survey, 2020). The document states no open license. We use the derived images for research and the demo, with attribution on the Buildings page and in CREDITS.md.
Reason: the spec needs a real public floor plan and prefers the Noodi case. No floor plan of Noodi itself is public.

## D8. Deft is not available
No browser profile on this machine has a signed-in Deft account. Without an account, the Rewrite mode returns no text. The lead does a manual plain-English pass on every marketing text instead, with the same checks (facts unchanged, limits, no em dashes, nothing new claimed). Each `submission/copy/<name>.deft.md` file states that it is a manual pass.
Reason: the user is not available to sign in, and creating an account would need their personal details.

## D9. Cheap tier without reasoning tokens
The cheap and vision tiers send `reasoning: {"enabled": false}`. One extraction call then uses about 40 output tokens instead of 500 to 1,500.
