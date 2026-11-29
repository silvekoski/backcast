# Extended backtest report (after the submission freeze)

## About this extended run

This is an extended run. We made it on 2026-11-29 between 11:50 and 12:31, after the submission freeze. Its backtest run id is `bt-20261129-121904`. The factory run id is `fac-20261129-120114`.

The submission headline stays the frozen run `bt-20261129-050905` in `docs/BACKTEST.md` (decision D16). The video, the deck, the description and the README quote the frozen run. This report does not replace it.

What changed:
- Tender detective: 530 more tenders, so 650 chains in total (the frozen run had 120). The order was train-period tenders first (117), then tenders before the train period (198), then test-period tenders (215). All 32 countries, the three supplier fields, new buys and renewals. The judge is the strong tier with the same prompt (judge v2) as in the frozen run.
- Factory: mining reads train chains only (tender published before 2026-06-01). Then 3 proposal rounds with up to 8 new angles each, plus 10 mined patterns. Each proposed angle must name a source and kind that exist in the signals table (`loop.angle_errors`).
- Backtest: every playbook, old and new, with the same harness, the same TED API hit universe (`notices/ted_api_test`) and the same gate in `config.yaml`, with `min_lift` 1.2. We did not change any gate threshold.

What did not change: the code, the signals, the hit matcher and the TED API universe. The 26 playbooks of the frozen run got the same test numbers (hits, false alarms, pending, precision and median lead) in this run. So the harness gives the same result on the same input.

## Extended run against the frozen run

| Measure | Frozen run | Extended run |
|---|---:|---:|
| Backtest run id | bt-20261129-050905 | bt-20261129-121904 |
| Detective chains (tenders searched) | 120 | 650 |
| Chains with an accepted signal | 17 | 80 |
| Train chains for mining / accepted train links | 51 / 26 | 359 / 86 |
| Mined patterns | 4 | 10 |
| Playbooks tested on the test period (Bonferroni factor) | 26 | 45 |
| Live playbooks | 5 | 8 |
| Hits (predictions) | 55 | 91 |
| Distinct tenders hit | 42 | 60 |
| False alarms | 28 | 70 |
| Precision | 0.6627 | 0.5652 |
| Median lead per hit (days) | 471 | 498 |
| Median lead per tender (days) | 504.5 | 571 |
| Hits that B1 and B2 missed | 27 | 36 |
| Cost per hit, live playbook cost (USD) | 0.0110 | 0.0149 |
| Cost per hit, producer and factory spend (USD) | 0.0414 | 0.0335 |
| Ledger total (USD) | 4.5757 | 9.9309 |
| Live playbooks with a Bonferroni adjusted p under 0.05 | 2 (pb-m-pin-names-equipment 0.012, pb-aging-instrument-fleet-replacement 0.037) | 1 (pb-m-pin-names-equipment 0.021) |
| All playbooks with a Bonferroni adjusted p under 0.05 | 3 (the 2 above and the candidate pb-k11-contract-end) | 2 (pb-m-pin-names-equipment and the candidate pb-k11-contract-end) |

How to read it:
- Three new playbooks went live. `pb-instrument-seen-heavy-in-methods` has 20 hits on 16 tenders, precision 0.34 and lift 1.58.
- `pb-m-pin-concrete-equipment-all-buyers` has 9 hits, precision 0.90 and lift 1.35. `pb-m-pin-medical-device-lead-cpv33` has 7 hits, precision 0.78 and lift 1.28.
- All five frozen live playbooks stay live.
- The live scope has more hits, more distinct tenders and a longer median lead. Its precision is lower, mostly because the new live playbook `pb-instrument-seen-heavy-in-methods` has precision 0.34.
- The Bonferroni factor goes from 26 to 45. The factory added 18 playbooks, and this table also counts the retired `pb-m-hospital-pin-medical-device`, which the frozen run left out. On the same basis the change is 26 to 44 (aging: adjusted p 0.0625, names-equipment: 0.0209). The conclusions do not change. With that factor, `pb-aging-instrument-fleet-replacement` (chance p 0.0014) gets an adjusted p of 0.064 and no longer passes the check. None of the three new live playbooks passes it.
- So the extra tries give more hits, but weaker evidence per playbook. Each pass of the gate is weaker evidence when there are more tries.
- Overlap: the extended run has 36 more hits but only 18 more distinct tenders. Two of the three new live playbooks are prior information notice rules that cite the same example chains as `pb-m-pin-names-equipment`, and they add 0 and 1 tenders that B1 and B2 missed.
- Cost per hit: the row "producer and factory spend" uses the same formula as the frozen run. The new spend divided by the new hits is USD 5.355 / 36 = USD 0.149 per extra hit, because the detective run (USD 4.579) found chains, not hits.
- Versions: the frozen live playbooks show v5 and v7 here (v4 and v6 in the frozen run), because the gate writes a new version each run. Their rules are the same. `pb-m-pin-names-equipment` lists only `sup-medtech` in `suppliers_served` in this run.

Factory funnel of this run: 34 proposals, 18 compiled, 16 duplicates of a stored playbook, 0 rejected. Of the 18 new playbooks, 3 passed the gate and 15 stay candidates.

LLM spend of this run: USD 5.355 (detective USD 4.579, factory USD 0.776). The ledger went from USD 4.576 to USD 9.931 of the USD 30 project budget.

Files of this run in the repository:
- `ui/public/data/backtest_extended.json`: the backtest export of this run.
- `playbooks/extended/{live,candidate,retired}/`: the playbooks of this run, YAML and notes. Their backtest blocks carry the factory run id `fac-20261129-120114` (the retired one `bt-20261129-050027`), with the numbers of run `bt-20261129-121904`.
- The tables of this run (chains, predictions, backtest results) are not in the repository. The frozen tables in `data/tables` stay as they were.

The full report of the extended run follows. It is the output of `backcast.backtest.report`. Only its first heading and the file paths in its first paragraph are changed.

## Full report of the extended run

Run `bt-20261129-121904`, generated 2026-11-29 12:30:02. Every number below comes from this run. The same numbers are in `ui/public/data/backtest_extended.json` and in the backtest block of each playbook YAML in `playbooks/extended/`.

## How the backtest works

- Train period: 2025-06-01 to 2026-05-31. Test period: 2026-06-01 to 2026-11-26 (the last dataset date).
- Fold 1: 2026-06-01 to 2026-08-31. Fold 2: 2026-09-01 to 2026-11-26. The gate needs the playbook to work in both folds.
- As-of dates are weekly (7 days). On each date a playbook sees only signals with a public date on or before that date.
- Each signal set fires once, on the first as-of date where it is visible. The window never starts before the as-of date.
- A hit is a tender of the same buyer that the ws1 hit matcher scores as a hit inside the window. The tender can be in the dataset or be a TED API notice of the same buyer (a call, or an award without a call). The same rule applies to the playbooks and to B1 and B2. When both match, the dataset tender counts.
- The first call of the tender must be inside the evaluated period, so train tenders never count in test numbers. A prediction cannot hit the tender that its own signal came from, or a TED copy of it (first call 7 days or less from the own tender).
- A false alarm is a closed window with no matching tender. A pending prediction has an open window. Pending is never a false alarm.
- Lead time is the first call date of the tender minus the earliest signal public date. Signals with a low date confidence stay out of lead time numbers.

## Headline

- Scope: live (pb-aging-instrument-fleet-replacement v5, origin proposed, pb-instrument-seen-heavy-in-methods v1, origin mined, pb-k16-instrument-aging v5, origin human, pb-k7-grant-names-instrument v5, origin human, pb-m-pin-concrete-equipment-all-buyers v1, origin mined, pb-m-pin-medical-device-lead-cpv33 v1, origin mined, pb-m-pin-names-equipment v7, origin mined, pb-new-method-needs-instrument-class v5, origin proposed). Test tenders: 37,303 (dataset 5,101, the rest TED API notices of the same buyers). Addressable dataset tenders (CPV and text match a supplier product line): 99.
- Hits: 91 predictions on 60 distinct tenders (dataset 36 hits on 19 tenders, TED API 55 hits on 41 tenders). False alarms: 70. Pending: 261. Precision: 0.5652.
- Median lead time: 498 days. Share of hits with 365 days or more: 72%. Share under 180 days: 12%.
- Recall on the addressable set: 0.0303. Hits that B1 and B2 missed: 36.

## Backcast against the baselines (test tenders)

| Baseline | Tenders covered | Median lead (days) | 365 days or more | Under 180 days |
|---|---:|---:|---:|---:|
| B0: Call for tenders | 37,303 | 0 | 0% | 100% |
| B1: Prior information notices | 1,572 | 152 | 22% | 56% |
| B2: Contract clock | 998 | 166 | 14% | 56% |
| Backcast: Backcast playbooks (live) | 60 | 571 | 78% | 15% |

The tender universe of this table is the dataset plus the TED API notices of the same buyers.

B1 and B2 also run through the same harness and universe as the playbooks:

| Baseline | Hits | Dataset hits | TED API hits | Distinct tenders | False alarms | Pending | Precision | Median lead | Base rate | Lift |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B1_prior_info | 247 | 110 | 137 | 204 | 54 | 689 | 0.8206 | 92 | 0.3471 | 2.36 |
| B2_cancellation | 47 | 31 | 16 | 41 | 45 | 68 | 0.5109 | 42 | 0.2243 | 2.28 |
| B2_contract_end | 133 | 63 | 70 | 124 | 81 | 1,126 | 0.6215 | 118 | 0.2832 | 2.19 |

## Playbooks on the test period

| Playbook | Origin | Status | Hits | Dataset / TED API hits | Distinct tenders | Strict hits | False alarms | Pending | Precision | Median lead | 365+ | <180 | Buyers | Countries | Missed by B1/B2 | Cost per hit (USD) | Base rate | Lift | Chance p | Gate |
|---|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| pb-aging-instrument-fleet-replacement v5 | proposed | live | 5 | 3 / 2 | 5 | 3 | 1 | 6 | 0.8333 | 498 | 60% | 0% | 5 | 1 | 2 | 0.0107 | 0.1951 | 4.27 | 0.0014 | pass |
| pb-instrument-seen-heavy-in-methods v1 | mined | live | 20 | 10 / 10 | 16 | 6 | 39 | 79 | 0.339 | 831.5 | 95% | 0% | 12 | 5 | 13 | 0.0374 | 0.2143 | 1.58 | 0.018 | pass |
| pb-k16-instrument-aging v5 | human | live | 10 | 4 / 6 | 8 | 3 | 10 | 35 | 0.5 | 390 | 60% | 20% | 5 | 2 | 4 | 0.0053 | 0.2227 | 2.25 | 0.0059 | pass |
| pb-k7-grant-names-instrument v5 | human | live | 18 | 4 / 14 | 18 | 8 | 12 | 78 | 0.6 | 435.5 | 61% | 28% | 14 | 10 | 17 | 0.0241 | 0.4601 | 1.3 | 0.088 | pass |
| pb-m-pin-concrete-equipment-all-buyers v1 | mined | live | 9 | 4 / 5 | 8 | 3 | 1 | 19 | 0.9 | 450 | 67% | 11% | 6 | 3 | 0 | 0 | 0.6666 | 1.35 | 0.1 | pass |
| pb-m-pin-medical-device-lead-cpv33 v1 | mined | live | 7 | 1 / 6 | 7 | 5 | 2 | 7 | 0.7778 | 398 | 57% | 29% | 7 | 4 | 1 | 0 | 0.6063 | 1.28 | 0.24 | pass |
| pb-m-pin-names-equipment v7 | mined | live | 15 | 8 / 7 | 12 | 5 | 0 | 20 | 1 | 558 | 80% | 7% | 7 | 3 | 2 | 0 | 0.6004 | 1.67 | 0.00047 | pass |
| pb-new-method-needs-instrument-class v5 | proposed | live | 7 | 2 / 5 | 6 | 0 | 5 | 17 | 0.5833 | 471 | 71% | 0% | 6 | 4 | 4 | 0.0093 | 0.4048 | 1.44 | 0.17 | pass |
| pb-aging-heavy-instrument-repeated-use v1 | proposed | candidate | 0 | 0 / 0 | 0 | 0 | 0 | 2 | n/a | n/a | n/a | n/a | 0 | 0 | 0 | n/a | n/a | n/a | n/a | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd, min_lift_over_base_rate |
| pb-cancelled-instrument-retender v1 | proposed | candidate | 0 | 0 / 0 | 0 | 0 | 0 | 2 | n/a | n/a | n/a | n/a | 0 | 0 | 0 | n/a | n/a | n/a | n/a | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd, min_lift_over_base_rate |
| pb-construction-project-fitout-equipment v1 | mined | candidate | 4 | 0 / 4 | 4 | 1 | 13 | 72 | 0.2353 | 591.5 | 75% | 25% | 4 | 3 | 2 | 0 | 0.5118 | 0.46 | 1 | fail: min_hits, min_lift_over_base_rate |
| pb-contract-end-hospital-imaging v1 | proposed | candidate | 3 | 1 / 2 | 2 | 3 | 0 | 6 | 1 | 385 | 67% | 0% | 3 | 1 | 1 | 0 | 0.5294 | 1.89 | 0.15 | fail: min_hits, stable_two_folds |
| pb-contract-end-instrument-maintenance v1 | proposed | candidate | 0 | 0 / 0 | 0 | 0 | 0 | 10 | n/a | n/a | n/a | n/a | 0 | 0 | 0 | n/a | n/a | n/a | n/a | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd, min_lift_over_base_rate |
| pb-contract-end-single-bid-instrument v1 | proposed | candidate | 1 | 0 / 1 | 1 | 1 | 2 | 13 | 0.3333 | 53 | 0% | 100% | 1 | 1 | 0 | 0 | 0.6537 | 0.51 | 0.96 | fail: min_hits, min_buyers, min_median_lead_days, beats_baselines, stable_two_folds, min_lift_over_base_rate |
| pb-direct-award-instrument-followon v1 | proposed | candidate | 2 | 1 / 1 | 2 | 1 | 2 | 11 | 0.5 | 745.5 | 100% | 0% | 2 | 1 | 1 | 0 | 0.2019 | 2.48 | 0.18 | fail: min_hits, min_buyers |
| pb-erc-project-names-instrument v1 | proposed | candidate | 1 | 0 / 1 | 1 | 0 | 2 | 6 | 0.3333 | 778 | 100% | 0% | 1 | 1 | 0 | 0.1839 | 0.3746 | 0.89 | 0.76 | fail: min_hits, min_buyers, stable_two_folds, min_lift_over_base_rate |
| pb-eu-project-research-infrastructure-instrument v1 | proposed | candidate | 3 | 1 / 2 | 3 | 2 | 0 | 21 | 1 | 489 | 100% | 0% | 3 | 3 | 3 | 0.0613 | 0.8 | 1.25 | 0.51 | fail: min_hits |
| pb-facility-instrument-heavy-class v1 | proposed | candidate | 5 | 2 / 3 | 4 | 1 | 5 | 37 | 0.5 | 696 | 100% | 0% | 4 | 2 | 2 | 0.1497 | 0.3207 | 1.56 | 0.19 | fail: min_hits |
| pb-grant-names-electron-microscopy v1 | proposed | candidate | 3 | 0 / 3 | 3 | 1 | 1 | 5 | 0.75 | 491 | 67% | 0% | 3 | 3 | 3 | 0.1476 | 0.3688 | 2.03 | 0.15 | fail: min_hits |
| pb-hospital-operating-theatre-works-equipment v1 | proposed | candidate | 0 | 0 / 0 | 0 | 0 | 0 | 4 | n/a | n/a | n/a | n/a | 0 | 0 | 0 | n/a | n/a | n/a | n/a | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd, min_lift_over_base_rate |
| pb-hospital-ward-works-beds-monitors v1 | proposed | candidate | 1 | 0 / 1 | 1 | 0 | 1 | 16 | 0.5 | 684 | 100% | 0% | 1 | 1 | 0 | 0 | 0.4118 | 1.21 | 0.65 | fail: min_hits, min_buyers, stable_two_folds |
| pb-infra-grant-large-named-instrument v1 | proposed | candidate | 1 | 0 / 1 | 1 | 1 | 0 | 11 | 1 | 229 | 0% | 0% | 1 | 1 | 1 | 0.2508 | 0.2692 | 3.71 | 0.27 | fail: min_hits, min_buyers, beats_baselines, stable_two_folds |
| pb-k11-contract-end v1 | human | candidate | 88 | 38 / 50 | 82 | 10 | 65 | 1148 | 0.5752 | 129.5 | 11% | 70% | 65 | 17 | 22 | 0 | 0.3061 | 1.88 | 5.3e-12 | fail: min_median_lead_days |
| pb-k2-contract-termination v1 | human | candidate | 0 | 0 / 0 | 0 | 0 | 0 | 0 | n/a | n/a | n/a | n/a | 0 | 0 | 0 | n/a | n/a | n/a | n/a | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd, min_lift_over_base_rate |
| pb-k3-construction-fitout v1 | human | candidate | 5 | 0 / 5 | 4 | 5 | 11 | 72 | 0.3125 | 405 | 60% | 40% | 5 | 4 | 4 | 0 | 0.5358 | 0.58 | 0.98 | fail: min_hits, min_lift_over_base_rate |
| pb-k3-fitout-left-to-user v1 | human | candidate | 2 | 0 / 2 | 2 | 2 | 0 | 12 | 1 | 87 | 0% | 100% | 2 | 2 | 2 | 0.0142 | 0.9225 | 1.08 | 0.85 | fail: min_hits, min_buyers, min_median_lead_days, min_lift_over_base_rate |
| pb-lab-renovation-fumehood-furniture v1 | proposed | candidate | 0 | 0 / 0 | 0 | 0 | 1 | 1 | 0 | n/a | n/a | n/a | 0 | 0 | 0 | n/a | 0 | n/a | n/a | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd, min_lift_over_base_rate |
| pb-m-direct-award-names-instrument v1 | mined | candidate | 2 | 1 / 1 | 2 | 0 | 4 | 21 | 0.3333 | 35 | 0% | 100% | 1 | 1 | 2 | 0 | 0.5238 | 0.64 | 0.91 | fail: min_hits, min_buyers, min_median_lead_days, stable_two_folds, min_lift_over_base_rate |
| pb-m-hospital-pin-device-late-window v1 | mined | candidate | 6 | 1 / 5 | 6 | 4 | 3 | 1 | 0.6667 | 371 | 50% | 33% | 6 | 4 | 0 | 0 | 0.603 | 1.11 | 0.49 | fail: min_lift_over_base_rate |
| pb-m-hospital-pin-device-long-lead v1 | mined | candidate | 3 | 1 / 2 | 3 | 2 | 1 | 3 | 0.75 | 390 | 67% | 0% | 3 | 1 | 0 | 0 | 0.3824 | 1.96 | 0.16 | fail: min_hits, stable_two_folds |
| pb-m-hospital-pin-medical-device v3 | mined | retired | 13 | 7 / 6 | 12 | 1 | 10 | 22 | 0.5652 | 270 | 23% | 15% | 9 | 5 | 1 | 0 | 0.581 | 0.97 | 0.65 | fail: min_lift_over_base_rate |
| pb-m-infra-grant-instrument-cpv38 v1 | mined | candidate | 2 | 2 / 0 | 2 | 1 | 5 | 13 | 0.2857 | 895.5 | 100% | 0% | 2 | 1 | 1 | 0.1254 | 0.1868 | 1.53 | 0.39 | fail: min_hits, min_buyers |
| pb-m-infra-grant-names-heavy-instrument v1 | mined | candidate | 1 | 1 / 0 | 1 | 0 | 6 | 13 | 0.1429 | 898 | 100% | 0% | 1 | 1 | 1 | 0.2508 | 0.1062 | 1.35 | 0.54 | fail: min_hits, min_buyers |
| pb-m-infra-grant-names-instrument-university v1 | mined | candidate | 3 | 1 / 2 | 3 | 1 | 0 | 14 | 1 | 599 | 100% | 0% | 3 | 1 | 2 | 0.0836 | 0.4017 | 2.49 | 0.065 | fail: min_hits |
| pb-m-lab-hospital-building-fitout-equipment v1 | mined | candidate | 0 | 0 / 0 | 0 | 0 | 1 | 1 | 0 | n/a | n/a | n/a | 0 | 0 | 0 | n/a | 0.5882 | 0 | n/a | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd, min_lift_over_base_rate |
| pb-minutes-investment-medical-equipment v1 | proposed | candidate | 0 | 0 / 0 | 0 | 0 | 0 | 0 | n/a | n/a | n/a | n/a | 0 | 0 | 0 | n/a | n/a | n/a | n/a | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd, min_lift_over_base_rate |
| pb-minutes-purchase-decision-equipment v1 | proposed | candidate | 0 | 0 / 0 | 0 | 0 | 0 | 0 | n/a | n/a | n/a | n/a | 0 | 0 | 0 | n/a | n/a | n/a | n/a | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd, min_lift_over_base_rate |
| pb-new-method-heavy-instrument-class v1 | proposed | candidate | 0 | 0 / 0 | 0 | 0 | 0 | 1 | n/a | n/a | n/a | n/a | 0 | 0 | 0 | n/a | n/a | n/a | n/a | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd, min_lift_over_base_rate |
| pb-pin-fire-rescue-vehicle v1 | proposed | candidate | 0 | 0 / 0 | 0 | 0 | 0 | 1 | n/a | n/a | n/a | n/a | 0 | 0 | 0 | n/a | n/a | n/a | n/a | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd, min_lift_over_base_rate |
| pb-pin-hospital-reagents-framework v1 | proposed | candidate | 1 | 1 / 0 | 1 | 0 | 0 | 2 | 1 | 467 | 100% | 0% | 1 | 1 | 0 | 0 | 0.0882 | 11.34 | 0.088 | fail: min_hits, min_buyers, stable_two_folds |
| pb-pin-imaging-radiotherapy-hospital v1 | proposed | candidate | 0 | 0 / 0 | 0 | 0 | 0 | 3 | n/a | n/a | n/a | n/a | 0 | 0 | 0 | n/a | n/a | n/a | n/a | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd, min_lift_over_base_rate |
| pb-pin-university-lab-furniture v1 | proposed | candidate | 0 | 0 / 0 | 0 | 0 | 0 | 0 | n/a | n/a | n/a | n/a | 0 | 0 | 0 | n/a | n/a | n/a | n/a | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd, min_lift_over_base_rate |
| pb-single-bid-analyzer-reagent-followon v1 | proposed | candidate | 2 | 1 / 1 | 2 | 1 | 0 | 26 | 1 | 545.5 | 50% | 0% | 2 | 2 | 1 | 0 | 0.1597 | 6.26 | 0.026 | fail: min_hits, min_buyers |
| pb-single-bid-instrument-followon v1 | proposed | candidate | 0 | 0 / 0 | 0 | 0 | 3 | 71 | 0 | n/a | n/a | n/a | 0 | 0 | 0 | n/a | 0.1795 | 0 | n/a | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd, min_lift_over_base_rate |
| pb-university-lecture-hall-av-fitout v1 | proposed | candidate | 0 | 0 / 0 | 0 | 0 | 0 | 1 | n/a | n/a | n/a | n/a | 0 | 0 | 0 | n/a | n/a | n/a | n/a | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd, min_lift_over_base_rate |

A strict hit shares a product class with the prediction. The other hits match on buyer, CPV and words.
Base rate: the share of buyers of the same type and country that tender the same CPV class in a window of the same length. Lift = precision / base rate. A lift near 1 means the playbook is no better than chance.
Chance p: the probability of this many hits or more if each resolved prediction hit with the base rate (binomial tail). The base rate needs only a CPV match, so this p-value is cautious (too high).

## Multiple testing

45 playbooks were tested on the same test period (2026-06-01 to 2026-11-26). The gate is a filter over many tries. If each playbook had a small chance to pass by luck, the chance that at least one of the 45 passes by luck is much larger. So a single pass is weaker evidence than it looks.
A Bonferroni check multiplies each chance p-value by 45. A playbook with an adjusted p-value under 0.05 is unlikely to be a lucky pass, even after the many tries.
- pb-aging-instrument-fleet-replacement (proposed, live): chance p 0.0014, adjusted 0.064.
- pb-instrument-seen-heavy-in-methods (mined, live): chance p 0.018, adjusted 0.83.
- pb-k16-instrument-aging (human, live): chance p 0.0059, adjusted 0.27.
- pb-k7-grant-names-instrument (human, live): chance p 0.088, adjusted 1.
- pb-m-pin-concrete-equipment-all-buyers (mined, live): chance p 0.1, adjusted 1.
- pb-m-pin-medical-device-lead-cpv33 (mined, live): chance p 0.24, adjusted 1.
- pb-m-pin-names-equipment (mined, live): chance p 0.00047, adjusted 0.021.
- pb-new-method-needs-instrument-class (proposed, live): chance p 0.17, adjusted 1.
- The fold check also helps: a lucky pass must repeat in both test folds. The test period is still one period of about six months, and all playbooks share it.

## Train period and folds

| Playbook | Train hits | Train false alarms | Train precision | Fold 1 hits | Fold 1 precision | Fold 2 hits | Fold 2 precision |
|---|---:|---:|---:|---:|---:|---:|---:|
| pb-aging-heavy-instrument-repeated-use | 0 | 0 | n/a | 0 | n/a | 0 | n/a |
| pb-aging-instrument-fleet-replacement | 3 | 3 | 0.5 | 2 | 0.6667 | 3 | 1 |
| pb-cancelled-instrument-retender | 0 | 1 | 0 | 0 | n/a | 0 | n/a |
| pb-construction-project-fitout-equipment | 5 | 15 | 0.25 | 2 | 0.1818 | 3 | 0.3 |
| pb-contract-end-hospital-imaging | 3 | 2 | 0.6 | 3 | 1 | 0 | n/a |
| pb-contract-end-instrument-maintenance | 0 | 1 | 0 | 0 | n/a | 0 | n/a |
| pb-contract-end-single-bid-instrument | 0 | 1 | 0 | 0 | 0 | 1 | 0.5 |
| pb-direct-award-instrument-followon | 4 | 1 | 0.8 | 1 | 0.3333 | 2 | 0.5 |
| pb-erc-project-names-instrument | 1 | 1 | 0.5 | 0 | 0 | 1 | 1 |
| pb-eu-project-research-infrastructure-instrument | 11 | 8 | 0.5789 | 2 | 1 | 3 | 1 |
| pb-facility-instrument-heavy-class | 8 | 14 | 0.3636 | 5 | 0.625 | 1 | 0.3333 |
| pb-grant-names-electron-microscopy | 2 | 1 | 0.6667 | 2 | 1 | 2 | 0.5 |
| pb-hospital-operating-theatre-works-equipment | 0 | 1 | 0 | 0 | n/a | 0 | n/a |
| pb-hospital-ward-works-beds-monitors | 0 | 2 | 0 | 1 | 0.5 | 0 | 0 |
| pb-infra-grant-large-named-instrument | 2 | 6 | 0.25 | 1 | 1 | 0 | n/a |
| pb-instrument-seen-heavy-in-methods | 22 | 55 | 0.2857 | 13 | 0.3824 | 9 | 0.2812 |
| pb-k11-contract-end | 27 | 33 | 0.45 | 35 | 0.6731 | 69 | 0.552 |
| pb-k16-instrument-aging | 14 | 11 | 0.56 | 6 | 0.4 | 4 | 0.6667 |
| pb-k2-contract-termination | 1 | 1 | 0.5 | 0 | n/a | 0 | n/a |
| pb-k3-construction-fitout | 12 | 6 | 0.6667 | 3 | 0.4286 | 3 | 0.2727 |
| pb-k3-fitout-left-to-user | 0 | 0 | n/a | 1 | 1 | 1 | 1 |
| pb-k7-grant-names-instrument | 19 | 39 | 0.3276 | 11 | 0.5238 | 11 | 0.7857 |
| pb-lab-renovation-fumehood-furniture | 0 | 0 | n/a | 0 | 0 | 0 | n/a |
| pb-m-direct-award-names-instrument | 7 | 7 | 0.5 | 2 | 0.4 | 0 | 0 |
| pb-m-hospital-pin-device-late-window | 6 | 2 | 0.75 | 5 | 0.7143 | 3 | 0.5 |
| pb-m-hospital-pin-device-long-lead | 5 | 2 | 0.7143 | 3 | 0.75 | 0 | 0 |
| pb-m-hospital-pin-medical-device | 30 | 6 | 0.8333 | 10 | 0.5882 | 10 | 0.7143 |
| pb-m-infra-grant-instrument-cpv38 | 9 | 3 | 0.75 | 2 | 0.2857 | 4 | 1 |
| pb-m-infra-grant-names-heavy-instrument | 9 | 3 | 0.75 | 1 | 0.1429 | 2 | 1 |
| pb-m-infra-grant-names-instrument-university | 7 | 5 | 0.5833 | 2 | 1 | 2 | 1 |
| pb-m-lab-hospital-building-fitout-equipment | 0 | 0 | n/a | 0 | n/a | 0 | 0 |
| pb-m-pin-concrete-equipment-all-buyers | 17 | 1 | 0.9444 | 7 | 1 | 7 | 0.7 |
| pb-m-pin-medical-device-lead-cpv33 | 7 | 1 | 0.875 | 5 | 0.7143 | 5 | 1 |
| pb-m-pin-names-equipment | 16 | 1 | 0.9412 | 13 | 1 | 13 | 1 |
| pb-minutes-investment-medical-equipment | 0 | 0 | n/a | 0 | n/a | 0 | n/a |
| pb-minutes-purchase-decision-equipment | 0 | 0 | n/a | 0 | n/a | 0 | n/a |
| pb-new-method-heavy-instrument-class | 0 | 0 | n/a | 0 | n/a | 0 | n/a |
| pb-new-method-needs-instrument-class | 8 | 10 | 0.4444 | 1 | 0.25 | 6 | 0.6 |
| pb-pin-fire-rescue-vehicle | 0 | 0 | n/a | 0 | n/a | 0 | n/a |
| pb-pin-hospital-reagents-framework | 1 | 0 | 1 | 1 | 1 | 0 | n/a |
| pb-pin-imaging-radiotherapy-hospital | 0 | 0 | n/a | 0 | n/a | 0 | n/a |
| pb-pin-university-lab-furniture | 0 | 0 | n/a | 0 | n/a | 0 | n/a |
| pb-single-bid-analyzer-reagent-followon | 1 | 0 | 1 | 1 | 1 | 2 | 1 |
| pb-single-bid-instrument-followon | 2 | 0 | 1 | 0 | 0 | 0 | 0 |
| pb-university-lecture-hall-av-fitout | 0 | 0 | n/a | 0 | n/a | 0 | n/a |

## Gate checks (every number)

Gate from `config.yaml`: at least 5 distinct tenders hit, at least 3 buyers, precision at least 0.1, median lead at least 180 days, at least 2 hits that B1 and B2 missed or a median lead 90 days longer than the stronger baseline (166 days), stable on both folds, and cost per hit at most USD 0.5. The thresholds were not changed for any playbook.

- **pb-aging-heavy-instrument-repeated-use**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (null vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": null}, "fold2": {"hits": 0, "precision": null}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5); min_lift_over_base_rate FAIL (null vs 1.2)
- **pb-aging-instrument-fleet-replacement**: min_hits ok (5 vs 5); min_buyers ok (5 vs 3); min_precision ok (0.8333 vs 0.1); min_median_lead_days ok (498.0 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 2, "median_lead_advantage_days": 332.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds ok ({"fold1": {"hits": 2, "precision": 0.6667}, "fold2": {"hits": 3, "precision": 1.0}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.010653 vs 0.5); min_lift_over_base_rate ok (4.27 vs 1.2)
- **pb-cancelled-instrument-retender**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (null vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": null}, "fold2": {"hits": 0, "precision": null}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5); min_lift_over_base_rate FAIL (null vs 1.2)
- **pb-construction-project-fitout-equipment**: min_hits FAIL (4 vs 5); min_buyers ok (4 vs 3); min_precision ok (0.2353 vs 0.1); min_median_lead_days ok (591.5 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 2, "median_lead_advantage_days": 425.5} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds ok ({"fold1": {"hits": 2, "precision": 0.1818}, "fold2": {"hits": 3, "precision": 0.3}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.0 vs 0.5); min_lift_over_base_rate FAIL (0.46 vs 1.2)
- **pb-contract-end-hospital-imaging**: min_hits FAIL (2 vs 5); min_buyers ok (3 vs 3); min_precision ok (1.0 vs 0.1); min_median_lead_days ok (385.0 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 1, "median_lead_advantage_days": 219.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds FAIL ({"fold1": {"hits": 3, "precision": 1.0}, "fold2": {"hits": 0, "precision": null}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.0 vs 0.5); min_lift_over_base_rate ok (1.89 vs 1.2)
- **pb-contract-end-instrument-maintenance**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (null vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": null}, "fold2": {"hits": 0, "precision": null}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5); min_lift_over_base_rate FAIL (null vs 1.2)
- **pb-contract-end-single-bid-instrument**: min_hits FAIL (1 vs 5); min_buyers FAIL (1 vs 3); min_precision ok (0.3333 vs 0.1); min_median_lead_days FAIL (53.0 vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": -113.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": 0.0}, "fold2": {"hits": 1, "precision": 0.5}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.0 vs 0.5); min_lift_over_base_rate FAIL (0.51 vs 1.2)
- **pb-direct-award-instrument-followon**: min_hits FAIL (2 vs 5); min_buyers FAIL (2 vs 3); min_precision ok (0.5 vs 0.1); min_median_lead_days ok (745.5 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 1, "median_lead_advantage_days": 579.5} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds ok ({"fold1": {"hits": 1, "precision": 0.3333}, "fold2": {"hits": 2, "precision": 0.5}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.0 vs 0.5); min_lift_over_base_rate ok (2.48 vs 1.2)
- **pb-erc-project-names-instrument**: min_hits FAIL (1 vs 5); min_buyers FAIL (1 vs 3); min_precision ok (0.3333 vs 0.1); min_median_lead_days ok (778.0 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": 612.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": 0.0}, "fold2": {"hits": 1, "precision": 1.0}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.183881 vs 0.5); min_lift_over_base_rate FAIL (0.89 vs 1.2)
- **pb-eu-project-research-infrastructure-instrument**: min_hits FAIL (3 vs 5); min_buyers ok (3 vs 3); min_precision ok (1.0 vs 0.1); min_median_lead_days ok (489.0 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 3, "median_lead_advantage_days": 323.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds ok ({"fold1": {"hits": 2, "precision": 1.0}, "fold2": {"hits": 3, "precision": 1.0}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.061294 vs 0.5); min_lift_over_base_rate ok (1.25 vs 1.2)
- **pb-facility-instrument-heavy-class**: min_hits FAIL (4 vs 5); min_buyers ok (4 vs 3); min_precision ok (0.5 vs 0.1); min_median_lead_days ok (696.0 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 2, "median_lead_advantage_days": 530.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds ok ({"fold1": {"hits": 5, "precision": 0.625}, "fold2": {"hits": 1, "precision": 0.3333}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.14974 vs 0.5); min_lift_over_base_rate ok (1.56 vs 1.2)
- **pb-grant-names-electron-microscopy**: min_hits FAIL (3 vs 5); min_buyers ok (3 vs 3); min_precision ok (0.75 vs 0.1); min_median_lead_days ok (491.0 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 3, "median_lead_advantage_days": 325.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds ok ({"fold1": {"hits": 2, "precision": 1.0}, "fold2": {"hits": 2, "precision": 0.5}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.147622 vs 0.5); min_lift_over_base_rate ok (2.03 vs 1.2)
- **pb-hospital-operating-theatre-works-equipment**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (null vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": null}, "fold2": {"hits": 0, "precision": null}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5); min_lift_over_base_rate FAIL (null vs 1.2)
- **pb-hospital-ward-works-beds-monitors**: min_hits FAIL (1 vs 5); min_buyers FAIL (1 vs 3); min_precision ok (0.5 vs 0.1); min_median_lead_days ok (684.0 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": 518.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds FAIL ({"fold1": {"hits": 1, "precision": 0.5}, "fold2": {"hits": 0, "precision": 0.0}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.0 vs 0.5); min_lift_over_base_rate ok (1.21 vs 1.2)
- **pb-infra-grant-large-named-instrument**: min_hits FAIL (1 vs 5); min_buyers FAIL (1 vs 3); min_precision ok (1.0 vs 0.1); min_median_lead_days ok (229.0 vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 1, "median_lead_advantage_days": 63.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds FAIL ({"fold1": {"hits": 1, "precision": 1.0}, "fold2": {"hits": 0, "precision": null}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.250762 vs 0.5); min_lift_over_base_rate ok (3.71 vs 1.2)
- **pb-instrument-seen-heavy-in-methods**: min_hits ok (16 vs 5); min_buyers ok (12 vs 3); min_precision ok (0.339 vs 0.1); min_median_lead_days ok (831.5 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 13, "median_lead_advantage_days": 665.5} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds ok ({"fold1": {"hits": 13, "precision": 0.3824}, "fold2": {"hits": 9, "precision": 0.2812}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.037435 vs 0.5); min_lift_over_base_rate ok (1.58 vs 1.2)
- **pb-k11-contract-end**: min_hits ok (82 vs 5); min_buyers ok (65 vs 3); min_precision ok (0.5752 vs 0.1); min_median_lead_days FAIL (129.5 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 22, "median_lead_advantage_days": -36.5} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds ok ({"fold1": {"hits": 35, "precision": 0.6731}, "fold2": {"hits": 69, "precision": 0.552}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.0 vs 0.5); min_lift_over_base_rate ok (1.88 vs 1.2)
- **pb-k16-instrument-aging**: min_hits ok (8 vs 5); min_buyers ok (5 vs 3); min_precision ok (0.5 vs 0.1); min_median_lead_days ok (390.0 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 4, "median_lead_advantage_days": 224.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds ok ({"fold1": {"hits": 6, "precision": 0.4}, "fold2": {"hits": 4, "precision": 0.6667}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.005327 vs 0.5); min_lift_over_base_rate ok (2.25 vs 1.2)
- **pb-k2-contract-termination**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (null vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": null}, "fold2": {"hits": 0, "precision": null}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5); min_lift_over_base_rate FAIL (null vs 1.2)
- **pb-k3-construction-fitout**: min_hits FAIL (4 vs 5); min_buyers ok (5 vs 3); min_precision ok (0.3125 vs 0.1); min_median_lead_days ok (405.0 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 4, "median_lead_advantage_days": 239.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds ok ({"fold1": {"hits": 3, "precision": 0.4286}, "fold2": {"hits": 3, "precision": 0.2727}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.0 vs 0.5); min_lift_over_base_rate FAIL (0.58 vs 1.2)
- **pb-k3-fitout-left-to-user**: min_hits FAIL (2 vs 5); min_buyers FAIL (2 vs 3); min_precision ok (1.0 vs 0.1); min_median_lead_days FAIL (87.0 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 2, "median_lead_advantage_days": -79.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds ok ({"fold1": {"hits": 1, "precision": 1.0}, "fold2": {"hits": 1, "precision": 1.0}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.014238 vs 0.5); min_lift_over_base_rate FAIL (1.08 vs 1.2)
- **pb-k7-grant-names-instrument**: min_hits ok (18 vs 5); min_buyers ok (14 vs 3); min_precision ok (0.6 vs 0.1); min_median_lead_days ok (435.5 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 17, "median_lead_advantage_days": 269.5} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds ok ({"fold1": {"hits": 11, "precision": 0.5238}, "fold2": {"hits": 11, "precision": 0.7857}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.024147 vs 0.5); min_lift_over_base_rate ok (1.3 vs 1.2)
- **pb-lab-renovation-fumehood-furniture**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (0.0 vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": 0.0}, "fold2": {"hits": 0, "precision": null}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5); min_lift_over_base_rate FAIL (null vs 1.2)
- **pb-m-direct-award-names-instrument**: min_hits FAIL (2 vs 5); min_buyers FAIL (1 vs 3); min_precision ok (0.3333 vs 0.1); min_median_lead_days FAIL (35.0 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 2, "median_lead_advantage_days": -131.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds FAIL ({"fold1": {"hits": 2, "precision": 0.4}, "fold2": {"hits": 0, "precision": 0.0}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.0 vs 0.5); min_lift_over_base_rate FAIL (0.64 vs 1.2)
- **pb-m-hospital-pin-device-late-window**: min_hits ok (6 vs 5); min_buyers ok (6 vs 3); min_precision ok (0.6667 vs 0.1); min_median_lead_days ok (371.0 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": 205.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds ok ({"fold1": {"hits": 5, "precision": 0.7143}, "fold2": {"hits": 3, "precision": 0.5}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.0 vs 0.5); min_lift_over_base_rate FAIL (1.11 vs 1.2)
- **pb-m-hospital-pin-device-long-lead**: min_hits FAIL (3 vs 5); min_buyers ok (3 vs 3); min_precision ok (0.75 vs 0.1); min_median_lead_days ok (390.0 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": 224.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds FAIL ({"fold1": {"hits": 3, "precision": 0.75}, "fold2": {"hits": 0, "precision": 0.0}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.0 vs 0.5); min_lift_over_base_rate ok (1.96 vs 1.2)
- **pb-m-hospital-pin-medical-device**: min_hits ok (12 vs 5); min_buyers ok (9 vs 3); min_precision ok (0.5652 vs 0.1); min_median_lead_days ok (270.0 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 1, "median_lead_advantage_days": 104.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds ok ({"fold1": {"hits": 10, "precision": 0.5882}, "fold2": {"hits": 10, "precision": 0.7143}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.0 vs 0.5); min_lift_over_base_rate FAIL (0.97 vs 1.2)
- **pb-m-infra-grant-instrument-cpv38**: min_hits FAIL (2 vs 5); min_buyers FAIL (2 vs 3); min_precision ok (0.2857 vs 0.1); min_median_lead_days ok (895.5 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 1, "median_lead_advantage_days": 729.5} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds ok ({"fold1": {"hits": 2, "precision": 0.2857}, "fold2": {"hits": 4, "precision": 1.0}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.125381 vs 0.5); min_lift_over_base_rate ok (1.53 vs 1.2)
- **pb-m-infra-grant-names-heavy-instrument**: min_hits FAIL (1 vs 5); min_buyers FAIL (1 vs 3); min_precision ok (0.1429 vs 0.1); min_median_lead_days ok (898.0 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 1, "median_lead_advantage_days": 732.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds ok ({"fold1": {"hits": 1, "precision": 0.1429}, "fold2": {"hits": 2, "precision": 1.0}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.250762 vs 0.5); min_lift_over_base_rate ok (1.35 vs 1.2)
- **pb-m-infra-grant-names-instrument-university**: min_hits FAIL (3 vs 5); min_buyers ok (3 vs 3); min_precision ok (1.0 vs 0.1); min_median_lead_days ok (599.0 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 2, "median_lead_advantage_days": 433.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds ok ({"fold1": {"hits": 2, "precision": 1.0}, "fold2": {"hits": 2, "precision": 1.0}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.083587 vs 0.5); min_lift_over_base_rate ok (2.49 vs 1.2)
- **pb-m-lab-hospital-building-fitout-equipment**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (0.0 vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": null}, "fold2": {"hits": 0, "precision": 0.0}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5); min_lift_over_base_rate FAIL (0.0 vs 1.2)
- **pb-m-pin-concrete-equipment-all-buyers**: min_hits ok (8 vs 5); min_buyers ok (6 vs 3); min_precision ok (0.9 vs 0.1); min_median_lead_days ok (450.0 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": 284.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds ok ({"fold1": {"hits": 7, "precision": 1.0}, "fold2": {"hits": 7, "precision": 0.7}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.0 vs 0.5); min_lift_over_base_rate ok (1.35 vs 1.2)
- **pb-m-pin-medical-device-lead-cpv33**: min_hits ok (7 vs 5); min_buyers ok (7 vs 3); min_precision ok (0.7778 vs 0.1); min_median_lead_days ok (398.0 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 1, "median_lead_advantage_days": 232.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds ok ({"fold1": {"hits": 5, "precision": 0.7143}, "fold2": {"hits": 5, "precision": 1.0}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.0 vs 0.5); min_lift_over_base_rate ok (1.28 vs 1.2)
- **pb-m-pin-names-equipment**: min_hits ok (12 vs 5); min_buyers ok (7 vs 3); min_precision ok (1.0 vs 0.1); min_median_lead_days ok (558.0 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 2, "median_lead_advantage_days": 392.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds ok ({"fold1": {"hits": 13, "precision": 1.0}, "fold2": {"hits": 13, "precision": 1.0}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.0 vs 0.5); min_lift_over_base_rate ok (1.67 vs 1.2)
- **pb-minutes-investment-medical-equipment**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (null vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": null}, "fold2": {"hits": 0, "precision": null}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5); min_lift_over_base_rate FAIL (null vs 1.2)
- **pb-minutes-purchase-decision-equipment**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (null vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": null}, "fold2": {"hits": 0, "precision": null}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5); min_lift_over_base_rate FAIL (null vs 1.2)
- **pb-new-method-heavy-instrument-class**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (null vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": null}, "fold2": {"hits": 0, "precision": null}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5); min_lift_over_base_rate FAIL (null vs 1.2)
- **pb-new-method-needs-instrument-class**: min_hits ok (6 vs 5); min_buyers ok (6 vs 3); min_precision ok (0.5833 vs 0.1); min_median_lead_days ok (471.0 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 4, "median_lead_advantage_days": 305.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds ok ({"fold1": {"hits": 1, "precision": 0.25}, "fold2": {"hits": 6, "precision": 0.6}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.009301 vs 0.5); min_lift_over_base_rate ok (1.44 vs 1.2)
- **pb-pin-fire-rescue-vehicle**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (null vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": null}, "fold2": {"hits": 0, "precision": null}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5); min_lift_over_base_rate FAIL (null vs 1.2)
- **pb-pin-hospital-reagents-framework**: min_hits FAIL (1 vs 5); min_buyers FAIL (1 vs 3); min_precision ok (1.0 vs 0.1); min_median_lead_days ok (467.0 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": 301.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds FAIL ({"fold1": {"hits": 1, "precision": 1.0}, "fold2": {"hits": 0, "precision": null}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.0 vs 0.5); min_lift_over_base_rate ok (11.34 vs 1.2)
- **pb-pin-imaging-radiotherapy-hospital**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (null vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": null}, "fold2": {"hits": 0, "precision": null}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5); min_lift_over_base_rate FAIL (null vs 1.2)
- **pb-pin-university-lab-furniture**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (null vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": null}, "fold2": {"hits": 0, "precision": null}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5); min_lift_over_base_rate FAIL (null vs 1.2)
- **pb-single-bid-analyzer-reagent-followon**: min_hits FAIL (2 vs 5); min_buyers FAIL (2 vs 3); min_precision ok (1.0 vs 0.1); min_median_lead_days ok (545.5 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 1, "median_lead_advantage_days": 379.5} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds ok ({"fold1": {"hits": 1, "precision": 1.0}, "fold2": {"hits": 2, "precision": 1.0}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.0 vs 0.5); min_lift_over_base_rate ok (6.26 vs 1.2)
- **pb-single-bid-instrument-followon**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (0.0 vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": 0.0}, "fold2": {"hits": 0, "precision": 0.0}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5); min_lift_over_base_rate FAIL (0.0 vs 1.2)
- **pb-university-lecture-hall-av-fitout**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (null vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": null}, "fold2": {"hits": 0, "precision": null}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5); min_lift_over_base_rate FAIL (null vs 1.2)

## By field (CPV division of the prediction)

| Slice | Hits | False alarms | Pending | Precision | Median lead | Buyers |
|---|---:|---:|---:|---:|---:|---:|
| medical equipment (CPV 33) | 30 | 3 | 43 | 0.9091 | 474 | 10 |
| lab and precision instruments (CPV 38) | 60 | 67 | 215 | 0.4724 | 504.5 | 26 |
| CPV 42 | 0 | 0 | 1 | n/a | n/a | 0 |
| construction works (CPV 45) | 1 | 0 | 1 | 1 | 990 | 1 |
| no CPV | 0 | 0 | 1 | n/a | n/a | 0 |

## By signal family

| Slice | Hits | False alarms | Pending | Precision | Median lead | Buyers |
|---|---:|---:|---:|---:|---:|---:|
| contract_clock | 31 | 3 | 46 | 0.9118 | 498 | 10 |
| papers_grants | 60 | 67 | 215 | 0.4724 | 504.5 | 26 |

## By supplier (prediction matches a product line)

| Slice | Hits | False alarms | Pending | Precision | Median lead | Buyers |
|---|---:|---:|---:|---:|---:|---:|
| sup-instruments | 32 | 17 | 50 | 0.6531 | 484.5 | 14 |
| sup-medtech | 11 | 3 | 15 | 0.7857 | 398 | 7 |

## By country

| Slice | Hits | False alarms | Pending | Precision | Median lead | Buyers |
|---|---:|---:|---:|---:|---:|---:|
| AT | 1 | 0 | 1 | 1 | 97 | 1 |
| BE | 1 | 0 | 4 | 1 | 701 | 1 |
| CZ | 2 | 0 | 2 | 1 | 534.5 | 2 |
| DE | 2 | 1 | 8 | 0.6667 | 400 | 1 |
| DK | 3 | 3 | 6 | 0.5 | 357 | 2 |
| EE | 0 | 1 | 2 | 0 | n/a | 0 |
| EL | 0 | 0 | 2 | n/a | n/a | 0 |
| ES | 3 | 1 | 5 | 0.75 | 134 | 1 |
| FI | 61 | 53 | 152 | 0.5351 | 526 | 14 |
| FR | 0 | 0 | 2 | n/a | n/a | 0 |
| HU | 1 | 5 | 8 | 0.1667 | 620 | 1 |
| IE | 0 | 0 | 7 | n/a | n/a | 0 |
| IT | 1 | 0 | 14 | 1 | 511 | 1 |
| LT | 1 | 2 | 12 | 0.3333 | 247 | 1 |
| LV | 0 | 1 | 4 | 0 | n/a | 0 |
| NL | 4 | 2 | 5 | 0.6667 | 743.5 | 4 |
| NO | 6 | 0 | 6 | 1 | 435 | 2 |
| PL | 1 | 1 | 7 | 0.5 | 107 | 1 |
| PT | 0 | 0 | 1 | n/a | n/a | 0 |
| SE | 4 | 0 | 10 | 1 | 300 | 3 |
| SI | 0 | 0 | 3 | n/a | n/a | 0 |

## Pending predictions

1,903 predictions (playbooks, test period) are pending. The dataset ends on 2026-11-26, so their window is still open. 1,215 of them have a window that opens after the data end. Window end by quarter: 2026-Q4 57, 2027-Q1 156, 2027-Q2 142, 2027-Q3 180, 2027-Q4 288, 2028-Q1 146, 2028-Q2 120, 2028-Q3 133, 2028-Q4 142, 2029-Q1 66, 2029-Q2 110, 2029-Q3 81, 2029-Q4 79, 2030-Q1 22, 2030-Q2 39, 2030-Q3 29, 2030-Q4 27, 2031-Q1 10, 2031-Q2 9, 2031-Q3 8, 2031-Q4 7, 2032-Q1 6, 2032-Q3 1, 2032-Q4 4, 2033-Q1 1, 2033-Q2 3, 2033-Q3 2, 2033-Q4 3, 2034-Q1 2, 2034-Q2 1, 2034-Q3 3, 2034-Q4 2, 2035-Q2 1, 2035-Q3 1, 2035-Q4 4, 2036-Q1 3, 2036-Q2 1, 2036-Q3 4, 2036-Q4 2, 2037-Q1 3, 2037-Q4 1, 2040-Q2 1, 2040-Q3 1, 2048-Q2 1, 3036-Q3 1.

## Hits by origin (test period)

Dataset: the tender is in the Hugging Face dataset. TED API: the tender is a TED notice of the same buyer that the dataset does not hold (connectors/ted_universe.py). Every TED API hit has a real notice URL.

| Playbook | Dataset hits | Dataset tenders | TED API hits | TED API tenders |
|---|---:|---:|---:|---:|
| B1_prior_info | 110 | 93 | 137 | 111 |
| B2_cancellation | 31 | 26 | 16 | 15 |
| B2_contract_end | 63 | 55 | 70 | 69 |
| pb-aging-instrument-fleet-replacement | 3 | 3 | 2 | 2 |
| pb-construction-project-fitout-equipment | 0 | 0 | 4 | 4 |
| pb-contract-end-hospital-imaging | 1 | 1 | 2 | 1 |
| pb-contract-end-single-bid-instrument | 0 | 0 | 1 | 1 |
| pb-direct-award-instrument-followon | 1 | 1 | 1 | 1 |
| pb-erc-project-names-instrument | 0 | 0 | 1 | 1 |
| pb-eu-project-research-infrastructure-instrument | 1 | 1 | 2 | 2 |
| pb-facility-instrument-heavy-class | 2 | 2 | 3 | 2 |
| pb-grant-names-electron-microscopy | 0 | 0 | 3 | 3 |
| pb-hospital-ward-works-beds-monitors | 0 | 0 | 1 | 1 |
| pb-infra-grant-large-named-instrument | 0 | 0 | 1 | 1 |
| pb-instrument-seen-heavy-in-methods | 10 | 9 | 10 | 7 |
| pb-k11-contract-end | 38 | 34 | 50 | 48 |
| pb-k16-instrument-aging | 4 | 2 | 6 | 6 |
| pb-k3-construction-fitout | 0 | 0 | 5 | 4 |
| pb-k3-fitout-left-to-user | 0 | 0 | 2 | 2 |
| pb-k7-grant-names-instrument | 4 | 4 | 14 | 14 |
| pb-m-direct-award-names-instrument | 1 | 1 | 1 | 1 |
| pb-m-hospital-pin-device-late-window | 1 | 1 | 5 | 5 |
| pb-m-hospital-pin-device-long-lead | 1 | 1 | 2 | 2 |
| pb-m-hospital-pin-medical-device | 7 | 6 | 6 | 6 |
| pb-m-infra-grant-instrument-cpv38 | 2 | 2 | 0 | 0 |
| pb-m-infra-grant-names-heavy-instrument | 1 | 1 | 0 | 0 |
| pb-m-infra-grant-names-instrument-university | 1 | 1 | 2 | 2 |
| pb-m-pin-concrete-equipment-all-buyers | 4 | 3 | 5 | 5 |
| pb-m-pin-medical-device-lead-cpv33 | 1 | 1 | 6 | 6 |
| pb-m-pin-names-equipment | 8 | 5 | 7 | 7 |
| pb-new-method-needs-instrument-class | 2 | 2 | 5 | 4 |
| pb-pin-hospital-reagents-framework | 1 | 1 | 0 | 0 |
| pb-single-bid-analyzer-reagent-followon | 1 | 1 | 1 | 1 |

## Example hits

| Playbook | Signal | Buyer | Expected purchase | Tender | Lead (days) |
|---|---|---|---|---|---:|
| pb-construction-project-fitout-equipment | constr-cc6d97ce55847bcd | Etelä-Savon hyvinvointialue | biosafety cabinet, glove box, fume hood, lab furniture, lab bench, hos | [ted:FI:525516-2026](https://ted.europa.eu/en/notice/-/detail/525516-2026) | 684 |
| pb-construction-project-fitout-equipment | constr-019314db44921ddf | SYKEHUSINNKJØP HF | biosafety cabinet, glove box, fume hood, lab furniture, lab bench, hos | [ted:NO:435361-2026](https://ted.europa.eu/en/notice/-/detail/435361-2026) | 654 |
| pb-construction-project-fitout-equipment | constr-e86bb87c17ff60ae | Vantaan ja Keravan hyvinvointialue | biosafety cabinet, glove box, fume hood, lab furniture, lab bench, hos | [ted:FI:754867-2026](https://ted.europa.eu/en/notice/-/detail/754867-2026) | 529 |
| pb-construction-project-fitout-equipment | constr-e63d5de32e18264a | Department of Contracts | biosafety cabinet, glove box, fume hood, lab furniture, lab bench, hos | [ted:MT:730115-2026](https://ted.europa.eu/en/notice/-/detail/730115-2026) | 155 |
| pb-contract-end-hospital-imaging | cc:ted:FI:210538-2025 | Etelä-Pohjanmaan hyvinvointialue | MRI scanner, CT scanner, ultrasound system or x-ray imaging equipment | [ted:FI:409259-2026#FI-32213238](https://ted.europa.eu/en/notice/-/detail/409259-2026) | 439 |
| pb-contract-end-hospital-imaging | cc:ted:FI:517513-2025 | Pirkanmaan hyvinvointialue | MRI scanner, CT scanner, ultrasound system or x-ray imaging equipment | [hilma:FI:55585_20260827](https://www.hankintailmoitukset.fi/fi/public/procedure/36316/enotice/55585/) | 385 |
| pb-contract-end-hospital-imaging | cc:ted:FI:542181-2025 | Kanta-Hämeen hyvinvointialue | MRI scanner, CT scanner, ultrasound system or x-ray imaging equipment | [ted:FI:409259-2026#FI-32213078](https://ted.europa.eu/en/notice/-/detail/409259-2026) | 299 |
| pb-contract-end-single-bid-instrument | cc:ted:SE:631715-2026 | Lunds universitet | Awarded contract ends 2027-08-02: Sverige – Masspektrometer – Advanced | [ted:SE:773685-2026](https://ted.europa.eu/en/notice/-/detail/773685-2026) | 53 |
| pb-direct-award-instrument-followon | cc:ted:FI:532792-2024 | University of Turku | replacement or additional laboratory instrument: microscope, imaging s | [ted:FI:721128-2026](https://ted.europa.eu/en/notice/-/detail/721128-2026) | 774 |
| pb-direct-award-instrument-followon | cc:ted:FI:520055-2024 | Aalto University Foundation sr | replacement or additional laboratory instrument: microscope, imaging s | [hilma:FI:54829_20260816](https://www.hankintailmoitukset.fi/fi/public/procedure/35927/enotice/54829/) | 717 |
| pb-erc-project-names-instrument | cordis:101161989:FI-3134717 | HELSINGIN YLIOPISTO | mass spectrometer and matrix isolation vibrational spectroscopy instru | [ted:FI:815599-2026](https://ted.europa.eu/en/notice/-/detail/815599-2026) | 778 |
| pb-eu-project-research-infrastructure-instrument | cordis:101188037:NO-971035854 | UNIVERSITETET I OSLO | research infrastructure instrument: electron microscope, mass spectrom | [ted:NO:709678-2026](https://ted.europa.eu/en/notice/-/detail/709678-2026) | 730 |
| pb-eu-project-research-infrastructure-instrument | cordis:101188263:NL-252056395 | NEDERLANDSE ORGANISATIE VOOR TOEGEPAST NATUURWETENSCHAPPELIJK ONDERZOEK TNO | research infrastructure instrument: electron microscope, mass spectrom | [ted:NL:519634-2026](https://ted.europa.eu/en/notice/-/detail/519634-2026) | 489 |
| pb-eu-project-research-infrastructure-instrument | cordis:101188263:DK-29979812 | KOBENHAVNS UNIVERSITET | research infrastructure instrument: electron microscope, mass spectrom | [ted:DK:431994-2026](https://ted.europa.eu/en/notice/-/detail/431994-2026) | 456 |
| pb-facility-instrument-heavy-class | openalex:instrument_seen:057d44bc8488da08 | University of Turku | electron microscope replacement or upgrade | [ted:FI:403943-2026](https://ted.europa.eu/en/notice/-/detail/403943-2026) | 874 |
| pb-facility-instrument-heavy-class | openalex:instrument_seen:15527615dd792d61 | Natural Resources Institute Finland | electron microscope replacement or upgrade | [ted:FI:387725-2026](https://ted.europa.eu/en/notice/-/detail/387725-2026) | 795 |
| pb-facility-instrument-heavy-class | openalex:instrument_seen:62e4d2ad3e7b0b7c | University of Turku | confocal microscope replacement or upgrade | [ted:FI:403943-2026](https://ted.europa.eu/en/notice/-/detail/403943-2026) | 696 |
| pb-facility-instrument-heavy-class | openalex:instrument_seen:d2b55695ef344a5c | Amsterdam UMC | mass spectrometer replacement or upgrade | [ted:NL:403345-2026](https://ted.europa.eu/en/notice/-/detail/403345-2026) | 682 |
| pb-facility-instrument-heavy-class | openalex:instrument_seen:2e005c35de33ae5f | University of Helsinki | confocal microscope replacement or upgrade | [hilma:FI:53426_20260712](https://www.hankintailmoitukset.fi/fi/public/procedure/35257/enotice/53426/) | 411 |
| pb-grant-names-electron-microscopy | cordis:101151994:NL-111590197 | STICHTING NEDERLANDSE WETENSCHAPPELIJK ONDERZOEK INSTITUTEN | transmission electron microscope, cryo-electron microscope or scanning | [ted:NL:465442-2026](https://ted.europa.eu/en/notice/-/detail/465442-2026) | 839 |
| pb-grant-names-electron-microscopy | cordis:101227450:SE-2021002932 | UPPSALA UNIVERSITET | transmission electron microscope, cryo-electron microscope or scanning | [ted:SE:772177-2026](https://ted.europa.eu/en/notice/-/detail/772177-2026) | 491 |
| pb-grant-names-electron-microscopy | cordis:101227450:DK-29979812 | KOBENHAVNS UNIVERSITET | transmission electron microscope, cryo-electron microscope or scanning | [ted:DK:431994-2026](https://ted.europa.eu/en/notice/-/detail/431994-2026) | 357 |
| pb-hospital-ward-works-beds-monitors | constr-cc6d97ce55847bcd | Etelä-Savon hyvinvointialue | hospital beds, patient monitors and bedside medical equipment | [ted:FI:525516-2026](https://ted.europa.eu/en/notice/-/detail/525516-2026) | 684 |
| pb-infra-grant-large-named-instrument | rfi:86344 | Tampereen yliopisto | X-ray microtomography device | [ted:FI:467158-2026](https://ted.europa.eu/en/notice/-/detail/467158-2026) | 229 |
| pb-k11-contract-end | cc:ted:FI:18373-2025 | Varsinais-Suomen hyvinvointialue | Awarded contract ends 2027-02-02: Suomi – Rakennustyöt – T-sairaala li | [ted:FI:386394-2026](https://ted.europa.eu/en/notice/-/detail/386394-2026) | 508 |

## LLM cost (spec 6.3)

- Ledger total: USD 9.9309. Signal producers (ws2, ws3, ws5): USD 1.4983. Factory: USD 1.5534. Detective: USD 6.1587.
- Cost per signal: USD 0.0001 (producer spend / 11,819 signals).
- Cost per hit: USD 0.0335 ((producer + factory spend) / overall hits).
- Cost per factory playbook: USD 0.0398 (factory spend / 39 mined or proposed playbooks).
- Cost per signal by source: cordis USD 0.00067, hf_documents USD 0.00190, minutes USD 0.00108, openalex USD 0.00027, research_fi USD 0.00137.

## How to reproduce

This extended run cannot be reproduced from the repository alone. Its 650 chains, predictions and backtest tables lived in a temporary worktree that was removed, and the engine does not read `playbooks/extended/`. Do NOT run `backcast.backtest.report` or `backcast.factory.loop` in the main repository to reproduce it: they rewrite the frozen `docs/BACKTEST.md`, `ui/public/data/backtest.json` and `playbooks/live/`. To repeat the method, make a separate git worktree with its own copy of `data/tables`, run the detective on a larger sample there, then the factory and the report.

## Known limits

- The dataset covers about one year. 1,903 predictions are pending because their window is still open on the last dataset date (2026-11-26). Pending predictions are not false alarms.
- Hits come from the dataset and from TED API notices of the same buyers (calls, and awards without a call). A false alarm can still be a real tender on a national portal that is neither in the dataset nor on TED.
- A national portal notice in the dataset can also be on TED under another number. These twins are not removed. Two predictions can then hit one tender under two tender ids, so distinct tender counts can be too high. This affects B1 and B2 the same way.
- The TED API universe covers only the buyers of the predictions and signals. The base rate uses the buyers of that universe that have at least one TED notice, so it is a high estimate and the lift a low one.
- A hit needs the ws1 hit matcher verdict 'hit'. Borderline matches are not hits and no LLM adjudicates them in this run.
- Lead time is counted from the earliest signal public date, not from the as-of date of the prediction.
- The base rate needs only a CPV match while a hit also needs a text match, so the lift is a low estimate.
- Cost per hit spreads the extraction cost of each signal source over every signal of that source.
- 45 playbooks were tested on the same test period (multiple testing). With many tries, one playbook can pass the gate by luck. The adjusted chance p-value and the fold check reduce this risk, but they do not remove it.
- TED notices from before eForms (late 2023) have only a CPV label as title. Signals from them carry generic text, so matches based on that text are weak.
- pb-aging-instrument-fleet-replacement (live): 3 of 5 test hits share a product class with the prediction. Its hits come from 5 buyers in 1 country. 2 hit tenders were missed by B1 and B2.
- pb-aging-instrument-fleet-replacement (live): its expected purchase names 5 product classes, so a tender that names any one of them is a text match. Its hits are easier to get than for a playbook that names one class.
- pb-instrument-seen-heavy-in-methods (live): 6 of 20 test hits share a product class with the prediction. Its hits come from 12 buyers in 5 countries. 13 hit tenders were missed by B1 and B2.
- pb-k16-instrument-aging (live): 3 of 10 test hits share a product class with the prediction. Its hits come from 5 buyers in 2 countries. 4 hit tenders were missed by B1 and B2.
- pb-k7-grant-names-instrument (live): 8 of 18 test hits share a product class with the prediction. Its hits come from 14 buyers in 10 countries. 17 hit tenders were missed by B1 and B2.
- pb-m-pin-concrete-equipment-all-buyers (live): 3 of 9 test hits share a product class with the prediction. Its hits come from 6 buyers in 3 countries. 0 hit tenders were missed by B1 and B2.
- pb-m-pin-medical-device-lead-cpv33 (live): 5 of 7 test hits share a product class with the prediction. Its hits come from 7 buyers in 4 countries. 1 hit tenders were missed by B1 and B2.
- pb-m-pin-medical-device-lead-cpv33 (live): its expected purchase names 7 product classes, so a tender that names any one of them is a text match. Its hits are easier to get than for a playbook that names one class.
- pb-m-pin-names-equipment (live): 5 of 15 test hits share a product class with the prediction. Its hits come from 7 buyers in 3 countries. 2 hit tenders were missed by B1 and B2.
- pb-new-method-needs-instrument-class (live): 0 of 7 test hits share a product class with the prediction. Its hits come from 6 buyers in 4 countries. 4 hit tenders were missed by B1 and B2.
