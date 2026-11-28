# ws5 plan: building cascade (engine part)

Spec: 7.7, 7.8 (inputs), 9.1, 2.2 (K3 to K6, K24).

## Inputs

- hf_notices and hf_documents (raw dataset), table `notices` when ws1 writes it.
- TED API v3 through `connectors/ted_api.py` (Finnish construction history).
- A real public floor plan (PDF or image) fetched through `connectors/http.py`.

## Outputs

- Code: `engine/backcast/cascade/*.py`, prompts `prompts/cascade_*.md`.
- `engine/backcast/cascade/room_purchase_map.json`.
- Tables: `buildings/main`, `rooms/main`, `room_items/main`, `signals/construction`.
- `ui/public/data/buildings/<id>/`: building.json, items.json, events.json, plan.png, ink.png, walls.png.
- Tests: `engine/tests/test_ws5_*.py`.

## Steps

1. Find a real floor plan. Noodi first. Time box 60 minutes. Record URL and license.
2. Read the plan native first (pymupdf vector paths and text). Vision tier only if the plan is a raster image.
3. Make the plan, ink and walls layers (stoa ink.py method), at most 2048 px.
4. Construction signals: CPV 45 and 71 notices by universities, research institutes and hospitals. Kind `construction_project`.
5. Mine construction tender documents for fit-out that the user buys later. Kind `fitout_left_to_user`. Keyword prefilter, cheap tier on the shortlist only.
6. Room-to-purchase map from history: construction award, then supply tenders by the same buyer in 36 months. Counts from data only.
7. Twin export, with real tenders as events tied to rooms.

## Checks

- Polygons close and overlap little.
- JSON files validate against `TwinBuilding`, `TwinItem`, `TwinEvent`.
- Every signal has a URL, a public date and an exact quote.
- LLM spend stays under USD 2.0 (workstream `ws5`).
