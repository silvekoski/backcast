# ws9 part 2: final copy and the submission fields

## Inputs

- Drafts in `submission/copy/*.draft.md`. Spec 0.7, 1.5 and 15.7. Decisions D8, D11 and D12.
- Numbers: `ui/public/data/backtest.json`, `docs/BACKTEST.md`, `cases/*.yaml`, `ui/public/data/chains.json`, `ui/public/data/budget.json`, `config.yaml`, `docs/sources/viran-brief.md`.

## Outputs

- `submission/copy/{title,tagline,description,cover,social,release-notes}.deft.md`: manual plain-English pass, each with a sources table for its numbers.
- `submission/submission.json`: title, tagline, description, 6 links, `published: false`.
- `scripts/check_submission.py` and `engine/tests/test_ws9_check_submission.py`.

## Steps

1. Read the facts. Fill each placeholder. Lead with the angles and the dated proof (D12).
2. Write the deft files. Build `submission.json` from their "## Text" sections.
3. Run the checker and the test.

## Checks

- `uv run python scripts/check_submission.py` exits 0.
- `uv run pytest -q engine/tests/test_ws9_check_submission.py` passes.

## Review fixes (2026-11-29)

Inputs: the 14 review findings. Steps: fix the copy at the root (description, release notes, deck, README introduction), rebuild `submission.json`, extend the checker, export the deck again to check the fit, update the PromptHack write-up with `published: false`, read it back.
Checks: `uv run python scripts/check_submission.py`, `uv run pytest -q engine/tests/test_ws9_check_submission.py`, `node scripts/export_deck.mjs --dist /tmp/ws9fix-dist --out /tmp/ws9fix-deck.pdf --port 5186`, `get_my_project` field by field against `submission.json`.
New numbers and their sources: 504.5 days per tender (`backtest.json` baselines[Backcast].median_lead_days), 156 pending in Next steps (`backtest.json` overall.pending), 45 of 142 briefs with questions, 54 with an incumbent, 102 with a median past price (`ui/public/data/cards.json`, kept cards, used only in the deck pass notes).
