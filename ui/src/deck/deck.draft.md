# Deck copy (draft)

Place: the `#/deck` route, 12 slides at 1920x1080 (spec 15.4). The lead does the plain-English pass by hand while Deft has no account.
Save the result as `submission/copy/deck.deft.md` or `ui/src/deck/deck.deft.md`. The deck loads a deft file first.

Rules: keep each `### key` heading. Keep each `{{placeholder}}`. The deck fills them from `ui/public/data/*.json` at runtime. Do not write a number by hand.

Slide 1 takes its title and tagline from `title` and `tagline` in `submission/copy/`. The step names in the slide 3 diagram are Viran's names and stay in the code.

## Text

### problem
Public buyers write the specification months before a tender is published. They often write it with the first supplier who talks to them. When the tender is public, the race is mostly over.

### insight.title
The specification is written months before the tender

### insight.body
The buyer plans each new item long before the call for tenders. Grants, building approvals, papers and board minutes show the plan in public. Backcast reads these traces.

### insight.caption
Median lead time before the tender for each method. Backtest on {{n_tenders_test}} test tenders, {{test_period}}.

### picture.title
Backcast in one picture

### picture.body
Viran collects, matches and qualifies tenders. Backcast adds one step before them. It finds the need before the tender exists.

### picture.first
Public signals become playbooks. Live playbooks become signal cards for each supplier.

### picture.collect
Every tender from the major platforms.

### picture.match
Each tender against what a company sells.

### picture.qualify
Read the documents and check if the company can win.

### steps.title
How it works in four steps

### steps.1
**Tender detective.** It starts from a real tender and searches back in time: grants, papers, building approvals, minutes and contract dates.

### steps.2
**Playbook factory.** It turns these chains into rules and backtests them on tenders it did not learn from.

### steps.3
**Signal desk.** It runs the live rules on new data and matches each signal to the real products of a supplier.

### steps.4
**MCP server.** Viran's own Claude runs all of it.

### factory.title
The playbook factory

### factory.body
A playbook is a readable rule. For example: a research infrastructure grant names an instrument, so expect a tender for it. The factory mines rules from real chains and also proposes new rules. A playbook goes live only when it beats the official early notices on tenders it did not learn from.

### factory.live
{{n_live_playbooks}}, {{n_proposed}} of them proposed by the machine itself.

### proof.title
Proof: one chain, from signal to tender

### proof.body
Every signal has a URL, a public date and an exact quote. Every flag traces back to a playbook and a rule.

### proof.caption
Backtest on {{n_tenders_test}} test tenders in {{n_countries}} countries, {{test_period}}.

### twin.title
The 3D twin

### twin.body
Backcast reads the floor plan of a real building. It predicts what each room will buy and links each prediction to its signals.

### funnel.title
The funnel and the cost

### funnel.body
Cheap rules read everything first. An LLM reads only the items that pass the prefilter. Each stage shows its rule and its LLM cost.

### funnel.budget
LLM spend for the whole project: {{spent_usd}} of a {{total_usd}} budget.

### brief.title
The supplier brief

### brief.body
Each signal card comes with a brief: who to contact, the incumbent, past prices and the questions for pre-market dialogue. Backcast shows contacts in the demo only. It sends nothing.

### mcp.title
Viran's Claude runs Backcast through MCP

### mcp.body
The Backcast MCP server gives Viran's own Claude the same tools as the team. Claude can list playbooks, run them, explain a signal and read the brief.

### mcp.tools
- `list_playbooks(status)`
- `get_playbook(id)`
- `run_playbook(id, as_of, countries)`
- `backtest_playbook(id, fold)`
- `propose_playbooks(n)`
- `get_signals(supplier_id, week)`
- `get_chain(tender_id)`
- `explain_signal(signal_id)`
- `get_brief(signal_id)`
- `get_funnel(run_id)`
- `get_building(building_id)`
- `budget_status()`

### mcp.explain
`explain_signal` returns the full path: the source, the quote, the rule, the playbook, the score and the funnel stage.

### results.title
Results against the baselines

### results.body
Backcast finds {{hits}} tenders at {{precision}} precision. The median lead time is {{median_lead_days}} days. The official early notices and the contract clock missed {{hits_missed_by_baselines}} of these hits.

### results.caption
Backtest on {{n_tenders_test}} test tenders, {{test_period}}. LLM cost of {{cost_per_hit}} per hit.

### close.title
Links and team

### close.body
Built for PromptHack 05, Viran challenge "Win before the tender drops".

### team
silvekoski, founder. Team "bob the builder".

