```text
                         ################
                 ###### #################
            #### #####  #################
         ##### #####  ###################
       ##### #####  ####################
     ##### #####  #####################
   ##### #####  ######################
 ##### #####

 B A C K C A S T
```

<img src="brand/backcast.svg" alt="Backcast logo" width="96">

# Backcast

I did not find one signal. I built a machine that finds and proves signals, months before the tender drops.

[4-minute video](https://silvekoski.github.io/backcast/video/) · [Live demo](https://silvekoski.github.io/backcast/) · [Deck](https://silvekoski.github.io/backcast/#/deck) · [Backtest report](docs/BACKTEST.md) · [MCP guide](docs/INTEGRATION.md) · [3-minute demo path](docs/DEMO.md)

## What Backcast does

Backcast finds what a public buyer will buy before the tender is published. The tender detective starts from real tenders and searches back for the signals before them: grants, papers, building plans, minutes and contract end dates. The playbook factory writes readable playbooks from these chains, and the backtest keeps only those that beat prior information notices and the contract clock. The signal desk runs the live playbooks each week and gives each supplier at most 20 signal cards, each with a quoted source. Through the Backcast MCP server, Viran's own Claude can list, run and backtest playbooks, propose new ones, and read chains, signals and briefs.

A signal is a dated public event with a URL and an exact quote. A playbook is a readable YAML rule: a trigger, a link to a buyer, a time window and the expected item. Lead time is the number of days from the signal public date to the tender.

## How the engine works

1. Sources and prefilter. Backcast reads the dataset, older TED notices, research.fi grants, CORDIS projects, OpenAlex methods sections, council minutes and public floor plans. Deterministic filters (CPV code, buyer type, keyword lists in every dataset language) let under 5% of candidate items reach an LLM.
2. Extraction. Claude Haiku reads only that shortlist, with structured output that pydantic checks and a cache, so a rerun costs nothing.
3. Tender detective. It starts from a real tender and searches 36 months back. Deterministic features rank the candidates, and a Claude Sonnet judge accepts or rejects each one with a reason and an exact quote.
4. Playbook factory. It mines patterns from training chains and also proposes new angles. A playbook is YAML. Its trigger makes no LLM call and uses a small safe expression language.
5. Backtest gate. Weekly as-of dates replay tenders the factory never saw, with all TED notices of the same buyers as the hit universe. A playbook goes live only with 5 distinct tenders from 3 buyers, precision of at least 0.10, a median lead of 180 days, a win over B1 prior information notices and B2 contract clock, both test folds, and precision of at least 1.2 times the base rate.
6. Signal desk and MCP. Each week the live playbooks run on new data. Each prediction is matched to a product line of a supplier, at most 20 cards a week, each with a brief. An MCP server gives Viran's Claude 12 tools to list, run and backtest playbooks and to explain each signal.

### Why this design

- No black box. Every flag is a readable rule plus a dated, quoted public source.
- Deterministic first. Filters, links, triggers and scores are code and YAML. LLMs only extract, judge and propose, so the same input gives the same output, at USD 0.04 per hit.
- The machine finds new angles by itself, and the gate rejects every angle that does not beat the official early notices and chance.

## Architecture

```mermaid
flowchart LR
  SRC["Public sources: dataset, TED, grants, papers, building plans, minutes"] --> CON["Connectors and prefilter (rules first)"]
  CON --> EXT["Extractors (cheap LLM tier)"]
  EXT --> SIG[("Signals: URL, date, exact quote")]
  SIG --> DET["Tender detective (backward from real tenders)"]
  DET --> CH[("Signal chains")]
  CH --> FAC["Playbook factory (mined and proposed)"]
  FAC --> BT["Backtest and gate (against B0, B1, B2)"]
  BT --> LIVE[("Live playbooks")]
  LIVE --> DESK["Signal desk (at most 20 cards per supplier and week)"]
  DESK --> BRIEF["Supplier briefs"]
  SIG --> CAS["Building cascade (floor plan, rooms)"]
  CAS --> TWIN["3D twin data"]
  LIVE --> IF["CLI, MCP server, read API"]
  DESK --> IF
  TWIN --> IF
  IF --> UI["UI: static JSON on GitHub Pages, no backend"]
```

The engine is Python 3.12 with DuckDB tables in Parquet files. The UI is React with three.js for the 3D twin. Every LLM call goes through one client that caches it, checks the USD 30 budget and writes it to a ledger.

## Quick start

You need `git`, `uv` and, for the UI, `bun`. uv installs Python 3.12 for you.

```bash
git clone https://github.com/silvekoski/backcast.git
cd backcast
uv sync
uv run backcast --version     # prints the logo and "backcast 1.0.0"
cp .env.example .env          # then fill in the keys
```

Keys live only in `.env`. `OPENROUTER_API_KEY` is needed only for the steps that call an LLM. `HF_TOKEN` is needed for the dataset download.

**Hugging Face access.** The dataset `viran-ai/win-before-the-tender-drops` is gated. Sign in on Hugging Face, open the dataset page and accept its terms. Approval is automatic. Then make a read token, put it in `.env` as `HF_TOKEN`, and download the dataset:

```bash
HF_TOKEN=... uvx --from huggingface_hub hf download viran-ai/win-before-the-tender-drops \
  --repo-type dataset --local-dir data/raw/hf
mv data/raw/hf/data/*.parquet data/raw/hf/
```

The dataset keeps its files in a `data/` folder, so the `mv` line moves them to the paths in `config.yaml`. After this step, `data/raw/hf/notices.parquet` and `data/raw/hf/documents.parquet` exist.

**Optional: floor-plan segmentation.** The twin walls come from a U-Net floor-plan model (see `docs/decisions/ws5-seg.md`). The model file is not in git. Put it at `data/models/floorplan-seg.pt` and run the step with two extra packages, `torch` and `segmentation-models-pytorch`:

```bash
cd engine && uv run --with torch --with segmentation-models-pytorch python -m backcast.cascade.segment
```

### Reproduce the data, the backtest and the deep cases

Run the commands in this order from the repository root. Each command that can call an LLM has `--dry-run`, which prints the item count and the cost estimate and calls no LLM. The right column is the spend of that step in the build run, from `ui/public/data/budget.json`. `uv run backcast budget` reads the ledger in `data/`, so it shows this spend only on the build machine. A fresh clone starts at USD 0.

| Command | What it does | LLM spend in the build run |
|---|---|---:|
| `uv run backcast ingest` | Dataset and older TED notices, buyers, contract clock signals | none |
| `uv run backcast link` | Procedures: the notice history of each purchase | none |
| `uv run backcast fetch papers_grants` | research.fi and CORDIS grants | USD 0.4461 |
| `uv run backcast fetch permits_construction` | Construction projects and press | USD 0.0285 |
| `uv run backcast fetch minutes` | Council and board minutes | USD 0.0723 |
| `uv run backcast papers` | Paper reader and installed base | USD 0.8779 |
| `uv run backcast cascade tuni-sahkotalo-noodi` | Floor plans, rooms and the 3D twin of Noodi | USD 0.0211 |
| `uv run python -m backcast.extract.translate` | English text for every quote in another language | USD 0.5701 |
| `uv run backcast detect --sample 120` | Tender detective on a stratified sample of 120 tenders | USD 1.5797 |
| `uv run python -m backcast.connectors.ted_universe` | TED notices of the same buyers, so the backtest can find hits outside the dataset | none |
| `uv run backcast factory run` | Mine, propose, compile, backtest, gate and retire playbooks | USD 0.7774 |
| `uv run backcast backtest` | Backtest of every live and candidate playbook, writes `docs/BACKTEST.md` | none |
| `uv run backcast desk --week 2026-W48` | Signal cards and briefs, at most 20 per supplier and week | USD 0.1138 |
| `uv run python -m backcast.cases` | Fetches the source page of every case event into `data/raw/` (TED, research.fi, aka.fi, Tampere University, City of Tampere). Without it, `case run` marks those quotes "not found" | none |
| `uv run backcast case run noodi` | A deep case: checks each quote against the fetched source and prints the lead time. Also `fintims`, `turku-microscope`, `fi-roadmap`. Quotes from the dataset also need `data/raw/hf` | none |
| `uv run backcast export ui` | Static JSON for the UI in `ui/public/data/` | none |

The ledger total of the build run is USD 4.5758 of the USD 30 budget (`spent_usd` in `ui/public/data/budget.json`). The rest (USD 0.0890) went to keyword lists, supplier profile drafts, the hit matcher and a smoke test. `docs/BACKTEST.md` shows USD 4.5757 because the backtest ran before the last desk calls (USD 0.0002). Non-demo calls stop at USD 27. The LLM client caches every call, so a repeated call costs nothing. The cache lives in `data/`, which is not in git. A rebuild from a fresh clone sends new calls, and model output can differ a little from the published run.

Read-only commands that call no LLM: `uv run backcast budget`, `uv run backcast funnel`, `uv run backcast brief rfi:79869 --supplier sup-instruments`.

Tests: `uv run pytest -q engine/tests`. Tests that need the gated dataset or the built tables skip when these files are missing.

### The UI

```bash
cd ui && bun install && bun run dev
```

Open the address that Vite prints (port 5173 when it is free). The UI reads the static JSON in `ui/public/data/`, so it needs no backend.

## MCP setup in five lines

1. Run `uv sync`. Without the tables, the read tools answer from `ui/public/data/`. `get_chain` and the run tools need the tables from the quick start.
2. From the repository root: `claude mcp add backcast -- uv run --directory "$PWD" python -m backcast.mcp_server`
3. Start Claude Code and ask it to call `budget_status` to check the connection. In a fresh clone it shows USD 0 spent.
4. Ask for `list_playbooks(status="live")`, then `explain_signal(signal_id="rfi:79869")`.
5. The server has 12 tools and one resource per playbook. It publishes and sends nothing. [docs/INTEGRATION.md](docs/INTEGRATION.md) lists every tool.

## Results

From [docs/BACKTEST.md](docs/BACKTEST.md), run `bt-20261129-050905`. Train period 2025-06-01 to 2026-05-31. Test period 2026-06-01 to 2026-11-26. Percentages have at most one decimal, as in the UI and the deck. `ui/public/data/backtest.json` holds the exact values.

- Test tenders: 37,303 (dataset 5,101, the rest TED API notices of the same buyers).
- Hits: 55 predictions on 42 distinct tenders. False alarms: 28. Pending: 156. Precision: 66.3%.
- Median lead time: 471 days. Share of hits with 365 days or more: 67.3%. Share under 180 days: 14.5%.
- Hits that B1 and B2 missed: 27. Recall on the addressable set: 2%.

Backcast against the baselines (test tenders):

| Baseline | Tenders covered | Median lead (days) | 365 days or more | Under 180 days |
|---|---:|---:|---:|---:|
| B0: Call for tenders | 37,303 | 0 | 0% | 100% |
| B1: Prior information notices | 1,572 | 152 | 21.6% | 55.9% |
| B2: Contract clock | 998 | 166 | 14% | 56.4% |
| Backcast playbooks (live) | 42 | 504.5 | 73.8% | 16.7% |

This table counts distinct tenders, with the best lead time of each tender. The median of 471 days above counts hit predictions.

The 5 live playbooks on the test period (26 playbooks tested):

| Playbook | Origin | Hits | Distinct tenders | False alarms | Pending | Precision | Median lead | Lift | Chance p |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| pb-aging-instrument-fleet-replacement v4 | proposed | 5 | 5 | 1 | 6 | 83.3% | 498 | 4.27 | 0.0014 |
| pb-k16-instrument-aging v4 | human | 10 | 8 | 10 | 35 | 50% | 390 | 2.25 | 0.0059 |
| pb-k7-grant-names-instrument v4 | human | 18 | 18 | 12 | 78 | 60% | 435.5 | 1.3 | 0.088 |
| pb-m-pin-names-equipment v6 | mined | 15 | 12 | 0 | 20 | 100% | 558 | 1.67 | 0.00047 |
| pb-new-method-needs-instrument-class v4 | proposed | 7 | 6 | 5 | 17 | 58.3% | 471 | 1.44 | 0.17 |

Lift is precision divided by the base rate of the same buyers and class. LLM cost per hit: USD 0.0414 (top-level `cost_per_hit_usd` in `ui/public/data/backtest.json`: all signal extraction and factory spend divided by the 55 test hits). The smaller `overall.cost_per_hit_usd` (USD 0.0110) counts only the extraction cost of the signals that the 5 live playbooks read.

Extended run after the freeze: the detective searched 650 tenders instead of 120 and the factory ran 3 more rounds (45 playbooks tested). It gives 8 live playbooks, 91 hits on 60 tenders at 56.5% precision and a median lead of 498 days per hit, but only 1 playbook survives the Bonferroni check. The submission keeps the frozen run above. Details: [docs/BACKTEST_EXTENDED.md](docs/BACKTEST_EXTENDED.md).

## Deep cases

Each case is a YAML file in `cases/` with a URL, a date and an exact quote for every event. `uv run backcast case run <case>` checks each quote against the fetched source. `engine/tests/test_ws8_cases.py` holds the golden tests.

| Case | Signal (public date) | Tender (date) | Lead time |
|---|---|---|---:|
| Noodi building cascade (`cases/noodi.yaml`) | Zoning plan 8757 proposal: the new part of Sähkötalo will hold laboratories (2023-06-30) | First Noodi tender, laboratory washing machines on Hilma (2026-03-17) | 991 days |
| Noodi chain from the tender detective (`ui/public/data/chains.json`) | Tampere University announces the Sähkötalo expansion (2024-05-07) | Biosafety cabinets and glove boxes for Noodi, TED 340043-2026 (2026-05-19) | 742 days |
| FINTIMS, a grant names the instrument (`cases/fintims.yaml`) | research.fi funding decision for FINTIMS, University of Helsinki (2022-12-13) | Thermal ionisation mass spectrometer, TED 790608-2024 (2024-12-23), awarded to Isotopx Ltd | 741 days |
| Turku widefield microscope, installed base and incumbent (`cases/turku-microscope.yaml`) | EU tender for the microscope (2016-06-24) | Upgrade of the same Nikon Ti2 system given directly to BergmanLabora AB, TED 318596-2026 (2026-05-08) | n/a |
| Forward list, Finnish research infrastructure roadmap (`cases/fi-roadmap.yaml`) | 21 infrastructures selected for the roadmap 2025 to 2028 (2024-12-03) | No tender yet | n/a |

The Turku case has no lead time because it shows the incumbent effect, not an early signal. The forward list is a list of signals that wait for their tenders.

## Known limits

- The dataset covers about one year. Of all 26 tested playbooks, 1,628 predictions are pending because their window is still open on 2026-11-26. 156 of them come from the 5 live playbooks. Pending is never a false alarm.
- 26 playbooks were tested on the same test period of about six months, so one can pass the gate by luck. After a Bonferroni correction, 2 of the 5 live playbooks keep a chance p-value under 0.05 (0.012 and 0.037).
- 35 of the 55 hits are in Finland. Recall on the addressable tenders is 2%.
- 19 of the 55 hits share a product class with the prediction. The others match on buyer, CPV and words.
- A false alarm can be a real tender on a national portal that is neither in the dataset nor on TED. National copies of TED notices are not removed, so distinct tender counts can be too high.
- The construction playbooks behind the Noodi chain are still candidates. Their lift over the base rate is 0.46 and 0.58, below the gate of 1.2.
- No sent signal card names a department (K6). 40 of the 45 sent cards have no unit, and the other 5 show a paper author in the unit field. Department fit works only in the product match.
- No connector reads job postings (K13) or satellite images (K24). The Helsinki minutes (Ahjo) are not connected, because the open API needs a key.
- No floor plan of Noodi itself is public. The 3D twin uses the public Sähkötalo floor plans from a City of Tampere planning document.

[docs/BACKTEST.md](docs/BACKTEST.md) has the full list. [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) shows each Viran requirement with its status and proof.

## Credits and license

[CREDITS.md](CREDITS.md) lists the code, data, fonts and media that Backcast uses. Examples are the ui-starter-kit, three.js, Remotion, the PromptHack 05 dataset, TED, research.fi, CORDIS and OpenAlex. The two context facts in the video and the deck (77 days, 1 in 4) come from the Viran challenge brief ([docs/sources/viran-brief.md](docs/sources/viran-brief.md)). The code is under the [MIT License](LICENSE).
