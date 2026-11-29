# ws4 part 2b decisions (final backtest, gate, factory round)

1. **Base rate on the hit universe.** Hits now include TED API notices, so the base rate must use them too. Otherwise the lift is too high.
   The population is the buyers that have at least one notice in part `notices/ted_api_test`. For these buyers we see the dataset and TED.
   The numerator counts their dataset and TED tenders. A buyer with a TED notice tenders more often than a random buyer. So the base rate is a high estimate and the lift a low one.
   Without that part (tests, old data), the old rule applies: dataset tenders of every buyer.
2. **Chance p-value.** For each playbook, the report gives the binomial chance of its hits or more in its resolved predictions. The hit chance is the base rate.
   The base rate needs only a CPV match, so the p-value is cautious. A Bonferroni check multiplies it by the number of playbooks tested on the test period.
3. **Live playbooks get a new version.** `dump_playbook` never rewrites a file in `playbooks/live`. When the content changes, the old file moves to `playbooks/history/<id>.v<N>.yaml`. The new file has version N+1.
   The id stays the same, so the desk, the UI and the MCP server keep their links. A rule change still gets a new id `<id>-v<N>` (decision ws4 19).
   This replaces the part of ws4 decision 19 that let a run refresh the backtest block in place.
4. **YAML before tables.** `backtest_run` now writes the YAML files before it writes table `playbooks`. Before, that table showed the numbers of the run before.
5. **Same universe for the baselines.** The B0, B1 and B2 coverage table counts dataset tenders and TED API tenders, as the hits do.
   The report also gives the dataset count apart.
6. **TED check off.** The old TED query per false alarm (`ted_api_check`) is not needed now, because TED notices count as hits.
   The factory default `ted_limit` is 0. The report shows hits by origin instead.
7. **One factory round of new angles.** The round uses `--patterns 0 --angles 6 --rounds 1`. The 4 mined patterns were already proposed in earlier rounds.
8. **A proposed angle must name a real source and kind.** `loop.angle_errors` checks that `trigger.sources` and `trigger.kinds` are not empty.
   It also checks that each kind has signals from one of the named sources. A failed check goes to the repair call with the other compile errors.
9. **Broad expected purchase.** The report now warns when a live playbook names 4 or more product classes in its expected purchase. Such a playbook gets a text match more easily.
   The new live playbook `pb-aging-instrument-fleet-replacement` names 5 classes. The gate still passes it, because the gate has no rule for this.
