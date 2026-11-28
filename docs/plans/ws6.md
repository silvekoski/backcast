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
