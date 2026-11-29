# Backtest report

Run `bt-20261129-050905`, generated 2026-11-29T05:16:47. Every number below comes from this run. The same numbers are in `ui/public/data/backtest.json` and in the backtest block of each playbook YAML.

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

- Scope: live (pb-aging-instrument-fleet-replacement v4, origin proposed, pb-k16-instrument-aging v4, origin human, pb-k7-grant-names-instrument v4, origin human, pb-m-pin-names-equipment v6, origin mined, pb-new-method-needs-instrument-class v4, origin proposed). Test tenders: 37,303 (dataset 5,101, the rest TED API notices of the same buyers). Addressable dataset tenders (CPV and text match a supplier product line): 99.
- Hits: 55 predictions on 42 distinct tenders (dataset 21 hits on 14 tenders, TED API 34 hits on 28 tenders). False alarms: 28. Pending: 156. Precision: 0.6627.
- Median lead time: 471 days. Share of hits with 365 days or more: 67%. Share under 180 days: 14%.
- Recall on the addressable set: 0.0202. Hits that B1 and B2 missed: 27.

## Backcast against the baselines (test tenders)

| Baseline | Tenders covered | Median lead (days) | 365 days or more | Under 180 days |
|---|---:|---:|---:|---:|
| B0: Call for tenders | 37,303 | 0 | 0% | 100% |
| B1: Prior information notices | 1,572 | 152 | 22% | 56% |
| B2: Contract clock | 998 | 166 | 14% | 56% |
| Backcast: Backcast playbooks (live) | 42 | 504.5 | 74% | 17% |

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
| pb-aging-instrument-fleet-replacement v4 | proposed | live | 5 | 3 / 2 | 5 | 3 | 1 | 6 | 0.8333 | 498 | 60% | 0% | 5 | 1 | 2 | 0.0107 | 0.1951 | 4.27 | 0.0014 | pass |
| pb-k16-instrument-aging v4 | human | live | 10 | 4 / 6 | 8 | 3 | 10 | 35 | 0.5 | 390 | 60% | 20% | 5 | 2 | 4 | 0.0053 | 0.2227 | 2.25 | 0.0059 | pass |
| pb-k7-grant-names-instrument v4 | human | live | 18 | 4 / 14 | 18 | 8 | 12 | 78 | 0.6 | 435.5 | 61% | 28% | 14 | 10 | 17 | 0.0241 | 0.4601 | 1.3 | 0.088 | pass |
| pb-m-pin-names-equipment v6 | mined | live | 15 | 8 / 7 | 12 | 5 | 0 | 20 | 1 | 558 | 80% | 7% | 7 | 3 | 2 | 0 | 0.6004 | 1.67 | 0.00047 | pass |
| pb-new-method-needs-instrument-class v4 | proposed | live | 7 | 2 / 5 | 6 | 0 | 5 | 17 | 0.5833 | 471 | 71% | 0% | 6 | 4 | 4 | 0.0093 | 0.4048 | 1.44 | 0.17 | pass |
| pb-aging-heavy-instrument-repeated-use v1 | proposed | candidate | 0 | 0 / 0 | 0 | 0 | 0 | 2 | n/a | n/a | n/a | n/a | 0 | 0 | 0 | n/a | n/a | n/a | n/a | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd, min_lift_over_base_rate |
| pb-cancelled-instrument-retender v1 | proposed | candidate | 0 | 0 / 0 | 0 | 0 | 0 | 2 | n/a | n/a | n/a | n/a | 0 | 0 | 0 | n/a | n/a | n/a | n/a | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd, min_lift_over_base_rate |
| pb-construction-project-fitout-equipment v1 | mined | candidate | 4 | 0 / 4 | 4 | 1 | 13 | 72 | 0.2353 | 591.5 | 75% | 25% | 4 | 3 | 2 | 0 | 0.5118 | 0.46 | 1 | fail: min_hits, min_lift_over_base_rate |
| pb-contract-end-instrument-maintenance v1 | proposed | candidate | 0 | 0 / 0 | 0 | 0 | 0 | 10 | n/a | n/a | n/a | n/a | 0 | 0 | 0 | n/a | n/a | n/a | n/a | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd, min_lift_over_base_rate |
| pb-contract-end-single-bid-instrument v1 | proposed | candidate | 1 | 0 / 1 | 1 | 1 | 2 | 13 | 0.3333 | 53 | 0% | 100% | 1 | 1 | 0 | 0 | 0.6537 | 0.51 | 0.96 | fail: min_hits, min_buyers, min_median_lead_days, beats_baselines, stable_two_folds, min_lift_over_base_rate |
| pb-erc-project-names-instrument v1 | proposed | candidate | 1 | 0 / 1 | 1 | 0 | 2 | 6 | 0.3333 | 778 | 100% | 0% | 1 | 1 | 0 | 0.1839 | 0.3746 | 0.89 | 0.76 | fail: min_hits, min_buyers, stable_two_folds, min_lift_over_base_rate |
| pb-facility-instrument-heavy-class v1 | proposed | candidate | 5 | 2 / 3 | 4 | 1 | 5 | 37 | 0.5 | 696 | 100% | 0% | 4 | 2 | 2 | 0.1497 | 0.3207 | 1.56 | 0.19 | fail: min_hits |
| pb-grant-names-electron-microscopy v1 | proposed | candidate | 3 | 0 / 3 | 3 | 1 | 1 | 5 | 0.75 | 491 | 67% | 0% | 3 | 3 | 3 | 0.1476 | 0.3688 | 2.03 | 0.15 | fail: min_hits |
| pb-hospital-operating-theatre-works-equipment v1 | proposed | candidate | 0 | 0 / 0 | 0 | 0 | 0 | 4 | n/a | n/a | n/a | n/a | 0 | 0 | 0 | n/a | n/a | n/a | n/a | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd, min_lift_over_base_rate |
| pb-infra-grant-large-named-instrument v1 | proposed | candidate | 1 | 0 / 1 | 1 | 1 | 0 | 11 | 1 | 229 | 0% | 0% | 1 | 1 | 1 | 0.2508 | 0.2692 | 3.71 | 0.27 | fail: min_hits, min_buyers, beats_baselines, stable_two_folds |
| pb-k11-contract-end v1 | human | candidate | 88 | 38 / 50 | 82 | 10 | 65 | 1148 | 0.5752 | 129.5 | 11% | 70% | 65 | 17 | 22 | 0 | 0.3061 | 1.88 | 5.3e-12 | fail: min_median_lead_days |
| pb-k2-contract-termination v1 | human | candidate | 0 | 0 / 0 | 0 | 0 | 0 | 0 | n/a | n/a | n/a | n/a | 0 | 0 | 0 | n/a | n/a | n/a | n/a | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd, min_lift_over_base_rate |
| pb-k3-construction-fitout v1 | human | candidate | 5 | 0 / 5 | 4 | 5 | 11 | 72 | 0.3125 | 405 | 60% | 40% | 5 | 4 | 4 | 0 | 0.5358 | 0.58 | 0.98 | fail: min_hits, min_lift_over_base_rate |
| pb-k3-fitout-left-to-user v1 | human | candidate | 2 | 0 / 2 | 2 | 2 | 0 | 12 | 1 | 87 | 0% | 100% | 2 | 2 | 2 | 0.0142 | 0.9225 | 1.08 | 0.85 | fail: min_hits, min_buyers, min_median_lead_days, min_lift_over_base_rate |
| pb-minutes-investment-medical-equipment v1 | proposed | candidate | 0 | 0 / 0 | 0 | 0 | 0 | 0 | n/a | n/a | n/a | n/a | 0 | 0 | 0 | n/a | n/a | n/a | n/a | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd, min_lift_over_base_rate |
| pb-minutes-purchase-decision-equipment v1 | proposed | candidate | 0 | 0 / 0 | 0 | 0 | 0 | 0 | n/a | n/a | n/a | n/a | 0 | 0 | 0 | n/a | n/a | n/a | n/a | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd, min_lift_over_base_rate |
| pb-new-method-heavy-instrument-class v1 | proposed | candidate | 0 | 0 / 0 | 0 | 0 | 0 | 1 | n/a | n/a | n/a | n/a | 0 | 0 | 0 | n/a | n/a | n/a | n/a | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd, min_lift_over_base_rate |
| pb-pin-hospital-reagents-framework v1 | proposed | candidate | 1 | 1 / 0 | 1 | 0 | 0 | 2 | 1 | 467 | 100% | 0% | 1 | 1 | 0 | 0 | 0.0882 | 11.34 | 0.088 | fail: min_hits, min_buyers, stable_two_folds |
| pb-pin-imaging-radiotherapy-hospital v1 | proposed | candidate | 0 | 0 / 0 | 0 | 0 | 0 | 3 | n/a | n/a | n/a | n/a | 0 | 0 | 0 | n/a | n/a | n/a | n/a | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd, min_lift_over_base_rate |
| pb-single-bid-instrument-followon v1 | proposed | candidate | 0 | 0 / 0 | 0 | 0 | 3 | 71 | 0 | n/a | n/a | n/a | 0 | 0 | 0 | n/a | 0.1795 | 0 | n/a | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd, min_lift_over_base_rate |
| pb-university-lecture-hall-av-fitout v1 | proposed | candidate | 0 | 0 / 0 | 0 | 0 | 0 | 1 | n/a | n/a | n/a | n/a | 0 | 0 | 0 | n/a | n/a | n/a | n/a | fail: min_hits, min_buyers, min_precision, min_median_lead_days, beats_baselines, stable_two_folds, max_cost_per_hit_usd, min_lift_over_base_rate |

A strict hit shares a product class with the prediction. The other hits match on buyer, CPV and words.
Base rate: the share of buyers of the same type and country that tender the same CPV class in a window of the same length. Lift = precision / base rate. A lift near 1 means the playbook is no better than chance.
Chance p: the probability of this many hits or more if each resolved prediction hit with the base rate (binomial tail). The base rate needs only a CPV match, so this p-value is cautious (too high).

## Multiple testing

26 playbooks were tested on the same test period (2026-06-01 to 2026-11-26). The gate is a filter over many tries. If each playbook had a small chance to pass by luck, the chance that at least one of the 26 passes by luck is much larger. So a single pass is weaker evidence than it looks.
A Bonferroni check multiplies each chance p-value by 26. A playbook with an adjusted p-value under 0.05 is unlikely to be a lucky pass, even after the many tries.
- pb-aging-instrument-fleet-replacement (proposed, live): chance p 0.0014, adjusted 0.037.
- pb-k16-instrument-aging (human, live): chance p 0.0059, adjusted 0.15.
- pb-k7-grant-names-instrument (human, live): chance p 0.088, adjusted 1.
- pb-m-pin-names-equipment (mined, live): chance p 0.00047, adjusted 0.012.
- pb-new-method-needs-instrument-class (proposed, live): chance p 0.17, adjusted 1.
- The fold check also helps: a lucky pass must repeat in both test folds. The test period is still one period of about six months, and all playbooks share it.

## Train period and folds

| Playbook | Train hits | Train false alarms | Train precision | Fold 1 hits | Fold 1 precision | Fold 2 hits | Fold 2 precision |
|---|---:|---:|---:|---:|---:|---:|---:|
| pb-aging-heavy-instrument-repeated-use | 0 | 0 | n/a | 0 | n/a | 0 | n/a |
| pb-aging-instrument-fleet-replacement | 3 | 3 | 0.5 | 2 | 0.6667 | 3 | 1 |
| pb-cancelled-instrument-retender | 0 | 1 | 0 | 0 | n/a | 0 | n/a |
| pb-construction-project-fitout-equipment | 5 | 15 | 0.25 | 2 | 0.1818 | 3 | 0.3 |
| pb-contract-end-instrument-maintenance | 0 | 1 | 0 | 0 | n/a | 0 | n/a |
| pb-contract-end-single-bid-instrument | 0 | 1 | 0 | 0 | 0 | 1 | 0.5 |
| pb-erc-project-names-instrument | 1 | 1 | 0.5 | 0 | 0 | 1 | 1 |
| pb-facility-instrument-heavy-class | 8 | 14 | 0.3636 | 5 | 0.625 | 1 | 0.3333 |
| pb-grant-names-electron-microscopy | 2 | 1 | 0.6667 | 2 | 1 | 2 | 0.5 |
| pb-hospital-operating-theatre-works-equipment | 0 | 1 | 0 | 0 | n/a | 0 | n/a |
| pb-infra-grant-large-named-instrument | 2 | 6 | 0.25 | 1 | 1 | 0 | n/a |
| pb-k11-contract-end | 27 | 33 | 0.45 | 35 | 0.6731 | 69 | 0.552 |
| pb-k16-instrument-aging | 14 | 11 | 0.56 | 6 | 0.4 | 4 | 0.6667 |
| pb-k2-contract-termination | 1 | 1 | 0.5 | 0 | n/a | 0 | n/a |
| pb-k3-construction-fitout | 12 | 6 | 0.6667 | 3 | 0.4286 | 3 | 0.2727 |
| pb-k3-fitout-left-to-user | 0 | 0 | n/a | 1 | 1 | 1 | 1 |
| pb-k7-grant-names-instrument | 19 | 39 | 0.3276 | 11 | 0.5238 | 11 | 0.7857 |
| pb-m-pin-names-equipment | 16 | 1 | 0.9412 | 13 | 1 | 13 | 1 |
| pb-minutes-investment-medical-equipment | 0 | 0 | n/a | 0 | n/a | 0 | n/a |
| pb-minutes-purchase-decision-equipment | 0 | 0 | n/a | 0 | n/a | 0 | n/a |
| pb-new-method-heavy-instrument-class | 0 | 0 | n/a | 0 | n/a | 0 | n/a |
| pb-new-method-needs-instrument-class | 8 | 10 | 0.4444 | 1 | 0.25 | 6 | 0.6 |
| pb-pin-hospital-reagents-framework | 1 | 0 | 1 | 1 | 1 | 0 | n/a |
| pb-pin-imaging-radiotherapy-hospital | 0 | 0 | n/a | 0 | n/a | 0 | n/a |
| pb-single-bid-instrument-followon | 2 | 0 | 1 | 0 | 0 | 0 | 0 |
| pb-university-lecture-hall-av-fitout | 0 | 0 | n/a | 0 | n/a | 0 | n/a |

## Gate checks (every number)

Gate from `config.yaml`: at least 5 distinct tenders hit, at least 3 buyers, precision at least 0.1, median lead at least 180 days, at least 2 hits that B1 and B2 missed or a median lead 90 days longer than the stronger baseline (166 days), stable on both folds, and cost per hit at most USD 0.5. The thresholds were not changed for any playbook.

- **pb-aging-heavy-instrument-repeated-use**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (null vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": null}, "fold2": {"hits": 0, "precision": null}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5); min_lift_over_base_rate FAIL (null vs 1.2)
- **pb-aging-instrument-fleet-replacement**: min_hits ok (5 vs 5); min_buyers ok (5 vs 3); min_precision ok (0.8333 vs 0.1); min_median_lead_days ok (498.0 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 2, "median_lead_advantage_days": 332.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds ok ({"fold1": {"hits": 2, "precision": 0.6667}, "fold2": {"hits": 3, "precision": 1.0}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.010653 vs 0.5); min_lift_over_base_rate ok (4.27 vs 1.2)
- **pb-cancelled-instrument-retender**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (null vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": null}, "fold2": {"hits": 0, "precision": null}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5); min_lift_over_base_rate FAIL (null vs 1.2)
- **pb-construction-project-fitout-equipment**: min_hits FAIL (4 vs 5); min_buyers ok (4 vs 3); min_precision ok (0.2353 vs 0.1); min_median_lead_days ok (591.5 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 2, "median_lead_advantage_days": 425.5} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds ok ({"fold1": {"hits": 2, "precision": 0.1818}, "fold2": {"hits": 3, "precision": 0.3}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.0 vs 0.5); min_lift_over_base_rate FAIL (0.46 vs 1.2)
- **pb-contract-end-instrument-maintenance**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (null vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": null}, "fold2": {"hits": 0, "precision": null}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5); min_lift_over_base_rate FAIL (null vs 1.2)
- **pb-contract-end-single-bid-instrument**: min_hits FAIL (1 vs 5); min_buyers FAIL (1 vs 3); min_precision ok (0.3333 vs 0.1); min_median_lead_days FAIL (53.0 vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": -113.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": 0.0}, "fold2": {"hits": 1, "precision": 0.5}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.0 vs 0.5); min_lift_over_base_rate FAIL (0.51 vs 1.2)
- **pb-erc-project-names-instrument**: min_hits FAIL (1 vs 5); min_buyers FAIL (1 vs 3); min_precision ok (0.3333 vs 0.1); min_median_lead_days ok (778.0 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": 612.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": 0.0}, "fold2": {"hits": 1, "precision": 1.0}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.183881 vs 0.5); min_lift_over_base_rate FAIL (0.89 vs 1.2)
- **pb-facility-instrument-heavy-class**: min_hits FAIL (4 vs 5); min_buyers ok (4 vs 3); min_precision ok (0.5 vs 0.1); min_median_lead_days ok (696.0 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 2, "median_lead_advantage_days": 530.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds ok ({"fold1": {"hits": 5, "precision": 0.625}, "fold2": {"hits": 1, "precision": 0.3333}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.14974 vs 0.5); min_lift_over_base_rate ok (1.56 vs 1.2)
- **pb-grant-names-electron-microscopy**: min_hits FAIL (3 vs 5); min_buyers ok (3 vs 3); min_precision ok (0.75 vs 0.1); min_median_lead_days ok (491.0 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 3, "median_lead_advantage_days": 325.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds ok ({"fold1": {"hits": 2, "precision": 1.0}, "fold2": {"hits": 2, "precision": 0.5}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.147622 vs 0.5); min_lift_over_base_rate ok (2.03 vs 1.2)
- **pb-hospital-operating-theatre-works-equipment**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (null vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": null}, "fold2": {"hits": 0, "precision": null}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5); min_lift_over_base_rate FAIL (null vs 1.2)
- **pb-infra-grant-large-named-instrument**: min_hits FAIL (1 vs 5); min_buyers FAIL (1 vs 3); min_precision ok (1.0 vs 0.1); min_median_lead_days ok (229.0 vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 1, "median_lead_advantage_days": 63.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds FAIL ({"fold1": {"hits": 1, "precision": 1.0}, "fold2": {"hits": 0, "precision": null}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.250762 vs 0.5); min_lift_over_base_rate ok (3.71 vs 1.2)
- **pb-k11-contract-end**: min_hits ok (82 vs 5); min_buyers ok (65 vs 3); min_precision ok (0.5752 vs 0.1); min_median_lead_days FAIL (129.5 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 22, "median_lead_advantage_days": -36.5} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds ok ({"fold1": {"hits": 35, "precision": 0.6731}, "fold2": {"hits": 69, "precision": 0.552}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.0 vs 0.5); min_lift_over_base_rate ok (1.88 vs 1.2)
- **pb-k16-instrument-aging**: min_hits ok (8 vs 5); min_buyers ok (5 vs 3); min_precision ok (0.5 vs 0.1); min_median_lead_days ok (390.0 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 4, "median_lead_advantage_days": 224.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds ok ({"fold1": {"hits": 6, "precision": 0.4}, "fold2": {"hits": 4, "precision": 0.6667}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.005327 vs 0.5); min_lift_over_base_rate ok (2.25 vs 1.2)
- **pb-k2-contract-termination**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (null vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": null}, "fold2": {"hits": 0, "precision": null}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5); min_lift_over_base_rate FAIL (null vs 1.2)
- **pb-k3-construction-fitout**: min_hits FAIL (4 vs 5); min_buyers ok (5 vs 3); min_precision ok (0.3125 vs 0.1); min_median_lead_days ok (405.0 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 4, "median_lead_advantage_days": 239.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds ok ({"fold1": {"hits": 3, "precision": 0.4286}, "fold2": {"hits": 3, "precision": 0.2727}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.0 vs 0.5); min_lift_over_base_rate FAIL (0.58 vs 1.2)
- **pb-k3-fitout-left-to-user**: min_hits FAIL (2 vs 5); min_buyers FAIL (2 vs 3); min_precision ok (1.0 vs 0.1); min_median_lead_days FAIL (87.0 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 2, "median_lead_advantage_days": -79.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds ok ({"fold1": {"hits": 1, "precision": 1.0}, "fold2": {"hits": 1, "precision": 1.0}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.014238 vs 0.5); min_lift_over_base_rate FAIL (1.08 vs 1.2)
- **pb-k7-grant-names-instrument**: min_hits ok (18 vs 5); min_buyers ok (14 vs 3); min_precision ok (0.6 vs 0.1); min_median_lead_days ok (435.5 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 17, "median_lead_advantage_days": 269.5} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds ok ({"fold1": {"hits": 11, "precision": 0.5238}, "fold2": {"hits": 11, "precision": 0.7857}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.024147 vs 0.5); min_lift_over_base_rate ok (1.3 vs 1.2)
- **pb-m-pin-names-equipment**: min_hits ok (12 vs 5); min_buyers ok (7 vs 3); min_precision ok (1.0 vs 0.1); min_median_lead_days ok (558.0 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 2, "median_lead_advantage_days": 392.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds ok ({"fold1": {"hits": 13, "precision": 1.0}, "fold2": {"hits": 13, "precision": 1.0}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.0 vs 0.5); min_lift_over_base_rate ok (1.67 vs 1.2)
- **pb-minutes-investment-medical-equipment**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (null vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": null}, "fold2": {"hits": 0, "precision": null}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5); min_lift_over_base_rate FAIL (null vs 1.2)
- **pb-minutes-purchase-decision-equipment**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (null vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": null}, "fold2": {"hits": 0, "precision": null}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5); min_lift_over_base_rate FAIL (null vs 1.2)
- **pb-new-method-heavy-instrument-class**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (null vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": null}, "fold2": {"hits": 0, "precision": null}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5); min_lift_over_base_rate FAIL (null vs 1.2)
- **pb-new-method-needs-instrument-class**: min_hits ok (6 vs 5); min_buyers ok (6 vs 3); min_precision ok (0.5833 vs 0.1); min_median_lead_days ok (471.0 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 4, "median_lead_advantage_days": 305.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds ok ({"fold1": {"hits": 1, "precision": 0.25}, "fold2": {"hits": 6, "precision": 0.6}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.009301 vs 0.5); min_lift_over_base_rate ok (1.44 vs 1.2)
- **pb-pin-hospital-reagents-framework**: min_hits FAIL (1 vs 5); min_buyers FAIL (1 vs 3); min_precision ok (1.0 vs 0.1); min_median_lead_days ok (467.0 vs 180); beats_baselines ok ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": 301.0} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds FAIL ({"fold1": {"hits": 1, "precision": 1.0}, "fold2": {"hits": 0, "precision": null}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd ok (0.0 vs 0.5); min_lift_over_base_rate ok (11.34 vs 1.2)
- **pb-pin-imaging-radiotherapy-hospital**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (null vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": null}, "fold2": {"hits": 0, "precision": null}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5); min_lift_over_base_rate FAIL (null vs 1.2)
- **pb-single-bid-instrument-followon**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (0.0 vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": 0.0}, "fold2": {"hits": 0, "precision": 0.0}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5); min_lift_over_base_rate FAIL (0.0 vs 1.2)
- **pb-university-lecture-hall-av-fitout**: min_hits FAIL (0 vs 5); min_buyers FAIL (0 vs 3); min_precision FAIL (null vs 0.1); min_median_lead_days FAIL (null vs 180); beats_baselines FAIL ({"hits_missed_by_baselines": 0, "median_lead_advantage_days": null} vs {"min_beats_baseline_hits": 2, "or_median_lead_advantage_days": 90, "baseline_median_lead_days": 166.0}); stable_two_folds FAIL ({"fold1": {"hits": 0, "precision": null}, "fold2": {"hits": 0, "precision": null}} vs {"min_hits_each_fold": 1, "min_precision_each_fold": 0.1}); max_cost_per_hit_usd FAIL (null vs 0.5); min_lift_over_base_rate FAIL (null vs 1.2)

## By field (CPV division of the prediction)

| Slice | Hits | False alarms | Pending | Precision | Median lead | Buyers |
|---|---:|---:|---:|---:|---:|---:|
| medical equipment (CPV 33) | 14 | 0 | 17 | 1 | 530 | 7 |
| lab and precision instruments (CPV 38) | 40 | 28 | 136 | 0.5882 | 435 | 21 |
| CPV 42 | 0 | 0 | 1 | n/a | n/a | 0 |
| construction works (CPV 45) | 1 | 0 | 1 | 1 | 990 | 1 |
| no CPV | 0 | 0 | 1 | n/a | n/a | 0 |

## By signal family

| Slice | Hits | False alarms | Pending | Precision | Median lead | Buyers |
|---|---:|---:|---:|---:|---:|---:|
| contract_clock | 15 | 0 | 20 | 1 | 558 | 7 |
| papers_grants | 40 | 28 | 136 | 0.5882 | 435 | 21 |

## By supplier (prediction matches a product line)

| Slice | Hits | False alarms | Pending | Precision | Median lead | Buyers |
|---|---:|---:|---:|---:|---:|---:|
| sup-instruments | 20 | 7 | 28 | 0.7407 | 390 | 12 |
| sup-medtech | 2 | 0 | 5 | 1 | 292 | 2 |

## By country

| Slice | Hits | False alarms | Pending | Precision | Median lead | Buyers |
|---|---:|---:|---:|---:|---:|---:|
| AT | 1 | 0 | 1 | 1 | 97 | 1 |
| BE | 1 | 0 | 3 | 1 | 701 | 1 |
| CZ | 2 | 0 | 2 | 1 | 534.5 | 2 |
| DE | 2 | 1 | 6 | 0.6667 | 400 | 1 |
| DK | 3 | 2 | 5 | 0.6 | 357 | 2 |
| EE | 0 | 0 | 2 | n/a | n/a | 0 |
| EL | 0 | 0 | 2 | n/a | n/a | 0 |
| ES | 1 | 1 | 3 | 0.5 | 134 | 1 |
| FI | 35 | 16 | 91 | 0.6863 | 483 | 11 |
| FR | 0 | 0 | 2 | n/a | n/a | 0 |
| HU | 0 | 4 | 4 | 0 | n/a | 0 |
| IE | 0 | 0 | 3 | n/a | n/a | 0 |
| IT | 1 | 0 | 11 | 1 | 511 | 1 |
| LT | 0 | 1 | 1 | 0 | n/a | 0 |
| LV | 0 | 1 | 2 | 0 | n/a | 0 |
| NL | 2 | 1 | 3 | 0.6667 | 676.5 | 2 |
| NO | 3 | 0 | 4 | 1 | 450 | 2 |
| PL | 1 | 1 | 3 | 0.5 | 107 | 1 |
| PT | 0 | 0 | 1 | n/a | n/a | 0 |
| SE | 3 | 0 | 6 | 1 | 421 | 2 |
| SI | 0 | 0 | 1 | n/a | n/a | 0 |

## Pending predictions

1,628 predictions (playbooks, test period) are pending. The dataset ends on 2026-11-26, so their window is still open. 1,072 of them have a window that opens after the data end. Window end by quarter: 2026-Q4 49, 2027-Q1 103, 2027-Q2 124, 2027-Q3 165, 2027-Q4 260, 2028-Q1 133, 2028-Q2 108, 2028-Q3 122, 2028-Q4 105, 2029-Q1 50, 2029-Q2 76, 2029-Q3 60, 2029-Q4 71, 2030-Q1 22, 2030-Q2 39, 2030-Q3 29, 2030-Q4 27, 2031-Q1 10, 2031-Q2 9, 2031-Q3 8, 2031-Q4 7, 2032-Q1 6, 2032-Q3 1, 2032-Q4 4, 2033-Q1 1, 2033-Q2 3, 2033-Q3 2, 2033-Q4 2, 2034-Q1 2, 2034-Q2 1, 2034-Q3 3, 2034-Q4 2, 2035-Q2 1, 2035-Q3 1, 2035-Q4 4, 2036-Q1 3, 2036-Q2 1, 2036-Q3 4, 2036-Q4 2, 2037-Q1 3, 2037-Q4 1, 2040-Q2 1, 2040-Q3 1, 2048-Q2 1, 3036-Q3 1.

## Hits by origin (test period)

Dataset: the tender is in the Hugging Face dataset. TED API: the tender is a TED notice of the same buyer that the dataset does not hold (connectors/ted_universe.py). Every TED API hit has a real notice URL.

| Playbook | Dataset hits | Dataset tenders | TED API hits | TED API tenders |
|---|---:|---:|---:|---:|
| B1_prior_info | 110 | 93 | 137 | 111 |
| B2_cancellation | 31 | 26 | 16 | 15 |
| B2_contract_end | 63 | 55 | 70 | 69 |
| pb-aging-instrument-fleet-replacement | 3 | 3 | 2 | 2 |
| pb-construction-project-fitout-equipment | 0 | 0 | 4 | 4 |
| pb-contract-end-single-bid-instrument | 0 | 0 | 1 | 1 |
| pb-erc-project-names-instrument | 0 | 0 | 1 | 1 |
| pb-facility-instrument-heavy-class | 2 | 2 | 3 | 2 |
| pb-grant-names-electron-microscopy | 0 | 0 | 3 | 3 |
| pb-infra-grant-large-named-instrument | 0 | 0 | 1 | 1 |
| pb-k11-contract-end | 38 | 34 | 50 | 48 |
| pb-k16-instrument-aging | 4 | 2 | 6 | 6 |
| pb-k3-construction-fitout | 0 | 0 | 5 | 4 |
| pb-k3-fitout-left-to-user | 0 | 0 | 2 | 2 |
| pb-k7-grant-names-instrument | 4 | 4 | 14 | 14 |
| pb-m-pin-names-equipment | 8 | 5 | 7 | 7 |
| pb-new-method-needs-instrument-class | 2 | 2 | 5 | 4 |
| pb-pin-hospital-reagents-framework | 1 | 1 | 0 | 0 |

## Example hits

| Playbook | Signal | Buyer | Expected purchase | Tender | Lead (days) |
|---|---|---|---|---|---:|
| pb-construction-project-fitout-equipment | constr-cc6d97ce55847bcd | Etelä-Savon hyvinvointialue | biosafety cabinet, glove box, fume hood, lab furniture, lab bench, hos | [ted:FI:525516-2026](https://ted.europa.eu/en/notice/-/detail/525516-2026) | 684 |
| pb-construction-project-fitout-equipment | constr-019314db44921ddf | SYKEHUSINNKJØP HF | biosafety cabinet, glove box, fume hood, lab furniture, lab bench, hos | [ted:NO:435361-2026](https://ted.europa.eu/en/notice/-/detail/435361-2026) | 654 |
| pb-construction-project-fitout-equipment | constr-e86bb87c17ff60ae | Vantaan ja Keravan hyvinvointialue | biosafety cabinet, glove box, fume hood, lab furniture, lab bench, hos | [ted:FI:754867-2026](https://ted.europa.eu/en/notice/-/detail/754867-2026) | 529 |
| pb-construction-project-fitout-equipment | constr-e63d5de32e18264a | Department of Contracts | biosafety cabinet, glove box, fume hood, lab furniture, lab bench, hos | [ted:MT:730115-2026](https://ted.europa.eu/en/notice/-/detail/730115-2026) | 155 |
| pb-contract-end-single-bid-instrument | cc:ted:SE:631715-2026 | Lunds universitet | Awarded contract ends 2027-08-02: Sverige – Masspektrometer – Advanced | [ted:SE:773685-2026](https://ted.europa.eu/en/notice/-/detail/773685-2026) | 53 |
| pb-erc-project-names-instrument | cordis:101161989:FI-3134717 | HELSINGIN YLIOPISTO | mass spectrometer and matrix isolation vibrational spectroscopy instru | [ted:FI:815599-2026](https://ted.europa.eu/en/notice/-/detail/815599-2026) | 778 |
| pb-facility-instrument-heavy-class | openalex:instrument_seen:057d44bc8488da08 | University of Turku | electron microscope replacement or upgrade | [ted:FI:403943-2026](https://ted.europa.eu/en/notice/-/detail/403943-2026) | 874 |
| pb-facility-instrument-heavy-class | openalex:instrument_seen:15527615dd792d61 | Natural Resources Institute Finland | electron microscope replacement or upgrade | [ted:FI:387725-2026](https://ted.europa.eu/en/notice/-/detail/387725-2026) | 795 |
| pb-facility-instrument-heavy-class | openalex:instrument_seen:62e4d2ad3e7b0b7c | University of Turku | confocal microscope replacement or upgrade | [ted:FI:403943-2026](https://ted.europa.eu/en/notice/-/detail/403943-2026) | 696 |
| pb-facility-instrument-heavy-class | openalex:instrument_seen:d2b55695ef344a5c | Amsterdam UMC | mass spectrometer replacement or upgrade | [ted:NL:403345-2026](https://ted.europa.eu/en/notice/-/detail/403345-2026) | 682 |
| pb-facility-instrument-heavy-class | openalex:instrument_seen:2e005c35de33ae5f | University of Helsinki | confocal microscope replacement or upgrade | [hilma:FI:53426_20260712](https://www.hankintailmoitukset.fi/fi/public/procedure/35257/enotice/53426/) | 411 |
| pb-grant-names-electron-microscopy | cordis:101151994:NL-111590197 | STICHTING NEDERLANDSE WETENSCHAPPELIJK ONDERZOEK INSTITUTEN | transmission electron microscope, cryo-electron microscope or scanning | [ted:NL:465442-2026](https://ted.europa.eu/en/notice/-/detail/465442-2026) | 839 |
| pb-grant-names-electron-microscopy | cordis:101227450:SE-2021002932 | UPPSALA UNIVERSITET | transmission electron microscope, cryo-electron microscope or scanning | [ted:SE:772177-2026](https://ted.europa.eu/en/notice/-/detail/772177-2026) | 491 |
| pb-grant-names-electron-microscopy | cordis:101227450:DK-29979812 | KOBENHAVNS UNIVERSITET | transmission electron microscope, cryo-electron microscope or scanning | [ted:DK:431994-2026](https://ted.europa.eu/en/notice/-/detail/431994-2026) | 357 |
| pb-infra-grant-large-named-instrument | rfi:86344 | Tampereen yliopisto | X-ray microtomography device | [ted:FI:467158-2026](https://ted.europa.eu/en/notice/-/detail/467158-2026) | 229 |
| pb-k11-contract-end | cc:ted:FI:18373-2025 | Varsinais-Suomen hyvinvointialue | Awarded contract ends 2027-02-02: Suomi – Rakennustyöt – T-sairaala li | [ted:FI:386394-2026](https://ted.europa.eu/en/notice/-/detail/386394-2026) | 508 |
| pb-k11-contract-end | cc:ted:FI:210538-2025 | Etelä-Pohjanmaan hyvinvointialue | Awarded contract ends 2026-10-16: Suomi – Ultraäänikuvauslaitteet – Ul | [hilma:FI:53439_20260710](https://www.hankintailmoitukset.fi/fi/public/procedure/35269/enotice/53439/) | 464 |
| pb-k11-contract-end | cc:ted:FI:688040-2025 | Pohjois-Savon hyvinvointialue | Awarded contract ends 2027-08-15: Suomi – Rakennustyöt – KORJAUSILMOIT | [ted:FI:819364-2026](https://ted.europa.eu/en/notice/-/detail/819364-2026) | 401 |
| pb-k11-contract-end | cc:ted:FI:284617-2025 | HUS-yhtymä | Awarded contract ends 2027-04-30: Suomi – Laboratoriolaitteet, optiset | [ted:FI:386485-2026](https://ted.europa.eu/en/notice/-/detail/386485-2026) | 399 |
| pb-k11-contract-end | cc:ted:FI:576769-2025 | Turun yliopisto | Awarded contract ends 2027-09-03: Suomi – Laboratoriolaitteet, optiset | [ted:FI:679246-2026](https://ted.europa.eu/en/notice/-/detail/679246-2026) | 393 |
| pb-k3-construction-fitout | constr-019314db44921ddf | SYKEHUSINNKJØP HF | fit-out of the new premises: laboratory furniture, fume hood, biosafet | [ted:NO:695695-2026](https://ted.europa.eu/en/notice/-/detail/695695-2026) | 759 |
| pb-k3-construction-fitout | constr-22285709bf4b972b | Länsi-Uudenmaan hyvinvointialue | fit-out of the new premises: laboratory furniture, fume hood, biosafet | [ted:FI:430702-2026#FI-32213473](https://ted.europa.eu/en/notice/-/detail/430702-2026) | 483 |
| pb-k3-construction-fitout | constr-74ae1dd73bcacd28 | Keski-Uudenmaan hyvinvointialue | fit-out of the new premises: laboratory furniture, fume hood, biosafet | [ted:FI:430702-2026#FI-32213406](https://ted.europa.eu/en/notice/-/detail/430702-2026) | 405 |
| pb-k3-construction-fitout | constr-e10ade13bb6a6c91 | Universitätsklinikum Heidelberg | fit-out of the new premises: laboratory furniture, fume hood, biosafet | [ted:DE:811004-2026](https://ted.europa.eu/en/notice/-/detail/811004-2026) | 143 |
| pb-k3-construction-fitout | constr-e63d5de32e18264a | Department of Contracts | fit-out of the new premises: laboratory furniture, fume hood, biosafet | [ted:MT:648991-2026](https://ted.europa.eu/en/notice/-/detail/648991-2026) | 124 |

## LLM cost (spec 6.3)

- Ledger total: USD 4.5757. Signal producers (ws2, ws3, ws5): USD 1.4983. Factory: USD 0.7774. Detective: USD 1.5797.
- Cost per signal: USD 0.0001 (producer spend / 11,819 signals).
- Cost per hit: USD 0.0414 ((producer + factory spend) / overall hits).
- Cost per factory playbook: USD 0.0389 (factory spend / 20 mined or proposed playbooks).
- Cost per signal by source: cordis USD 0.00067, hf_documents USD 0.00190, minutes USD 0.00108, openalex USD 0.00027, research_fi USD 0.00137.

## How to reproduce

```
uv run python -m backcast.backtest.report          # backtest every live and candidate playbook
uv run python -m backcast.factory.loop --dry-run --patterns 0 --angles 6 --rounds 1   # cost estimate
uv run python -m backcast.factory.loop --patterns 0 --angles 6 --rounds 1   # one round of new angles
uv run pytest -q engine/tests/test_ws4_*.py
```

## Known limits

- The dataset covers about one year. 1,628 predictions are pending because their window is still open on the last dataset date (2026-11-26). Pending predictions are not false alarms.
- Hits come from the dataset and from TED API notices of the same buyers (calls, and awards without a call). A false alarm can still be a real tender on a national portal that is neither in the dataset nor on TED.
- A national portal notice in the dataset can also be on TED under another number. These twins are not removed. Two predictions can then hit one tender under two tender ids, so distinct tender counts can be too high. This affects B1 and B2 the same way.
- The TED API universe covers only the buyers of the predictions and signals. The base rate uses the buyers of that universe that have at least one TED notice, so it is a high estimate and the lift a low one.
- A hit needs the ws1 hit matcher verdict 'hit'. Borderline matches are not hits and no LLM adjudicates them in this run.
- Lead time is counted from the earliest signal public date, not from the as-of date of the prediction.
- The base rate needs only a CPV match while a hit also needs a text match, so the lift is a low estimate.
- Cost per hit spreads the extraction cost of each signal source over every signal of that source.
- 26 playbooks were tested on the same test period (multiple testing). With many tries, one playbook can pass the gate by luck. The adjusted chance p-value and the fold check reduce this risk, but they do not remove it.
- TED notices from before eForms (late 2023) have only a CPV label as title. Signals from them carry generic text, so matches based on that text are weak.
- pb-aging-instrument-fleet-replacement (live): 3 of 5 test hits share a product class with the prediction. Its hits come from 5 buyers in 1 country. 2 hit tenders were missed by B1 and B2.
- pb-aging-instrument-fleet-replacement (live): its expected purchase names 5 product classes, so a tender that names any one of them is a text match. Its hits are easier to get than for a playbook that names one class.
- pb-k16-instrument-aging (live): 3 of 10 test hits share a product class with the prediction. Its hits come from 5 buyers in 2 countries. 4 hit tenders were missed by B1 and B2.
- pb-k7-grant-names-instrument (live): 8 of 18 test hits share a product class with the prediction. Its hits come from 14 buyers in 10 countries. 17 hit tenders were missed by B1 and B2.
- pb-m-pin-names-equipment (live): 5 of 15 test hits share a product class with the prediction. Its hits come from 7 buyers in 3 countries. 2 hit tenders were missed by B1 and B2.
- pb-new-method-needs-instrument-class (live): 0 of 7 test hits share a product class with the prediction. Its hits come from 6 buyers in 4 countries. 4 hit tenders were missed by B1 and B2.
