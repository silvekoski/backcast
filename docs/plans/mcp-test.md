# MCP integration test: a fresh Claude Code session follows docs/INTEGRATION.md

A headless Claude Code session in an empty temp directory got only the path of `docs/INTEGRATION.md`.
It connected the Backcast MCP server from `--mcp-config`, listed the playbooks and ran `explain_signal`.

## Command

```bash
cd "$(mktemp -d)"
claude -p "Read /home/slopsoftwareagent3/prompt-strategy-hackathon/docs/INTEGRATION.md and follow it. The Backcast MCP server is already configured for this session, so do not install anything. Then list the Backcast playbooks and explain one signal with explain_signal. Report what you found." \
  --mcp-config mcp.json --strict-mcp-config --allowedTools "Read" "mcp__backcast__*" \
  --output-format stream-json --verbose > transcript.jsonl
# mcp.json is .mcp.json.example with the repository path filled in
```

## Transcript

- MCP servers: `[{"name": "backcast", "status": "connected", "source": "dynamic"}]`
- Backcast tools seen: `mcp__backcast__backtest_playbook`, `mcp__backcast__budget_status`, `mcp__backcast__explain_signal`, `mcp__backcast__get_brief`, `mcp__backcast__get_building`, `mcp__backcast__get_chain`, `mcp__backcast__get_funnel`, `mcp__backcast__get_playbook`, `mcp__backcast__get_signals`, `mcp__backcast__list_playbooks`, `mcp__backcast__propose_playbooks`, `mcp__backcast__run_playbook`

**Tool call:** `Read` `{"file_path": "/home/slopsoftwareagent3/prompt-strategy-hackathon/docs/INTEGRATION.md"}`

Result:

```
1	# How to add Backcast to your backend
2	
3	Backcast finds public signals that come months before a public tender. Examples are research grants, papers, construction projects, council minutes and contract end dates. Each playbook is a rule set that turns signals into predictions. A historical backtest proves each playbook.
4	
5	This guide is for a person or a Claude session that starts with no other context. Follow the steps in order. Every command runs from the repository root.
6	
7	## 1. Install
8	
9	You need `git`, `uv` and Python 3.12 (uv installs Python for you).
10	
11	```bash
12	git clone https://github.com/silvekoski/backcast.git
13	cd backcast
14	uv sync
15	uv run backcast --version
16	```
17	
18	The last command prints the Backcast logo and the version. If it does, the install works.
19	
20	## 2. Keys (.env)
21	
22	Copy `.env.example` to `.env` and fill in the values. Keys live only in `.env`. Never commit that file.
23	
24	| Name | When you need it |
25	|---|---|
26	| `OPENROUTER_API_KEY` | Only for steps that call an LLM: extraction, playbook proposals and briefs. Read tools do not need it. |
27	| `HF_TOKEN` | To download the dataset. The account must accept the dataset terms first. |
28	| `ELEVENLABS_API_KEY`, `ELEVENLABS_VOICE_ID`, `PROMPTHACK_URL` | Not for the engine. The video and the submission use them. |
29	
30	## 3. Build the data
31	
32	Download the gated dataset `viran-ai/win-before-the-tender-drops` into `data/raw/hf/`:
33	
34	```bash
35	HF_TOKEN=... 
... (8084 more characters)
```

**Tool call:** `ToolSearch` `{"query": "select:mcp__backcast__list_playbooks,mcp__backcast__explain_signal,mcp__backcast__get_signals,mcp__backcast__budget_status"}`

Result:

```

```

**Tool call:** `mcp__backcast__budget_status` `{}`

Result:

```
{
  "total_usd": 30.0,
  "spent_usd": 1.527955,
  "remaining_usd": 28.472045,
  "stop_usd": 27.0,
  "lines": [
    {
      "workstream": "ws3",
      "step": "paper_extract",
      "model": "anthropic/claude-haiku-5.5",
      "calls": 1285,
      "cost_usd": 0.867074
    },
    {
      "workstream": "ws2",
      "step": "grant_extract",
      "model": "anthropic/claude-haiku-5.5",
      "calls": 1176,
      "cost_usd": 0.256174
    },
    {
      "workstream": "ws2",
      "step": "cordis_extract",
      "model": "anthropic/claude-haiku-5.5",
      "calls": 705,
      "cost_usd": 0.183055
    },
    {
      "workstream": "ws2",
      "step": "minutes_extract",
      "model": "anthropic/claude-haiku-5.5",
      "calls": 234,
      "cost_usd": 0.072251
    },
    {
      "workstream": "ws5",
      "step": "fitout_extract",
      "model": "anthropic/claude-haiku-5.5",
      "calls": 308,
      "cost_usd": 0.028475
    },
    {
      "workstream": "ws1",
      "step": "adjudicate_hit",
      "model": "anthropic/claude-sonnet-5.5",
      "calls": 6,
      "cost_usd": 0.0193
    },
    {
      "workstream": "ws5",
      "step": "roomtype_suggest",
      "model": "anthropic/claude-haiku-5.5",
      "calls": 10,
      "cost_usd": 0.012778
    },
    {
      "workstream": "ws6",
      "step": "supplier_draft:sup-labfurniture",
      "model": "anthropic/claude-haiku-5.5",
      "calls": 3,
      "cost_usd": 0.00835
    },
    {
      "workstream": "ws5",
      "step": "plan_rooms",
   
... (4745 more characters)
```

**Tool call:** `mcp__backcast__list_playbooks` `{"status": "all"}`

Result:

```
{"result":[{"id":"pb-k11-contract-end","version":1,"status":"candidate","origin":"human","name":"An awarded contract ends, so the buyer tenders again 3 to 12 months before the end","family":"contract_clock","countries":"all","window_days":[-365,-91],"test_hits":0,"test_false_alarms":0,"test_precision":null,"test_median_lead_days":null,"cost_per_hit_usd":null,"gate_passed":false},{"id":"pb-k16-instrument-aging","version":1,"status":"candidate","origin":"human","name":"An instrument seen in papers reaches its replacement age","family":"papers_grants","countries":"all","window_days":[30,730],"test_hits":0,"test_false_alarms":0,"test_precision":null,"test_median_lead_days":null,"cost_per_hit_usd":null,"gate_passed":false},{"id":"pb-k2-contract-termination","version":1,"status":"candidate","origin":"human","name":"Minutes record a contract termination or a stopped procurement","family":"minutes","countries":"all","window_days":[7,540],"test_hits":0,"test_false_alarms":0,"test_precision":null,"test_median_lead_days":null,"cost_per_hit_usd":null,"gate_passed":false},{"id":"pb-k3-construction-fitout","version":1,"status":"candidate","origin":"human","name":"A lab or hospital building project is followed by fit-out tenders","family":"permits_construction","countries":"all","window_days":[120,1100],"test_hits":0,"test_false_alarms":0,"test_precision":null,"test_median_lead_days":null,"cost_per_hit_usd":null,"gate_passed":false},{"id":"pb-k3-fitout-left-to-user","version":1,"status":"ca
... (674 more characters)
```

**Tool call:** `mcp__backcast__get_signals` `{"supplier_id": "sup-instruments"}`

Result:

```
{
  "supplier_id": "sup-instruments",
  "week": null,
  "weeks": [],
  "n": 0,
  "cards": [],
  "note": "No cards for this supplier. Run `backcast desk` and `backcast export ui`."
}
```

**Tool call:** `mcp__backcast__explain_signal` `{"signal_id": "rfi:26333"}`

Result:

```
{
  "signal_id": "rfi:26333",
  "title": "Otaniemi Micro- and Nanotechnology Research Infrastructure",
  "kind": "infrastructure_grant",
  "family": "papers_grants",
  "source": {
    "name": "research_fi",
    "url": "https://research.fi/en/results/funding/26333",
    "public_date": "2020-01-21",
    "date_confidence": "high",
    "retrieved_at": "2026-11-29 01:03:41",
    "language": "fi"
  },
  "quote": "Otaniemen mikro- ja nanoteknologioiden infrastruktuuri\nOtaNano is a national research indrastructure (RI) offering a wide variety of facilities for the needs of micro- and nanoscience and technology, and quantum engineering.",
  "quote_en": "Otaniemi Micro- and Nanotechnology Research Infrastructure\nOtaNano on kansallinen tutkimusinfrastruktuuri, joka tarjoaa laajan valikoiman laitteistoja mikro- ja nanotieteen ja -teknologian sekä kvanttitekniikoiden tutkimukseen.",
  "buyer": {
    "buyer_id": "FI-26473754",
    "name": "Teknologian tutkimuskeskus VTT Oy",
    "unit": null,
    "country": "FI"
  },
  "expected_purchase": null,
  "product_classes": [],
  "value_tier": "100k-1M",
  "rule": {
    "extractor": "connectors.research_fi+extract_grant.v1",
    "playbook_rule": null,
    "details": {
      "project_id": 26333,
      "acronym": null,
      "funder_project_number": "327727",
      "funder": "Research Council of Finland",
      "funding_type_src": "Research infrastructure",
      "call": "FIRI 2019: Finland's roadmap infrastructures, international memberships 2019
... (996 more characters)
```

## Final answer

I followed the guide and skipped the install steps (1 to 4), because the MCP server already runs. The connection works, the six playbooks are all unproven candidates, and `explain_signal` returned a full path for `rfi:26333`.

## Connection
`budget_status` shows USD 1.53 spent of USD 30.00. USD 28.47 remains, and the stop limit is USD 27.

## Playbooks
`list_playbooks(status="all")` returned six playbooks. All six are `candidate`, version 1, origin `human`, for all countries. None has backtest numbers: test hits are 0, precision is null and `gate_passed` is false. There are no live or retired playbooks.

| Id | Family | Rule | Window (days) |
|---|---|---|---|
| `pb-k11-contract-end` | contract_clock | An awarded contract ends, so the buyer tenders again | -365 to -91 |
| `pb-k16-instrument-aging` | papers_grants | An instrument seen in papers reaches its replacement age | 30 to 730 |
| `pb-k2-contract-termination` | minutes | Minutes record a contract termination or a stopped procurement | 7 to 540 |
| `pb-k3-construction-fitout` | permits_construction | A lab or hospital building project comes before fit-out tenders | 120 to 1100 |
| `pb-k3-fitout-left-to-user` | permits_construction | Construction documents leave equipment to the user | 60 to 900 |
| `pb-k7-grant-names-instrument` | papers_grants | An infrastructure grant or EU project names an instrument | 60 to 900 |

## Signal `rfi:26333`
`get_signals(supplier_id="sup-instruments")` returned no cards, so I used the example id from the guide.

- **Signal:** "Otaniemi Micro- and Nanotechnology Research Infrastructure" (OtaNano), kind `infrastructure_grant`, family `papers_grants`.
- **Source:** research.fi, https://research.fi/en/results/funding/26333, public date 2020-01-21, date confidence high.
- **Buyer:** Teknologian tutkimuskeskus VTT Oy (`FI-26473754`), matched by registry id with score 100.
- **Grant:** Research Council of Finland, call FIRI 2019, EUR 503,440, from 2020 to 2022-12-31, value tier 100k-1M.
- **Why it fired:** the extractor `connectors.research_fi+extract_grant.v1` matched the keyword "research infrastructure" / "tutkimusinfrastruktu".
- **Instruments named:** micro- and nanotechnology research equipment, and quantum technology equipment.
- **Funnel stage:** "signals linked to a buyer". The signal has no playbook rule, no score, no predictions, no chains and no cards.

## Problems found
- **No backtest results:** the `factory run` and `backtest` steps did not run on this data, or they wrote no results.
- **No signal cards:** the tool note says to run `backcast desk` and `backcast export ui`.
- **Mixed quote fields:** in `rfi:26333`, `quote` has a Finnish title with English body text, and `quote_en` has an English title with Finnish body text. The body texts are in the wrong fields.
- **Empty fields:** `product_classes` is empty and `expected_purchase` is null, although the signal names two instruments.

I did not run `backcast desk`, `export ui`, `factory run` or `backtest`, and I did not call the tools that spend LLM budget. I tried only the supplier `sup-instruments` and only one signal, so I did not check if the quote problem occurs in other signals.

## Run

- Result: success, turns: 7, duration: 19398 ms.
- Claude Code session cost (not OpenRouter): USD 0.5234.
