Manual plain-English pass (Deft not available, see docs/DECISIONS.md D8).

# README introduction

Place: README.md, section "What Backcast does", after the ASCII logo, the SVG logo, the tagline and the links (spec 15.6, item 6). Five sentences. Draft: `readme-intro.draft.md`.

## Text

Backcast finds what a public buyer will buy before the tender is published. The tender detective starts from real tenders and searches back for the signals before them: grants, papers, building plans, minutes and contract end dates. The playbook factory writes readable playbooks from these chains, and the backtest keeps only those that beat prior information notices and the contract clock. The signal desk runs the live playbooks each week and gives each supplier at most 20 signal cards, each with a quoted source. Through the Backcast MCP server, Viran's own Claude can list, run and backtest playbooks, propose new ones, and read chains, signals and briefs.

## Checks (spec 0.7)

- Five sentences. The longest has 24 words. No em dash, no semicolon, no marketing adjective.
- One name for one thing: tender detective, playbook factory, playbook, backtest, signal desk, signal. The draft said "rules" for playbooks. The pass uses "playbooks" only.
- Numbers: "20" is `config.yaml` desk.cap_per_supplier_week. The draft placeholder `{{n_tenders}}` is gone from this text. The README results section gives the test tender count (37,303, `docs/BACKTEST.md` headline) next to the table.
- "Beat prior information notices and the contract clock" is the gate check `beats_baselines` against B1 and B2 (`config.yaml` gate, `docs/BACKTEST.md` gate checks). The draft said "the official early notices". The pass uses the official term, so it matches B1 in the results table.
- "Building approvals" became "building plans". The connectors read construction projects and the zoning plan of Noodi, not approvals as such.
- "Signals a week" became "signal cards". A card can hold more than one signal. The cap counts cards (`backcast desk` help, the Signals page).
- Nothing new is claimed. Each step named here exists as a command: `backcast detect`, `backcast factory run`, `backcast backtest`, `backcast desk`, and the MCP server `python -m backcast.mcp_server`.
- Review fix (2026-11-29): "Viran's own Claude can run all of it" claimed too much. No MCP tool runs the tender detective or the weekly signal desk (`engine/backcast/mcp_server.py`, 12 tools). The last sentence now names what the tools do, with the same words as the description. README.md has the same sentence.
