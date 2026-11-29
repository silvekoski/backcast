# Detective and backtest rerun plan

Time box 60 minutes. LLM limit USD 0.6 (strong tier, workstream `detective`).

## Inputs

- Signals after the signals fix: translations, the new kind `direct_award_notice`, construction rule.
- Backups of the old contract clock and construction parts in /tmp/sigfix/.
- Review findings 17, 23 and 24 (the others belong to other workstreams).

## Steps

1. Pick the chains to rerun: an accepted signal changed kind or got a new translation, plus the 7 deep case tenders.
2. Turku (finding 24): find the root cause and fix it in the detective. Check the fix on Turku first.
3. Rerun `detect --tender-ref` for each picked tender (merge into chains/main).
4. Rerun `python -m backcast.backtest.report` with the options of the last run (no options, so `--ted-limit 0`).
5. Report the headline and the change against run bt-20261129-031920.

## Checks

- Turku has no accepted 2023 link. The judge still accepts the real links of the other deep cases.
- Gate thresholds do not change. The detective tests and the ws4 tests pass.
