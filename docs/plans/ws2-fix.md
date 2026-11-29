# ws2 fix pass: data truthfulness

Spec: 3, 7.2, 11 (rule 1). Time box 45 minutes. LLM slice USD 0.5 (workstream `ws2`).

## Inputs

- Signal parts `signals/research_fi`, `signals/cordis`, `signals/minutes`, `signals/press`.
- The raw cache in `data/raw/<source>/`.

## Steps

1. Find the root cause of the rfi:26333 bug. Count the research.fi signals with the same problem.
2. Fix quote, quote_en and language. Fill expected_purchase, cpv_guess and product_classes for every grant that names equipment. Rules first, the cheap tier only for a CPV that no rule gives.
3. Write an audit (`extract/audit.py`): a random sample of 40 signals per source. Check the quote against the raw cache, the URL and the public date rule.
4. Rerun the connectors from the cache and rewrite the parts. Keep the signal ids.

## Checks

- The audit reports no quote, URL or date problems.
- The signal ids before the fix are all still there.
- Tests in `engine/tests/test_ws2_connectors.py` and `engine/tests/test_ws2_audit.py` pass.
