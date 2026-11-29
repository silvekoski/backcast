# Backtest report

Run `bt-20261129-020416`, generated 2026-11-29T02:08:26. Every number below comes from this run. The same numbers are in `ui/public/data/backtest.json` and in the backtest block of each playbook YAML.

## How the backtest works

- Train period: 2025-06-01 to 2026-05-31. Test period: 2026-06-01 to 2026-11-26 (the last dataset date).
- Fold 1: 2026-06-01 to 2026-08-31. Fold 2: 2026-09-01 to 2026-11-26. The gate needs the playbook to work in both folds.
- As-of dates are weekly (7 days). On each date a playbook sees only signals with a public date on or before that date.
- Each signal set fires once, on the first as-of date where it is visible. The window never starts before the as-of date.
- A hit is a dataset tender of the same buyer that the ws1 hit matcher scores as a hit inside the window. Its first call must be inside the evaluated period, so train tenders never count in test numbers. A prediction cannot hit the tender that its own signal came from.
- A false alarm is a closed window with no matching tender. A pending prediction has an open window. Pending is never a false alarm.
- Lead time is the first call date of the tender minus the earliest signal public date. Signals with a low date confidence stay out of lead time numbers.

## Headline

- Scope: live. Test tenders: 5,101. Addressable tenders (CPV and text match a supplier product line): 99.
- Hits: 10 predictions on 6 distinct tenders. False alarms: 4. Pending: 60. Precision: 0.7143.
- Median lead time: 541 days. Share of hits with 365 days or more: 60%. Share under 180 days: 0%.
- Recall on the addressable set: 0.0101. Hits that B1 and B2 missed: 0.

## Backcast against the baselines (test tenders)

| Baseline | Tenders covered | Median lead (days) | 365 days or more | Under 180 days |
|---|---:|---:|---:|---:|
| B0: Call for tenders | 5,101 | 0 | 0% | 100% |
| B1: Prior information notices | 317 | 106 | 22% | 64% |
| B2: Contract clock | 113 | 205 | 29% | 48% |
| Backcast: Backcast playbooks (live) | 6 | 541 | 67% | 0% |

B1 and B2 also run through the same harness as predictions:

| Baseline | Hits | Distinct tenders | False alarms | Pending | Precision | Median lead | Base rate | Lift |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| B1_prior_info | 130 | 110 | 91 | 1,119 | 0.5882 | 104.5 | 0.1417 | 4.15 |
| B2_cancellation | 31 | 26 | 51 | 78 | 0.378 | 42 | 0.0766 | 4.93 |
| B2_contract_end | 63 | 55 | 96 | 1,181 | 0.3962 | 140 | 0.1148 | 3.45 |

## Playbooks on the test period

| Playbook | Origin | Status | Hits | Distinct tenders | Strict hits | False alarms | Pending | Precision | Median lead | 365+ | <180 | Buyers | Countries | Missed by B1/B2 | Cost per hit (USD) | Base rate | Lift | Gate |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| pb-m-pin-names-equipment v1 | mined | live | 10 | 6 | 4 | 4 | 60 | 0.7143 | 541 | 60% | 0% | 4 | 1 | 0 | 0 | 0.2124 | 3.36 | pass |
| pb-aging-heavy-instrument-repeated-use v1 | proposed | candidate | 0 | 0 | 0 | 0 | 2 | n/a | n/a | n/a | n/a | 0 | 0 | 0 | n/a | n/a | n/a | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd |
| pb-cancelled-instrument-retender v1 | proposed | candidate | 0 | 0 | 0 | 0 | 2 | n/a | n/a | n/a | n/a | 0 | 0 | 0 | n/a | n/a | n/a | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd |
| pb-construction-project-fitout-equipment v1 | mined | candidate | 0 | 0 | 0 | 15 | 77 | 0 | n/a | n/a | n/a | 0 | 0 | 0 | n/a | 0.234 | 0 | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd |
| pb-contract-end-single-bid-instrument v1 | proposed | candidate | 0 | 0 | 0 | 2 | 12 | 0 | n/a | n/a | n/a | 0 | 0 | 0 | n/a | 0.0878 | 0 | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd |
| pb-erc-project-names-instrument v1 | proposed | candidate | 0 | 0 | 0 | 2 | 7 | 0 | n/a | n/a | n/a | 0 | 0 | 0 | n/a | 0.2212 | 0 | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd |
| pb-facility-instrument-heavy-class v1 | proposed | candidate | 2 | 2 | 1 | 5 | 40 | 0.2857 | 603 | 100% | 0% | 2 | 1 | 1 | 0.3744 | 0.2653 | 1.08 | fail: min_hits, min_buyers, stable_two_folds |
| pb-infra-grant-large-named-instrument v1 | proposed | candidate | 0 | 0 | 0 | 0 | 12 | n/a | n/a | n/a | n/a | 0 | 0 | 0 | n/a | n/a | n/a | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd |
| pb-k11-contract-end v1 | human | candidate | 38 | 34 | 2 | 76 | 1187 | 0.3333 | 140 | 10% | 68% | 28 | 14 | 17 | 0 | 0.1407 | 2.37 | fail: min_median_lead_days |
| pb-k16-instrument-aging v1 | human | candidate | 4 | 2 | 2 | 10 | 41 | 0.2857 | 386 | 50% | 0% | 2 | 1 | 0 | 0.0133 | 0.1631 | 1.75 | fail: min_hits, min_buyers, stable_two_folds |
| pb-k2-contract-termination v1 | human | candidate | 0 | 0 | 0 | 0 | 0 | n/a | n/a | n/a | n/a | 0 | 0 | 0 | n/a | n/a | n/a | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd |
| pb-k3-construction-fitout v1 | human | candidate | 0 | 0 | 0 | 11 | 80 | 0 | n/a | n/a | n/a | 0 | 0 | 0 | n/a | 0.2112 | 0 | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd |
| pb-k3-fitout-left-to-user v1 | human | candidate | 0 | 0 | 0 | 0 | 14 | n/a | n/a | n/a | n/a | 0 | 0 | 0 | n/a | n/a | n/a | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd |
| pb-k7-grant-names-instrument v1 | human | candidate | 4 | 4 | 1 | 13 | 91 | 0.2353 | 569.5 | 100% | 0% | 3 | 2 | 3 | 0.1078 | 0.1751 | 1.34 | fail: min_hits |
| pb-m-hospital-pin-medical-device v1 | mined | candidate | 3 | 3 | 1 | 5 | 48 | 0.375 | 228 | 0% | 33% | 2 | 2 | 0 | 0 | 0.2488 | 1.51 | fail: min_hits, min_buyers, beats_baselines |
| pb-minutes-investment-medical-equipment v1 | proposed | candidate | 0 | 0 | 0 | 0 | 0 | n/a | n/a | n/a | n/a | 0 | 0 | 0 | n/a | n/a | n/a | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd |
| pb-minutes-purchase-decision-equipment v1 | proposed | candidate | 0 | 0 | 0 | 0 | 0 | n/a | n/a | n/a | n/a | 0 | 0 | 0 | n/a | n/a | n/a | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd |
| pb-new-method-heavy-instrument-class v1 | proposed | candidate | 0 | 0 | 0 | 0 | 1 | n/a | n/a | n/a | n/a | 0 | 0 | 0 | n/a | n/a | n/a | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd |
| pb-new-method-needs-instrument-class v1 | proposed | candidate | 2 | 2 | 0 | 5 | 22 | 0.2857 | 680 | 100% | 0% | 2 | 2 | 2 | 0.0326 | 0.2736 | 1.04 | fail: min_hits, min_buyers |
| pb-pin-imaging-radiotherapy-hospital v1 | proposed | candidate | 0 | 0 | 0 | 0 | 0 | n/a | n/a | n/a | n/a | 0 | 0 | 0 | n/a | n/a | n/a | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd |
| pb-single-bid-instrument-followon v1 | proposed | candidate | 0 | 0 | 0 | 3 | 59 | 0 | n/a | n/a | n/a | 0 | 0 | 0 | n/a | 0.1667 | 0 | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd |

A strict hit shares a product class with the prediction. The other hits match on buyer, CPV and words.
Base rate: the share of buyers of the same type and country that tender the same CPV class in a window of the same length. Lift = precision / base rate. A lift near 1 means the playbook is no better than chance.

## Train period and folds

| Playbook | Train hits | Train false alarms | Train precision | Fold 1 hits | Fold 1 precision | Fold 2 hits | Fold 2 precision |
|---|---:|---:|---:|---:|---:|---:|---:|
| pb-aging-heavy-instrument-repeated-use | 0 | 0 | n/a | 0 | n/a | 0 | n/a |
| pb-cancelled-instrument-retender | 0 | 1 | 0 | 0 | n/a | 0 | n/a |
| pb-construction-project-fitout-equipment | 2 | 16 | 0.1111 | 0 | 0 | 0 | 0 |
| pb-contract-end-single-bid-instrument | 0 | 0 | n/a | 0 | 0 | 0 | 0 |
| pb-erc-project-names-instrument | 0 | 1 | 0 | 0 | 0 | 0 | n/a |
| pb-facility-instrument-heavy-class | 0 | 16 | 0 | 2 | 0.4 | 0 | 0 |
| pb-infra-grant-large-named-instrument | 1 | 7 | 0.125 | 0 | n/a | 0 | n/a |
| pb-k11-contract-end | 7 | 42 | 0.1429 | 19 | 0.5135 | 22 | 0.2558 |
| pb-k16-instrument-aging | 2 | 18 | 0.1 | 4 | 0.3077 | 0 | 0 |
| pb-k2-contract-termination | 0 | 2 | 0 | 0 | n/a | 0 | n/a |
| pb-k3-construction-fitout | 1 | 8 | 0.1111 | 0 | 0 | 0 | 0 |
| pb-k3-fitout-left-to-user | 0 | 0 | n/a | 0 | n/a | 0 | n/a |
| pb-k7-grant-names-instrument | 3 | 46 | 0.0612 | 3 | 0.2308 | 1 | 0.2 |
| pb-m-hospital-pin-medical-device | 3 | 9 | 0.25 | 2 | 0.4 | 2 | 0.4 |
| pb-m-pin-names-equipment | 10 | 7 | 0.5882 | 10 | 0.8333 | 3 | 0.4286 |
| pb-minutes-investment-medical-equipment | 0 | 0 | n/a | 0 | n/a | 0 | n/a |
| pb-minutes-purchase-decision-equipment | 0 | 0 | n/a | 0 | n/a | 0 | n/a |
| pb-new-method-heavy-instrument-class | 0 | 0 | n/a | 0 | n/a | 0 | n/a |
| pb-new-method-needs-instrument-class | 1 | 13 | 0.0714 | 1 | 0.25 | 1 | 0.2 |
| pb-pin-imaging-radiotherapy-hospital | 0 | 0 | n/a | 0 | n/a | 0 | n/a |
| pb-single-bid-instrument-followon | 0 | 1 | 0 | 0 | 0 | 0 | 0 |

## Gate checks (every number)

Gate from `config.yaml`: at least 5 distinct tenders hit, at least 3 buyers, precision at least 0.1, median lead at least 180 days, at least 2 hits that B1 and B2 missed or a median lead 90 days longer than the stronger baseline (205 days), stable on both folds, and cost per hit at most USD 0.5. The thresholds were not changed for any playbook.

- **pb-aging-heavy-instrument-repeated-use**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (null vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 205.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": null}, "fold2": {"hits": 0, "precision": null}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5)
- **pb-cancelled-instrument-retender**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (null vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 205.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": null}, "fold2": {"hits": 0, "precision": null}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5)
- **pb-construction-project-fitout-equipment**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (0.0 vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 205.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": 0.0}, "fold2": {"hits": 0, "precision": 0.0}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5)
- **pb-contract-end-single-bid-instrument**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (0.0 vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 205.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": 0.0}, "fold2": {"hits": 0, "precision": 0.0}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5)
- **pb-erc-project-names-instrument**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (0.0 vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 205.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": 0.0}, "fold2": {"hits": 0, "precision": null}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5)
- **pb-facility-instrument-heavy-class**: min_hits FAIL (2 vs 5); min_buyers FAIL (2 vs 3); min_precision ok (0.2857 vs 0.1); min_median_lead_days ok (603.0 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 1, "median_lead_advantage_days": 398.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 205.0}); stable_two_folds FAIL ({"fold1": {"hits": 2, "precision": 0.4}, "fold2": {"hits": 0, "precision": 0.0}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.374351 vs 0.5)
- **pb-infra-grant-large-named-instrument**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (null vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 205.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": null}, "fold2": {"hits": 0, "precision": null}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5)
- **pb-k11-contract-end**: min_hits ok (34 vs 5); min_buyers ok (28 vs 3); min_precision ok (0.3333 vs 0.1); min_median_lead_days FAIL (140.0 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 17, "median_lead_advantage_days": -65.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 205.0}); stable_two_folds ok ({"fold1": {"hits": 19, "precision": 0.5135}, "fold2": {"hits": 22, "precision": 0.2558}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.0 vs 0.5)
- **pb-k16-instrument-aging**: min_hits FAIL (2 vs 5); min_buyers FAIL (2 vs 3); min_precision ok (0.2857 vs 0.1); min_median_lead_days ok (386.0 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": 181.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 205.0}); stable_two_folds FAIL ({"fold1": {"hits": 4, "precision": 0.3077}, "fold2": {"hits": 0, "precision": 0.0}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.013317 vs 0.5)
- **pb-k2-contract-termination**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (null vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 205.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": null}, "fold2": {"hits": 0, "precision": null}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5)
- **pb-k3-construction-fitout**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (0.0 vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 205.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": 0.0}, "fold2": {"hits": 0, "precision": 0.0}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5)
- **pb-k3-fitout-left-to-user**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (null vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 205.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": null}, "fold2": {"hits": 0, "precision": null}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5)
- **pb-k7-grant-names-instrument**: min_hits FAIL (4 vs 5); min_buyers ok (3 vs 3); min_precision ok (0.2353 vs 0.1); min_median_lead_days ok (569.5 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 3, "median_lead_advantage_days": 364.5} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 205.0}); stable_two_folds ok ({"fold1": {"hits": 3, "precision": 0.2308}, "fold2": {"hits": 1, "precision": 0.2}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.107763 vs 0.5)
- **pb-m-hospital-pin-medical-device**: min_hits FAIL (3 vs 5); min_buyers FAIL (2 vs 3); min_precision ok (0.375 vs 0.1); min_median_lead_days ok (228.0 vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": 23.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 205.0}); stable_two_folds ok ({"fold1": {"hits": 2, "precision": 0.4}, "fold2": {"hits": 2, "precision": 0.4}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.0 vs 0.5)
- **pb-m-pin-names-equipment**: min_hits ok (6 vs 5); min_buyers ok (4 vs 3); min_precision ok (0.7143 vs 0.1); min_median_lead_days ok (541.0 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": 336.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 205.0}); stable_two_folds ok ({"fold1": {"hits": 10, "precision": 0.8333}, "fold2": {"hits": 3, "precision": 0.4286}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.0 vs 0.5)
- **pb-minutes-investment-medical-equipment**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (null vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 205.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": null}, "fold2": {"hits": 0, "precision": null}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5)
- **pb-minutes-purchase-decision-equipment**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (null vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 205.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": null}, "fold2": {"hits": 0, "precision": null}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5)
- **pb-new-method-heavy-instrument-class**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (null vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 205.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": null}, "fold2": {"hits": 0, "precision": null}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5)
- **pb-new-method-needs-instrument-class**: min_hits FAIL (2 vs 5); min_buyers FAIL (2 vs 3); min_precision ok (0.2857 vs 0.1); min_median_lead_days ok (680.0 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 2, "median_lead_advantage_days": 475.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 205.0}); stable_two_folds ok ({"fold1": {"hits": 1, "precision": 0.25}, "fold2": {"hits": 1, "precision": 0.2}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.032552 vs 0.5)
- **pb-pin-imaging-radiotherapy-hospital**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (null vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 205.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": null}, "fold2": {"hits": 0, "precision": null}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5)
- **pb-single-bid-instrument-followon**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (0.0 vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 205.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": 0.0}, "fold2": {"hits": 0, "precision": 0.0}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5)

## By field (CPV division of the prediction)

| Slice | Hits | False alarms | Pending | Precision | Median lead | Buyers |
|---|---:|---:|---:|---:|---:|---:|
| medical equipment (CPV 33) | 4 | 1 | 27 | 0.8 | 429.5 | 1 |
| lab and precision instruments (CPV 38) | 6 | 3 | 26 | 0.6667 | 827.5 | 3 |
| CPV 42 | 0 | 0 | 1 | n/a | n/a | 0 |
| CPV 44 | 0 | 0 | 2 | n/a | n/a | 0 |
| construction works (CPV 45) | 0 | 0 | 1 | n/a | n/a | 0 |
| CPV 48 | 0 | 0 | 1 | n/a | n/a | 0 |
| CPV 50 | 0 | 0 | 2 | n/a | n/a | 0 |

## By signal family

| Slice | Hits | False alarms | Pending | Precision | Median lead | Buyers |
|---|---:|---:|---:|---:|---:|---:|
| contract_clock | 10 | 4 | 60 | 0.7143 | 541 | 4 |

## By supplier (prediction matches a product line)

| Slice | Hits | False alarms | Pending | Precision | Median lead | Buyers |
|---|---:|---:|---:|---:|---:|---:|
| sup-instruments | 1 | 2 | 5 | 0.3333 | 247 | 1 |
| sup-medtech | 0 | 0 | 12 | n/a | n/a | 0 |

## By country

| Slice | Hits | False alarms | Pending | Precision | Median lead | Buyers |
|---|---:|---:|---:|---:|---:|---:|
| AT | 0 | 0 | 3 | n/a | n/a | 0 |
| BE | 0 | 0 | 1 | n/a | n/a | 0 |
| DE | 0 | 0 | 4 | n/a | n/a | 0 |
| DK | 0 | 0 | 5 | n/a | n/a | 0 |
| EE | 0 | 0 | 2 | n/a | n/a | 0 |
| ES | 0 | 0 | 2 | n/a | n/a | 0 |
| FI | 10 | 4 | 24 | 0.7143 | 541 | 4 |
| HU | 0 | 0 | 1 | n/a | n/a | 0 |
| IE | 0 | 0 | 2 | n/a | n/a | 0 |
| IS | 0 | 0 | 1 | n/a | n/a | 0 |
| IT | 0 | 0 | 1 | n/a | n/a | 0 |
| LV | 0 | 0 | 1 | n/a | n/a | 0 |
| NL | 0 | 0 | 4 | n/a | n/a | 0 |
| NO | 0 | 0 | 3 | n/a | n/a | 0 |
| PL | 0 | 0 | 2 | n/a | n/a | 0 |
| SE | 0 | 0 | 3 | n/a | n/a | 0 |
| SI | 0 | 0 | 1 | n/a | n/a | 0 |

## Pending predictions

1,755 predictions (playbooks, test period) are pending. The dataset ends on 2026-11-26, so their window is still open. 1,100 of them have a window that opens after the data end. Window end by quarter: 2026-Q4 51, 2027-Q1 125, 2027-Q2 152, 2027-Q3 183, 2027-Q4 297, 2028-Q1 134, 2028-Q2 109, 2028-Q3 119, 2028-Q4 108, 2029-Q1 53, 2029-Q2 80, 2029-Q3 60, 2029-Q4 84, 2030-Q1 22, 2030-Q2 39, 2030-Q3 29, 2030-Q4 27, 2031-Q1 10, 2031-Q2 9, 2031-Q3 8, 2031-Q4 7, 2032-Q1 5, 2032-Q3 1, 2032-Q4 4, 2033-Q1 1, 2033-Q2 3, 2033-Q3 2, 2033-Q4 2, 2034-Q1 2, 2034-Q2 1, 2034-Q3 2, 2034-Q4 2, 2035-Q2 1, 2035-Q3 1, 2035-Q4 4, 2036-Q1 3, 2036-Q2 1, 2036-Q3 4, 2036-Q4 2, 2037-Q1 3, 2037-Q4 1, 2040-Q2 1, 2040-Q3 1, 2048-Q2 1, 3036-Q3 1.

## TED checks (reported apart)

The dataset is a sample. For false alarms, the harness asks the TED API for the same buyer, CPV division and window. A TED hit needs a real notice URL. TED hits never change the outcome above.

| Playbook | TED queries | False alarms with a TED hit | Local TED history matches |
|---|---:|---:|---:|
| pb-aging-heavy-instrument-repeated-use | 0 | 0 | 0 |
| pb-cancelled-instrument-retender | 0 | 0 | 0 |
| pb-construction-project-fitout-equipment | 15 | 2 | 0 |
| pb-contract-end-single-bid-instrument | 2 | 0 | 0 |
| pb-erc-project-names-instrument | 2 | 1 | 0 |
| pb-facility-instrument-heavy-class | 5 | 0 | 0 |
| pb-infra-grant-large-named-instrument | 0 | 0 | 0 |
| pb-k11-contract-end | 30 | 5 | 0 |
| pb-k16-instrument-aging | 10 | 0 | 0 |
| pb-k2-contract-termination | 0 | 0 | 0 |
| pb-k3-construction-fitout | 11 | 0 | 0 |
| pb-k3-fitout-left-to-user | 0 | 0 | 0 |
| pb-k7-grant-names-instrument | 13 | 2 | 0 |
| pb-m-hospital-pin-medical-device | 5 | 3 | 0 |
| pb-m-pin-names-equipment | 4 | 0 | 0 |
| pb-minutes-investment-medical-equipment | 0 | 0 | 0 |
| pb-minutes-purchase-decision-equipment | 0 | 0 | 0 |
| pb-new-method-heavy-instrument-class | 0 | 0 | 0 |
| pb-new-method-needs-instrument-class | 5 | 1 | 0 |
| pb-pin-imaging-radiotherapy-hospital | 0 | 0 | 0 |
| pb-single-bid-instrument-followon | 3 | 0 | 0 |

## Example hits

| Playbook | Signal | Buyer | Expected purchase | Tender | Lead (days) |
|---|---|---|---|---|---:|
| pb-facility-instrument-heavy-class | openalex:instrument_seen:15527615dd792d61 | Natural Resources Institute Finland | electron microscope replacement or upgrade | [ted:FI:387725-2026](https://ted.europa.eu/en/notice/-/detail/387725-2026) | 795 |
| pb-facility-instrument-heavy-class | openalex:instrument_seen:2e005c35de33ae5f | University of Helsinki | confocal microscope replacement or upgrade | [hilma:FI:53426_20260712](https://www.hankintailmoitukset.fi/fi/public/procedure/35257/enotice/53426/) | 411 |
| pb-k11-contract-end | cc:ted:FI:210538-2025 | Etelä-Pohjanmaan hyvinvointialue | Awarded contract ends 2026-10-16: Suomi – Ultraäänikuvauslaitteet – Ul | [hilma:FI:53439_20260710](https://www.hankintailmoitukset.fi/fi/public/procedure/35269/enotice/53439/) | 464 |
| pb-k11-contract-end | cc:ted:FI:284617-2025 | HUS-yhtymä | Awarded contract ends 2027-04-30: Suomi – Laboratoriolaitteet, optiset | [ted:FI:386485-2026](https://ted.europa.eu/en/notice/-/detail/386485-2026) | 399 |
| pb-k11-contract-end | cc:ted:FI:356262-2025 | HUS-yhtymä | Awarded contract ends 2027-05-13: Suomi – Lääketieteelliset laitteet – | [ted:FI:443351-2026](https://ted.europa.eu/en/notice/-/detail/443351-2026) | 391 |
| pb-k11-contract-end | cc:ted:FI:391708-2025 | University of Helsinki | Awarded contract ends 2027-06-04: Suomi – Laboratoriolaitteet, optiset | [ted:FI:483364-2026](https://ted.europa.eu/en/notice/-/detail/483364-2026) | 390 |
| pb-k11-contract-end | cc:ted:NO:834970-2025 | Statens vegvesen | Awarded contract ends 2027-11-14: Norway – Legal services – Framework  | [ted:NO:803266-2026](https://ted.europa.eu/en/notice/-/detail/803266-2026) | 336 |
| pb-k16-instrument-aging | openalex:instrument_aging:643d653ea800327e | University of Helsinki | confocal microscope | [hilma:FI:53426_20260712](https://www.hankintailmoitukset.fi/fi/public/procedure/35257/enotice/53426/) | 586 |
| pb-k16-instrument-aging | openalex:instrument_aging:492a816568bf3168 | University of Helsinki | light microscope | [hilma:FI:53426_20260712](https://www.hankintailmoitukset.fi/fi/public/procedure/35257/enotice/53426/) | 411 |
| pb-k16-instrument-aging | openalex:instrument_aging:9838e61a891872e0 | University of Tampere | light microscope | [hilma:FI:51688_20260616](https://www.hankintailmoitukset.fi/fi/public/procedure/34271/enotice/51688/) | 361 |
| pb-k16-instrument-aging | openalex:instrument_aging:c327dbc62238f618 | University of Tampere | confocal microscope | [hilma:FI:51688_20260616](https://www.hankintailmoitukset.fi/fi/public/procedure/34271/enotice/51688/) | 361 |
| pb-k7-grant-names-instrument | rfi:79784 | Teknologian tutkimuskeskus VTT Oy | cleanroom nanofabrication technologies, low temperature measurement fa | [hilma:FI:50621_20260603](https://www.hankintailmoitukset.fi/fi/public/procedure/33639/enotice/50621/) | 898 |
| pb-k7-grant-names-instrument | cordis:101168195:FI-26473754 | TEKNOLOGIAN TUTKIMUSKESKUS VTT OY | Raman/SERS spectrometer, infrared (IR) spectrometer, hyperspectral ima | [hilma:FI:53017_20260703](https://www.hankintailmoitukset.fi/fi/public/procedure/35012/enotice/53017/) | 701 |
| pb-k7-grant-names-instrument | cordis:101226887:SE-2021003211 | LUNDS UNIVERSITET | ultrafast spectroscopy setup, chiro-optical spectroscopy system, mass  | [ted:SE:631715-2026](https://ted.europa.eu/en/notice/-/detail/631715-2026) | 438 |
| pb-k7-grant-names-instrument | cordis:101227450:SE-2021002932 | UPPSALA UNIVERSITET | 1.2 GHz NMR spectrometer, single-particle cryo-EM facility, supercompu | [eavrop:SE:73408](https://www.e-avrop.com/uppsalauniv/e-Upphandling/Announcement.aspx?id=73408) | 421 |
| pb-m-hospital-pin-medical-device | cc:ted:FI:430128-2025 | HUS-yhtymä | Prior information notice: Suomi – Lääketieteelliset laitteet, farmaseu | [ted:FI:443351-2026](https://ted.europa.eu/en/notice/-/detail/443351-2026) | 361 |
| pb-m-hospital-pin-medical-device | cc:ted:FI:722067-2025 | HUS-yhtymä | Prior information notice: Suomi – Lääketieteelliset laitteet, farmaseu | [ted:FI:412011-2026](https://ted.europa.eu/en/notice/-/detail/412011-2026) | 228 |
| pb-m-hospital-pin-medical-device | cc:ted:ES:390836-2026 | SERVEI CATALÀ DE LA SALUT | Prior information notice: España – Equipamiento médico – SCS-2027-2: S | [placsp:ES:20597867](https://contractaciopublica.cat/ca/detall-publicacio/bf9b3b01-ba88-4752-a430-03b15401d2bf/300912849) | 114 |
| pb-new-method-needs-instrument-class | openalex:new_method:0d200cf8699d57ba | Oslo University Hospital | sequencer for a new method | [ted:NO:784373-2026](https://ted.europa.eu/en/notice/-/detail/784373-2026) | 723 |
| pb-new-method-needs-instrument-class | openalex:new_method:46898189fbdc0809 | Technical University of Denmark | spectrometer for a new method | [ted:DK:469394-2026](https://ted.europa.eu/en/notice/-/detail/469394-2026) | 637 |
| pb-m-pin-names-equipment | cc:ted:FI:599590-2023 | Aalto University Foundation sr | Prior information notice: Suomi – Laboratoriolaitteet, optiset ja tark | [ted:FI:563577-2026](https://ted.europa.eu/en/notice/-/detail/563577-2026) | 1045 |
| pb-m-pin-names-equipment | cc:ted:FI:589852-2023 | University of Helsinki | Prior information notice: Suomi – Laboratoriolaitteet, optiset ja tark | [ted:FI:483364-2026](https://ted.europa.eu/en/notice/-/detail/483364-2026) | 1017 |
| pb-m-pin-names-equipment | cc:ted:FI:762562-2023 | University of Helsinki | Prior information notice: Suomi – Laboratoriolaitteet, optiset ja tark | [ted:FI:483364-2026](https://ted.europa.eu/en/notice/-/detail/483364-2026) | 940 |
| pb-m-pin-names-equipment | cc:ted:FI:520055-2024 | Aalto University Foundation sr | Prior information notice: Suomi – Laboratoriolaitteet, optiset ja tark | [ted:FI:563577-2026](https://ted.europa.eu/en/notice/-/detail/563577-2026) | 715 |
| pb-m-pin-names-equipment | cc:ted:FI:712803-2024 | HUS-yhtymä | Prior information notice: Suomi – Endoskopia- ja tähystyskirurgialaitt | [ted:FI:443351-2026](https://ted.europa.eu/en/notice/-/detail/443351-2026) | 584 |

## LLM cost (spec 6.3)

- Ledger total: USD 3.4261. Signal producers (ws2, ws3, ws5): USD 1.4914. Factory: USD 0.5304. Detective: USD 1.2882.
- Cost per signal: USD 0.0001 (producer spend / 11,866 signals).
- Cost per hit: USD 0.2022 ((producer + factory spend) / overall hits).
- Cost per factory playbook: USD 0.0354 (factory spend / 15 mined or proposed playbooks).
- Cost per signal by source: cordis USD 0.00067, hf_documents USD 0.00190, minutes USD 0.00108, openalex USD 0.00027, research_fi USD 0.00136.

## How to reproduce

```
uv run python -m backcast.backtest.report          # backtest every live and candidate playbook
uv run python -m backcast.factory.loop --dry-run   # factory counts and cost estimate
uv run python -m backcast.factory.loop             # mine, propose, compile, backtest, gate, write
uv run pytest -q engine/tests/test_ws4_*.py
```

## Known limits

- The dataset covers about one year. 1,755 predictions are pending because their window is still open on the last dataset date (2026-11-26). Pending predictions are not false alarms.
- The dataset is a sample of all tenders. A false alarm can be a real tender that the sample does not hold. TED API checks are reported apart and never change an outcome.
- A hit needs the ws1 hit matcher verdict 'hit'. Borderline matches are not hits and no LLM adjudicates them in this run.
- Lead time is counted from the earliest signal public date, not from the as-of date of the prediction.
- The base rate needs only a CPV match while a hit also needs a text match, so the lift is a low estimate.
- Cost per hit spreads the extraction cost of each signal source over every signal of that source.
- 21 playbooks were checked against the test gate in this run. Testing many candidates on one test period raises the chance that one passes by luck. The fold check and the lift reduce this risk, but they do not remove it.
- TED notices from before eForms (late 2023) have only a CPV label as title. Signals from them carry generic text, so matches based on that text are weak.
- pb-m-pin-names-equipment (live): 4 of 10 test hits share a product class with the prediction. Its hits come from 4 buyers in 1 country. 0 hit tenders were missed by B1 and B2.
