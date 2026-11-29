# ws6 fix: desk and brief review findings

## Inputs

- Review findings 2, 5, 6, 7, 8, 17 and 24 (cards, briefs, price intel, contacts).
- Current data: data/desk/cards.json, ui/public/data/cards.json, tables signals, notices, chains, buyers.
- data/papers/snippets.jsonl (author affiliations), data/papers/institutions.json, data/raw/research_fi.

## Outputs

- engine/backcast/desk/run.py, desk/profiles.py, desk/roadmap.py: product match rule, playbook scope, review rule, expected_purchase text.
- engine/backcast/adapters/price_advisor.py: class or CPV group, then buyer, country or similar buyers, with labels.
- engine/backcast/adapters/org_mapper.py: only people with an affiliation at the buyer.
- engine/tests/test_ws6_fix_pure.py.

## Steps

1. Check each finding against the current data. Skip what is fixed.
2. Fix each rule at the root in the shared code.
3. Add one pure test per rule.
4. Run a desk dry run (no LLM call, nothing written) to see the counts.

## Checks

- All ws6 tests pass. No change to config.yaml.
- The final desk run is for a later agent.
