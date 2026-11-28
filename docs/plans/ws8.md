# ws8 part 1: deep case fact checks

## Inputs

- Spec section 9 (deep cases), section 3 (hard constraints), section 11 rule 1.
- Dataset views `hf_notices` and `hf_documents` through `backcast.db.store.connect()`.
- TED API (`connectors/ted_api.py`) and TED notice XML (`https://ted.europa.eu/en/notice/<pub>/xml`).
- Official pages: Tampere University, University Properties of Finland, University of Helsinki, University of Turku, research.fi, Research Council of Finland, Hilma.
- All fetches go through `connectors/http.py`, so each raw page is cached under `data/raw/<source>/`.

## Outputs

- `cases/noodi.yaml`, `cases/fintims.yaml`, `cases/turku-microscope.yaml`, `cases/fi-roadmap.yaml` (model `Case`).
- `engine/backcast/cases.py`: `load_case`, `load_cases`, `raw_path`, `golden_expectations`.
- `engine/tests/test_ws8_cases.py`: golden test.
- `docs/decisions/ws8.md`: decisions and open issues.

## Steps

1. Look up each spec notice in the dataset and in the TED API.
2. Fetch the TED XML of each notice and take exact quotes from it.
3. Fetch the official web pages for the building facts and the grant facts.
4. Write one YAML file per case. Each spec fact that does not hold goes into `corrections`.
5. Write the loader and the golden test. Run the test.

## Checks

- Every event has a URL and a quote.
- Every verified quote appears in the cached raw fetch (HTML entities decoded, white space collapsed).
- Each case file validates against `models.Case`.
