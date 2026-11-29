# ws6 part 1: supplier profiles

## Inputs

- hf_notices view (awards structs) and the TED API, to find real winners and known wins.
- Public supplier web pages, fetched with connectors/http.py.
- Product class vocabulary in docs/PLAYBOOK_SPEC.md.

## Outputs

- suppliers/sup-instruments.yaml, suppliers/sup-labfurniture.yaml, suppliers/sup-medtech.yaml.
- engine/backcast/desk/profiles.py: load, validate, product_match.
- engine/backcast/adapters/supplier_store.py: SupplierProfileStore Protocol and YAML store.
- prompts/supplier_profile.v1.md: cheap tier extraction prompt.
- engine/tests/test_ws6_profiles.py.
- docs/decisions/ws6.md: candidates and choices.

## Steps

1. Query award winners in SQL with normalized company names. Pick three suppliers.
2. Fetch product pages. Extract product lines with the cheap tier. Review by hand.
3. Write the YAML files with real known wins from the data.
4. Write the loader, product_match and the store.
5. Write tests and run them.

## Checks

- Every profile validates against models.SupplierProfile.
- Every known win notice_ref exists in hf_notices or in the TED API.
- product_match ranks the right line for 6 hand-written cases.
- LLM spend stays under USD 0.5.

# ws6 part 2: signal desk and briefs

## Inputs

- Tables `signals`, `buyers`, `notices`, `installed_base`. Playbooks in `playbooks/live`, else `playbooks/candidate`.
- Contract clock windows from `backtest/baselines.py`. Roadmap events from `cases/fi-roadmap.yaml`.
- Supplier profiles through `adapters/supplier_store.py`.

## Outputs

- `desk/engine.py`: deterministic playbook runner and seed playbooks (used only when no playbook file exists).
- `desk/roadmap.py`: forward predictions for 2026 and 2027 from the FIRI roadmap.
- `desk/run.py`: `desk_run`, `get_signals`, `get_brief`, `write_cards_export`.
- `brief/build.py`: contacts, price intel, installed base, pitch (cheap tier), bid notes.
- `adapters/*.py`: ContractEndSource, GrantSource, OrgMapper, PriceAdvisor (SupplierProfileStore exists).
- Table parts `predictions/desk` and `funnel_runs/desk`. Files `data/desk/cards.json`, `ui/public/data/cards.json`, `ui/public/data/suppliers.json`.

## Steps

1. Run playbooks on the signals of the latest ISO week (as of the last day of that week).
2. Match each prediction to the product lines of each supplier.
3. Rank, dedupe, review (rules first, then the cheap tier), cap at 20.
4. Write briefs for the cards that pass the cap.
5. Write the funnel and the exports.

## Checks

- Unit tests for the rule evaluator, the safe expression parser, ranking, dedupe and cap.
- No card uses a signal with a public date after the as-of date.
- No contact comes from a notice.
- Desk LLM spend stays under USD 1.5.
