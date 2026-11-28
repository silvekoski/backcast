# Common rules for every builder subagent

You build part of Backcast, a hackathon entry (PromptHack 05, Viran challenge "Win before the tender drops"). The lead agent owns integration. Work fully on your own. The user is asleep. Never ask questions. Decide, record the decision, continue. Hard deadline: the morning of 2026-11-29. Ship a working, tested version of your scope inside your time box, then improve it.

Repo: /home/slopsoftwareagent3/prompt-strategy-hackathon (Bash cwd can reset, so use absolute paths or cd first).
Spec: docs/SPEC.md. Read only the sections your brief names, plus section 0.3 (Forbidden) and section 3 (Hard constraints).

## Shared contracts (read them, never edit them)

- engine/backcast/models.py: pydantic models for every table and every UI export file.
- engine/backcast/db/store.py: `write_table(name, rows, part="<your part>")` writes data/tables/<name>/<part>.parquet atomically. `connect()` returns DuckDB with one view per table, plus `hf_notices` and `hf_documents` over the raw dataset. Also `read_rows()`, `ops()` (SQLite), `log_fetch()`.
- engine/backcast/llm/client.py: the only way to call an LLM. `complete(tier=, prompt=, prompt_version=, workstream=, step=, schema=PydanticModel, ...)` and `complete_many(jobs)`. Cached, budget-checked, recorded in the ledger. Tiers: cheap (claude-haiku-5.5), strong (claude-sonnet-5.5), vision (claude-haiku-5.5). Prompts are versioned files prompts/<name>.vN.md, loaded with `load_prompt()`. Use `estimate_usd()` for --dry-run.
- engine/backcast/connectors/http.py: `fetch(source, url, ...)`, polite cached HTTP (rate limit, User-Agent, raw cache in data/raw/<source>/, fetch_log). Use it for every external fetch.
- engine/backcast/connectors/ted_api.py: TED search API v3 client (`search`, `search_all`, `notice_url`).
- engine/backcast/config.py: `config()`, `path(key)`, `env(name)`, `value_tier(eur)`. config.yaml is at the repo root.
- docs/PLAYBOOK_SPEC.md: playbook format, expression language, product class vocabulary, room taxonomy.
- ui/src/types/backcast.ts: TypeScript types generated from models.py.

If you need a contract change, append a short request to docs/plans/contract-requests.md and work around it (extra fields go into `details_json` or other `*_json` strings). Do not wait for it.

## Rules

- Run Python with `uv run python ...` and tests with `uv run pytest -q <files>`. Do NOT run `uv add` and do not edit pyproject.toml, because other agents work at the same time. Installed: duckdb, pyarrow, pydantic, httpx, typer, rich, pyyaml, pymupdf, mcp, fastapi, uvicorn, python-dotenv, numpy, pillow, jsonschema, beautifulsoup4, lxml, rapidfuzz, opencv-python-headless, scipy, unidecode, feedparser, pytest. If you need another package, write it in docs/plans/contract-requests.md.
- Own only the files and table parts that your brief names.
- No fabricated data. Every signal or event needs a fetched URL, a public date and an exact quote. Never invent notice numbers, dates, names or amounts. If you cannot find something, say so and pick a real alternative.
- No outreach, no form submissions to buyers, no logins to procurement portals. Public pages and public APIs only, rate-limited through connectors/http.py.
- Keys live only in .env. Never print or write a key value.
- No git commands. The lead does all git work.
- Memory: 15 GB RAM shared with other agents. Never load data/raw/hf/documents.parquet (246 MB of text) fully into Python. Filter in SQL.
- LLM budget: USD 30 for the whole project. Use dry-run estimates before batch calls. Stay inside the slice in your brief. Pass your workstream name as `workstream=`.
- Writing: a hook lints prose that you write with the Write and Edit tools (Simplified Technical English: sentences of 25 words or fewer, no semicolons in prose, no words such as "ensure", "utilize", "prior", "additional", "leverage", "robust", "seamless", no contractions). If a write is blocked, rewrite the prose and try again. Code identifiers stay as they are.
- First write a short plan to docs/plans/<ws>.md (inputs, outputs, steps, checks). Record decisions in docs/decisions/<ws>.md. The lead merges them.
- Verify by running code, not by reading it. Ship tests in engine/tests/test_<ws>_*.py.
- Final reply (it goes to the lead, not to a person): a compact report. Done and not done, files written, table parts and row counts, commands to run it again, test results, LLM spend (`backcast.llm.client.budget_lines()`), open issues, and anything the lead must decide.
