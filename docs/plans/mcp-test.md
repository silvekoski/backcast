# MCP integration test: a fresh Claude Code session follows docs/INTEGRATION.md

Date: 2026-11-29 (after the final backtest, run `bt-20261129-050905`). Claude Code 2.1.332.

Two fresh headless Claude Code sessions ran in an empty temp directory. Nothing was configured in advance. The first session read `docs/INTEGRATION.md` and wrote the server configuration. The second session connected the server from that file, as section 4 of the guide says, and called the tools. Spec 14.9 needs a session that connects, lists the playbooks, explains a signal and runs a playbook. All four worked.

## Step 1: the session writes the configuration

```bash
cd "$(mktemp -d)"
claude -p "You start with no other context. The Backcast repository is at <repo>. Read <repo>/docs/INTEGRATION.md and follow its section 4 'Connect the MCP server', the option with a JSON configuration file. Write the file .mcp.json in the current directory, with the absolute repository path filled in. Do not install anything and do not run other commands. Then print the file." \
  --strict-mcp-config --allowedTools "Read" "Write" --output-format stream-json --verbose > setup.jsonl
```

The session read `docs/INTEGRATION.md` and `.mcp.json.example`, then wrote this content:

```json
{
  "mcpServers": {
    "backcast": {
      "command": "uv",
      "args": ["run", "--directory", "/home/slopsoftwareagent3/prompt-strategy-hackathon", "python", "-m", "backcast.mcp_server"]
    }
  }
}
```

Claude Code treats `.mcp.json` as a sensitive file and asked for approval of the write. A headless session cannot give that approval, so the operator saved the exact content that the session wrote. No other change was made. The guide now says that Claude Code asks before it writes `.mcp.json`.

## Step 2: the session connects and calls the tools

```bash
claude -p "You start with no other context. Read <repo>/docs/INTEGRATION.md and follow only that file. The Backcast MCP server of its section 4 is in .mcp.json in this directory. Do these steps with the Backcast MCP tools: check the connection with budget_status, list the playbooks with list_playbooks, explain one real signal with explain_signal (get a real signal id first, as the guide says), and run one live playbook with run_playbook and use_llm=false. Do not call propose_playbooks or backtest_playbook, and never call run_playbook with use_llm=true. Report what each call returned and any step of the guide that did not work." \
  --mcp-config .mcp.json --strict-mcp-config \
  --allowedTools "Read" "mcp__backcast__budget_status" "mcp__backcast__list_playbooks" "mcp__backcast__get_playbook" "mcp__backcast__get_signals" "mcp__backcast__explain_signal" "mcp__backcast__run_playbook" \
  --output-format stream-json --verbose > transcript.jsonl
```

Result: exit code 0, 11 turns, 33 seconds.

- MCP servers: `[{"name": "backcast", "status": "connected", "source": "dynamic"}]`
- Backcast tools seen (12): `backtest_playbook`, `budget_status`, `explain_signal`, `get_brief`, `get_building`, `get_chain`, `get_funnel`, `get_playbook`, `get_signals`, `list_playbooks`, `propose_playbooks`, `run_playbook`.

Tool calls, in order:

1. `Read docs/INTEGRATION.md`, then `Read .mcp.json`.
2. `budget_status()`: total USD 30.0, spent USD 4.575827, remaining USD 25.424173, stop USD 27.0, with the spend lines by workstream, step and model.
3. `list_playbooks(status="all")`: 27 playbooks, 5 live, 21 candidate, 1 retired. The 5 live playbooks have the same test hits, false alarms, precision and median lead days as docs/BACKTEST.md (for example `pb-k7-grant-names-instrument`: 18 hits, 12 false alarms, precision 0.6, median lead 435.5 days).
4. `get_signals(supplier_id="sup-instruments")`: 20 cards for week 2026-W48. The result was too large for the tool result limit of the client, so the client saved it to a file. The session read the signal ids from that file with `grep`.
5. `explain_signal(signal_id="rfi:86345")`: research.fi grant, https://research.fi/en/results/funding/86345, public date 2025-11-20. Quote "Projektissa hankitaan uutta laitekantaa ohutkalvojen valmistukseen, nanoskaalan 3D tulostukseen sekä in situ -elektronimikroskooppi." with its English text. Playbook `pb-k7-grant-names-instrument`, funnel stage "after the cap", card rank 1, status sent.
6. `run_playbook(id="pb-k7-grant-names-instrument", as_of="2026-06-01", countries=["FI"], use_llm=false)`: 43 open predictions for Finnish buyers. The signal `rfi:86345` is one of them.
7. `budget_status()` again: spent USD 4.575827, so the session spent no LLM budget.

## Problems found and what changed

- `get_signals` returns 20 full cards with their chains and briefs, so the result is large. The guide now says so.
- `run_playbook` said "top 50 by score", but it returned the predictions in window order. Fix: `engine/backcast/mcp_server.py` now sorts by score before it takes the top 50. A direct call after the fix gives the same 43 predictions, highest score first.
- The `run_playbook` example in the guide did not pass `use_llm`, and the default is true. The example now passes `use_llm=false`, and the guide says that the default is true.

Not tested here: sections 1 to 3 (install, keys, data build), because the build steps rewrite the final backtest data. The scratch copy test in docs/decisions/ws12-docs.md covers the read tools without `data/`.
