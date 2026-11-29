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

## Workstream decisions
Each workstream records its own decisions in `docs/decisions/<ws>.md`: ws1 (data), ws2 (sources and detective), ws3 (papers), ws4 (factory and backtest), ws5 (blueprints and twin), ws6 (desk and briefs), ws7 (interfaces), ws8 (cases and QA), ws9 (brand and copy), ws10 (video), ws11 (deck and cover).

## D10. Cover upload on the PromptHack website
No agent-browser session or profile on this machine holds a PromptHack sign-in (a new session goes to the sign-in page). The PromptHack MCP server sets every text field and the links. The cover photo can only go up on the website, so it stays as one manual step for the user: upload `submission/cover.png` at the edit page.

## D11. Source of the two hook facts
"77 days" and "1 in 4" come from the Viran challenge brief, with its own data note (TED calls and awards, Dec 2025 to Nov 2026). The exact text is in `docs/sources/viran-brief.md`. Every material that uses them cites "Viran challenge brief".
Reason: the dataset bid counts for TED lots look unreliable (median 1 bid per lot), so we do not recompute the share ourselves.

## D12. What the materials lead with
The judges' notes say: "We don't judge dashboards or tooling." The video, the deck and the description lead with the new angles, the dated proof (signal public on date X, tender on date Y) and the readable playbooks. The UI appears as the place where that proof is visible, not as the product.

## D13. Lift gate check and the hit definition
The gate has a new check, `min_lift_over_base_rate`: precision divided by the base rate of the same buyers and class must be at least 1.2 (`config.yaml`, `gate.min_lift`). A playbook below it is no better than chance (R18). The check makes the gate stricter, never weaker. `pb-m-hospital-pin-medical-device` (lift 0.97) went live before the check existed. It would not pass promotion today, so the lead moved it to `retired` with that reason.
A hit is a call for tenders or an award without a call (a direct award) of the same buyer inside the window. Both are the moment the purchase becomes public. No prior information notice counts as a hit. `docs/BACKTEST.md` states this rule.

## D14. Requirements that stay partly met or not met
Spec 14.11 asks for every row in `docs/REQUIREMENTS.md` to be met. 10 rows are not: 8 partly met (R5, R16, R18, R19, K2, K3, K4, K6) and 2 not met (K13 job postings, K24 satellite images). The backtest numbers and the signal desk output are final, so no row can change now. Each of these rows keeps its status and says why in one line.
Reason: an honest status is worth more than a full column of "met". A judge can check each proof, and a false "met" would weaken all the other rows.

## D15. Walk mode becomes a third-person game
At 08:20 the user asked to make the demo more like their own games `silvekoski/yard-simulation` and `silvekoski/nightshift`. Walk mode becomes a GTA-style third-person "field shift": you play the supplier's field engineer. The signal tickets, radio calls, rings and win card come from the real Backcast data. Assets: the Rocketbox technician (MIT), Poly Haven textures (CC0) and the spruce by randum (CC-BY-4.0). The van model of those games has no known license, so the game does not use it.

## D16. Extended backtest after the freeze
See docs/BACKTEST_EXTENDED.md. The submission headline stays the frozen run.
