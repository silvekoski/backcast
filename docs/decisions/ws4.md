# ws4 decisions (playbook factory and backtest)

1. **Periods.** Train is the 365 days before `train_end` (2025-06-01 to 2026-05-31). `config.yaml` has no train start, and the dataset has few tenders before mid 2025. Test fold 0 is `test_start` to the last dataset date (2026-11-26). Fold 1 ends the day before `fold2_split`. Fold 2 starts on `fold2_split`.
   Each fold is a separate simulation.
2. **One firing per signal set.** A signal goes to a playbook once, on the first weekly as-of date where it is visible. Signals that give the same key (playbook, buyer, CPV prefixes, product classes of `expected_purchase`) on that date form one signal set. While that window is open, later signals with the same key do not fire. They do not join the open prediction, because that would add a signal published after its as-of date.
3. **Window.** The window starts at the anchor plus `min_days`, but never before the as-of date. A window that closed before the as-of date gives no prediction. The default anchor is the signal public date.
4. **Window anchor.** `window.anchor_from` (for example `details.contract_end`) lets a playbook count from another date. Then negative offsets are allowed. The `Window` model has no such field, so the runtime reads it from the raw YAML and the writer keeps it. Contract request filed.
5. **Link fields are expressions.** `buyer_from`, `unit_from` and `expected_purchase_from` use the same safe language as `score.add[].when`. A dotted path still works. A string literal lets a fit-out playbook say what it predicts. `a or b` returns the first true value, as in Python.
6. **`fields.buyer_types` is a filter** when it is not empty. Readers expect a playbook that says "university" to fire only for universities.
7. **Class names become words.** The runtime writes `light_microscope` as "light microscope" in `expected_purchase`. The hit matcher regexes need word boundaries.
8. **What counts as a hit.** The ws1 matcher verdict must be "hit". The notice must be a competition notice or an award without a call. A notice of a planned tender is a signal (B1), not a tender. The first call of the tender must be inside the window and inside the evaluated period.
   A prediction cannot hit the tender that its own signal came from. Matches with TED history notices (origin `ted_api` in `notices`) are reported apart.
9. **Borderline is not a hit.** No LLM adjudicates borderline matches in the backtest. This keeps the run deterministic and free. The report counts the borderline-only predictions.
10. **Lead time** is the first call date minus the earliest signal public date, as in the B1 and B2 baselines. Signals with date confidence "low" stay out of lead time metrics.
11. **Gate counts distinct tenders.** Two predictions that hit the same tender count once for `min_hits`. Precision stays per prediction.
12. **Baseline for the gate.** The median lead advantage compares with the stronger of B1 and B2 over the test tenders (205 days, B2).
13. **Stability.** Each fold needs 1 or more hits and precision of `min_precision` or more.
14. **Base rate (R18).** Take the buyers of the same type and country as the prediction. The base rate is the share of them that publish a tender with an overlapping CPV prefix in the same window. Lift = precision / mean base rate. A hit also needs a text match, so the lift is a low estimate.
   BacktestResult has no field for it, so it is in the report, in `backtest_runs.config_json` and in `last_run.json`. Contract request filed.
15. **Strict hits.** The report also counts hits whose tender shares a product class with the prediction. Many matcher hits match on words only.
16. **Hit matcher fix (ws1 file).** Generic words ("instrument", "instruments", "instrumentation", "infrastructure", "research", "platform", "device", "devices") are now stop words. Before, the text "ELT instruments" matched any tender with the word "instrument" (text part 1.0).
   The ws1 tests still pass. With this fix the K7 seed lost 3 of its 7 test hits and failed the gate.
17. **Mining uses train chains only.** Chains of test tenders would put test outcomes into the playbooks. The detective samples mostly test tenders, so few chains qualify. The factory reports this count.
18. **Proposal rounds see train numbers only.** The second round of new angles reads the train numbers of the first round. Test numbers are used only by the gate.
19. **No edit in place.** The factory never changes the rules of a live playbook. A changed rule set becomes a new playbook with the suffix "-v" and the new version number. The backtest block is a report, so each run refreshes it (spec 7.4, step 7).
20. **Cost.** Cost per signal = producer spend (ws2, ws3, ws5) / signals. Playbook cost = the cost per signal of its sources, times the signals that its trigger reads, plus its own LLM steps. Cost per hit = (producer + factory spend) / overall hits.
21. **Overall scope.** The overall numbers cover the live playbooks. With no live playbook, they cover every evaluated playbook, and the report says so.
22. **Seeds are honest.** The six seed playbooks have `origin: human`. They come from K2, K3, K7, K9, K11 and K16. Their rules were written before any test run and did not change after it.
