# ws4 part 2b plan: final backtest, gate, one factory round, desk, export

Spec: 7.4, 7.5, 7.9, 6.3, 14. Time box 75 minutes. LLM slice USD 2.0 (factory round at most USD 1.5, strong tier).

## Inputs

- The TED API hit universe (part `notices/ted_api_test`, `hit_origin` on each scored prediction).
- All playbooks in `playbooks/live` and `playbooks/candidate`. Gate numbers in `config.yaml`, unchanged.

## Steps

1. Report: hits split by origin (dataset or TED API) and baselines on the same tender universe.
   The base rate also uses that universe. A multiple testing note gives a chance p-value per playbook.
2. A live playbook YAML is never rewritten. The old file goes to `playbooks/history/<id>.v<N>.yaml` and the new file gets version N+1.
3. Full backtest run and gate on every live and candidate playbook.
4. One factory round: mine, up to 6 new angles, compile, backtest, gate. A proposed angle must name a source and a kind that exist together in `signals`.
5. Report files: `docs/BACKTEST.md`, `ui/public/data/backtest.json`, `ui/public/data/playbooks.json`.
6. Desk for 2026-W48, then `backcast export ui`. Check every export file and the cards of the three suppliers.
7. Full test suite.

## Checks

- Gate thresholds are the `config.yaml` values.
- Factory spend for the round stays at or under USD 1.5.
- No live playbook file changes in place.
