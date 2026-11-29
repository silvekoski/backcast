# Demo path for a judge (3 minutes)

Use a clean browser window. The demo needs no sign-in, no install and no backend. Every number on screen comes from the static JSON in `ui/public/data/`.

Start here: https://silvekoski.github.io/backcast/#/cases

| Time | Step | Exact clicks | What to point at |
|---|---|---|---|
| 0:00 | Cases | Open the link above. The **Noodi** tab is selected. | The **Facts** box on the right: lead time 991 days, first event 30 Jun 2023, tender 17 Mar 2026, 36 events. |
| 0:20 | Noodi replay | Click the blue **Replay** button at the top right of the case card. Click **Stop** when the 2026 tenders appear. | The events come in date order. First the zoning plan proposal (30 Jun 2023) and the building announcement (7 May 2024). Then the foundation stone (3 Mar 2025) and roof height (28 Oct 2025). Last, the 2026 tenders that name Noodi. Each event has its exact quote and a source link. Click **www.tampere.fi** under the first event to open the zoning plan document. |
| 0:50 | A chain with quotes | Click **Signals** in the top bar. Keep supplier **Carl Zeiss Microscopy** and week **2026-W48**. Click card **1**, "Field emission and routine scanning electron microscopes at Oulun yliopisto". | The **Chain** section starts with the roadmap entry (3 Dec 2024). Next is the research.fi grant (20 Nov 2025), with the Finnish quote and its English text. Last is the expected tender window (29 Nov 2026 to 8 May 2028). Scroll to **Playbook and rule**: the rule that fired, in plain words. |
| 1:15 | The playbook | Click **Playbooks** in the top bar, then the **Live (5)** tab, then **Aging fleet of the same instrument class at one buyer**. | Origin **Proposed**: the playbook factory wrote this playbook. The **Backtest** table (test: 5 hits, 1 false alarm, precision 83.3%, median lead 498 days). The **Note** with its failure modes. The **YAML** with the trigger, the window and the gate checks. |
| 1:40 | The backtest | Click **Backtest** in the top bar. | The tiles: 55 hit predictions on 42 distinct tenders, 28 false alarms, 156 pending, precision 66.3%, median lead time 471 days. **Comparison with baselines**: B1 prior information notices 152 days, B2 contract clock 166 days, Backcast playbooks 505 days. Scroll to **Known limits**. |
| 2:05 | The twin | Click **Buildings** in the top bar. Click the round play button at the bottom left of the twin. Then click the **Room** tab. Then click **3D**. | The replay lights up rooms when their signals and tenders become public. The **Room** panel opens on "Noodi (uudisosa), 1. kerros" with **Items** and **Evidence**. The biosafety cabinet item links to the tender ted:FI:340043-2026 (19 May 2026) and its award (19 Jul 2026). |
| 2:30 | The brief | Click **Signals**, then card **1** again. Scroll to **Brief**. | **Contacts**: roles first, names only from papers, grants and minutes, each with its source, never from notices. **Price intel**: the incumbent JEOL Nordic AB and the P25, P50 and P75 of past awards. Then the installed base, talking points, spec gaps, questions and bid notes. |
| 2:45 | The MCP | In a terminal (see below), or open [docs/INTEGRATION.md](INTEGRATION.md). | Viran's own Claude runs the same steps through 12 MCP tools. The server publishes and sends nothing. |

## The MCP step in a terminal

You need `git`, `uv` and Claude Code. The dataset is not needed for this step.

```bash
git clone https://github.com/silvekoski/backcast.git && cd backcast && uv sync
claude mcp add backcast -- uv run --directory "$PWD" python -m backcast.mcp_server
claude -p "Call explain_signal for rfi:79869. Which playbook fired, and which source and quote does it cite?" --allowedTools "mcp__backcast__*"
```

Without the built tables, `list_playbooks`, `get_playbook`, `get_signals`, `explain_signal`, `get_brief`, `get_building` and `get_funnel` answer from the exported JSON in the repository. `get_chain` and the run tools need the tables from the README quick start.

## Notes for the presenter

- 505 days on the Backtest page is 504.5 days in `docs/BACKTEST.md`, rounded. It counts distinct tenders with the best lead time of each. 471 days counts hit predictions.
- Noodi has two lead times. 991 days runs from the zoning plan proposal to the first Noodi tender (`cases/noodi.yaml`). 742 days runs from the building announcement to the biosafety cabinet tender (the tender detective chain in `ui/public/data/chains.json`).
- For a chain that ends in a real tender, click **Cases**, then **FINTIMS**. The research.fi funding decision is from 13 Dec 2022. The tender for the instrument came 741 days later, on 23 Dec 2024.
