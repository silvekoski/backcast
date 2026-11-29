# ws4 plan: playbook factory and backtest

Spec: 7.4, 7.5, 6.3, 2.1 (R1, R2, R5, R9, R10, R14, R15, R18), docs/PLAYBOOK_SPEC.md. Time box 3 hours. LLM slice USD 4.0 (workstream `factory`).

## Inputs

- Tables `signals`, `notices`, `procedures`, `buyers`, `chains` (detective, may still be empty).
- `linker/hit_matcher.py` and `backtest/baselines.py` (ws1).
- `config.yaml` keys `backtest` and `gate`. Supplier profiles in `suppliers/`.

## Outputs

- `engine/backcast/factory/runtime.py`: load, compile and run a playbook. Safe expression evaluator. No LLM call in the trigger.
- `engine/backcast/factory/loop.py`: mine, propose, compile, backtest, gate, write, retire.
- `engine/backcast/factory/__init__.py`: functions for ws7 (`run_playbook`, `backtest_playbook`, `propose_playbooks`, `factory_run`, `backtest_run`, `write_report`).
- `engine/backcast/backtest/harness.py`, `metrics.py`, `report.py`.
- `playbooks/{live,candidate,retired}/*.yaml` and `*.md`. Seed playbooks with `origin: human`.
- `prompts/factory_propose.v1.md`.
- `docs/BACKTEST.md`, `ui/public/data/backtest.json`, `ui/public/data/playbooks.json`.
- Table parts `playbooks/main`, `predictions/backtest`, `backtest_runs/main`, `backtest_results/main`, `funnel_runs/backtest`, `funnel_runs/factory`.

## Steps

1. Runtime and compile step, with unit tests.
2. Seed playbooks for K2, K3, K7 and K9, K11, K16.
3. Harness: weekly as-of dates, one firing per signal set, hit matcher scoring, outcomes, folds.
4. Metrics, baselines through the same harness, base rate and lift (R18).
5. Leakage tests.
6. Factory loop. It mines only chains of train tenders, so test tenders do not shape the playbooks.
7. Report and UI exports.

## Checks

- No prediction uses a signal with `public_date` after its `as_of`.
- A train tender never counts in a test metric. A pending prediction is never a false alarm.
- The compile step rejects unknown fields, bad ops, bad expressions, unknown keyword lists and missing prompts.
- The gate uses the config numbers as they are. Every gate number goes into the YAML and the report.
- Spend stays under USD 4.0. A rerun costs nothing (LLM cache).
