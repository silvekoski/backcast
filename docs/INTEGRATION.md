# How to add Backcast to your backend

Backcast finds public signals that come months before a public tender. Examples are research grants, papers, construction projects, council minutes and contract end dates. Each playbook is a rule set that turns signals into predictions. A historical backtest proves each playbook.

This guide is for a person or a Claude session that starts with no other context. Follow the steps in order. Every command runs from the repository root.

## 1. Install

You need `git`, `uv` and Python 3.12 (uv installs Python for you).

```bash
git clone https://github.com/silvekoski/backcast.git
cd backcast
uv sync
uv run backcast --version
```

The last command prints the Backcast logo and the version. If it does, the install works.

## 2. Keys (.env)

Copy `.env.example` to `.env` and fill in the values. Keys live only in `.env`. Never commit that file.

| Name | When you need it |
|---|---|
| `OPENROUTER_API_KEY` | Only for steps that call an LLM: extraction, playbook proposals and briefs. Read tools do not need it. |
| `HF_TOKEN` | To download the dataset. The account must accept the dataset terms first. |
| `ELEVENLABS_API_KEY`, `ELEVENLABS_VOICE_ID`, `PROMPTHACK_URL` | Not for the engine. The video and the submission use them. |

## 3. Build the data

Download the gated dataset `viran-ai/win-before-the-tender-drops` into `data/raw/hf/`:

```bash
HF_TOKEN=... uvx --from huggingface_hub hf download viran-ai/win-before-the-tender-drops \
  --repo-type dataset --local-dir data/raw/hf
mv data/raw/hf/data/*.parquet data/raw/hf/
```

The dataset keeps its files in a `data/` folder, so the `mv` line moves them to the paths in `config.yaml`. After this step, `data/raw/hf/notices.parquet` and `data/raw/hf/documents.parquet` must exist.

Then build the tables. Each step writes Parquet files in `data/tables/`. Each command that can call an LLM has `--dry-run`, which prints the item count and the cost estimate and calls no LLM.

```bash
uv run backcast ingest                      # dataset and older TED notices, buyers, contract clock signals
uv run backcast link                        # procedures: the notice history of each purchase
uv run backcast fetch papers_grants --dry-run
uv run backcast fetch papers_grants         # research.fi and CORDIS grants
uv run backcast fetch permits_construction  # construction projects and press
uv run backcast fetch minutes               # council and board minutes
uv run backcast papers                      # paper reader and installed base
uv run backcast cascade tuni-sahkotalo-noodi           # floor plans, rooms and the 3D twin of Noodi
uv run python -m backcast.extract.translate            # English text for every quote in another language
uv run backcast detect --sample 120                    # tender detective: signals before real tenders
uv run python -m backcast.connectors.ted_universe      # TED notices of the same buyers, for hits outside the dataset
uv run backcast factory run                 # mine, propose, compile, backtest, gate and retire playbooks
uv run backcast backtest                    # backtest the live and candidate playbooks, writes docs/BACKTEST.md
uv run backcast desk --week 2026-W48        # signal cards, at most 20 per supplier per week
uv run python -m backcast.cases             # fetch the source page of every deep case event
uv run backcast case run noodi              # check the quotes of a deep case and print its lead time
uv run backcast export ui                   # static JSON in ui/public/data/
uv run backcast budget                      # LLM spend and the amount left
```

This is the same order as in the README. Keep it. `ted_universe` must run before `factory run` and `backtest`, because 34 of the 55 hits in `docs/BACKTEST.md` are TED API notices outside the dataset. A run without it gives other numbers. `backcast backtest` rewrites `docs/BACKTEST.md`.

Notes:

- `--quiet` (or `-q`) hides the logo banner. It works at any position on the command line.
- A step that another part of the project has not shipped yet prints "not available yet" and stops with exit code 2. It does not crash.
- An unknown id or a bad value (week, supplier, tender, playbook) prints one line with the reason and stops with exit code 1 or 2.
- `backcast brief <signal_id> --supplier <id>` reads the briefs that `backcast desk` wrote. It calls no LLM.
- The LLM client caches every call. A repeated call costs nothing. Non-demo calls stop at USD 27 of the USD 30 budget.

## 4. Connect the MCP server

The MCP server runs over stdio. It reads the tables in `data/tables/` and the exported JSON in `ui/public/data/`. Replace `<repo>` with the absolute path of the repository.

With Claude Code:

```bash
claude mcp add backcast -- uv run --directory <repo> python -m backcast.mcp_server
```

With a JSON configuration file, copy `.mcp.json.example` to `.mcp.json` and change `/absolute/path/to/backcast` to the absolute path of the repository. Claude Code treats `.mcp.json` as a sensitive file, so it asks before a session writes it.

```json
{
  "mcpServers": {
    "backcast": {
      "command": "uv",
      "args": ["run", "--directory", "<repo>", "python", "-m", "backcast.mcp_server"]
    }
  }
}
```

For a headless session, pass the file and allow the tools:

```bash
claude -p "List the Backcast playbooks." --mcp-config .mcp.json --allowedTools "mcp__backcast__*"
```

Check the connection: call `budget_status`. It returns the total, spent and remaining budget in USD. The ledger lives in `data/`, so a fresh clone shows USD 0 spent. Without the tables, the read tools answer from `ui/public/data/`. `get_chain` and the run tools need the tables from section 3.

## 5. The tools

Nothing in this server publishes a playbook or sends a signal to a client. The tools `run_playbook`, `backtest_playbook` and `propose_playbooks` compute and return results only. They can spend LLM budget. Call `budget_status` before you use them.

| Tool | Example call | What it returns |
|---|---|---|
| `list_playbooks(status)` | `list_playbooks(status="live")` | Playbooks with their test hits, precision, median lead days and gate result. `status` is `live`, `candidate`, `retired` or `all`. |
| `get_playbook(id)` | `get_playbook(id="pb-k7-grant-names-instrument")` | The YAML text, the markdown note and a summary. |
| `run_playbook(id, as_of, countries, use_llm)` | `run_playbook(id="pb-k7-grant-names-instrument", as_of="2026-06-01", countries=["FI"], use_llm=false)` | The open predictions of one playbook as of a date: buyer, expected purchase, CPV prefixes, window and score. It returns the top 50 by score. `use_llm` is true by default. `use_llm=false` skips the LLM steps of the playbook and costs nothing. |
| `backtest_playbook(id, fold)` | `backtest_playbook(id="pb-m-pin-names-equipment")` | Hits, false alarms, precision, lead days and gate checks for one playbook. `fold` is empty for all folds, `0` for train and test, `1` or `2` for the stability folds. Only a run on all folds computes the gate checks. That run takes about one minute. |
| `propose_playbooks(n, dry_run)` | `propose_playbooks(n=3, dry_run=true)` | New candidate playbooks from the factory. With `dry_run` it returns the cost estimate only. |
| `get_signals(supplier_id, week)` | `get_signals(supplier_id="sup-instruments", week="2026-W48")` | The signal cards for one supplier and week. There are at most 20, in rank order. Each card holds its chain and brief, so the result is large. A client with a limit on tool results can save it to a file. `week` is `2026-W48` or `2026-48`. An unknown supplier or week format gives an error with the reason. |
| `get_chain(tender_id)` | `get_chain(tender_id="ted:FI:790608-2024")` | The signals that the tender detective found before one real tender, with lead days. |
| `explain_signal(signal_id)` | `explain_signal(signal_id="cc:ted:NL:639544-2026")` | The full path of one signal: source URL and date, exact quote and English text, rule, playbook, score and funnel stage. `playbook.kind` is `playbook` for a playbook file. It is `baseline` for the B1 and B2 desk rules and `roadmap` for the FIRI roadmap rule. |
| `get_brief(signal_id, supplier_id)` | `get_brief(signal_id="rfi:79869", supplier_id="sup-instruments")` | The supplier brief: contacts, price range, installed base, talking points. Only cards after the cap have a brief. For other signals the error gives the reason, for example "removed at the review pass". |
| `get_funnel(run_id)` | `get_funnel()`, then `get_funnel(run_id="system")` | Without `run_id`: the list of runs. With it: stage counts, the rule at each stage and the LLM cost at each stage. |
| `get_building(building_id)` | `get_building(building_id="tuni-sahkotalo-noodi")` | The 3D twin data: floors, rooms, predicted items and events. |
| `budget_status()` | `budget_status()` | Spend by workstream, step and model, and the remaining budget. |

Playbook ids change when the factory runs. Use `list_playbooks(status="all")` to get the current ids. Use `get_signals` or the read API to get real signal ids.

A good first session:

1. `budget_status()` to check the connection.
2. `list_playbooks(status="all")` to see the playbooks and their backtest numbers.
3. `get_signals(supplier_id="sup-instruments")` to see the cards of one supplier.
4. `explain_signal(signal_id=...)` on one card signal, to see why it fired.

### Resources

Each playbook is also an MCP resource with the URI `playbook://<id>`. The content is the YAML file, then a line `---`, then the markdown note.

## 6. Read API (optional)

The read API is a local, read-only HTTP service over `data/backcast.duckdb`. It builds that file from the tables when the file is missing or old.

```bash
uv run uvicorn backcast.api:app --host 127.0.0.1 --port 8000
```

| Endpoint | What it returns |
|---|---|
| `GET /tables` | The row count of each table. |
| `GET /tables/<name>?limit=100&offset=0&<column>=<value>` | Rows of one table. Each extra parameter is an equality filter on a column. Example: `/tables/signals?signal_id=rfi:26333`. |
| `GET /data/<file>` | The same JSON as the static export, for example `/data/cards.json`. |

The UI reads `/data/<file>` when you build it with `VITE_API_URL=http://127.0.0.1:8000`.

## 7. Replace parts with your own services (adapters)

Backcast defines a Python `Protocol` for each service that Viran already has. Each one has a minimal version. Write a class with the same methods and pass it in place of the minimal version.

| Protocol | File | Minimal version |
|---|---|---|
| `ContractEndSource` | `engine/backcast/adapters/contract_end.py` | Contract end dates from award notices. |
| `GrantSource` | `engine/backcast/adapters/grants.py` | Grant decisions from the signal table (research.fi, CORDIS). |
| `OrgMapper` | `engine/backcast/adapters/org_mapper.py` | Decision makers from papers, grants and minutes. |
| `SupplierProfileStore` | `engine/backcast/adapters/supplier_store.py` | YAML profiles in `suppliers/`. |
| `PriceAdvisor` | `engine/backcast/adapters/price_advisor.py` | Percentiles of past award values. |

The full adapter guide, with the methods and an example for each Protocol, is in [INTEGRATION_ADAPTERS.md](INTEGRATION_ADAPTERS.md).

## 8. Rules to keep

- Every signal has a fetched URL, a public date and an exact quote. Do not add signals without them.
- The dataset terms forbid marketing use of buyer names and contacts. Backcast sends nothing and has no export of contact lists.
- Backcast makes no information requests to public bodies and uses no logins to procurement portals.
