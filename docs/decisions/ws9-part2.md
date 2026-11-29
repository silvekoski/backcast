# ws9 part 2 decisions (final copy and submission fields)

## D1. Cover and social keep two placeholders

`ui/src/pages/Cover.tsx` splits the cover text at `{{median_lead_days}}` into the big number and its label. It fills the values from `backtest.json` at render time. A literal number would break that split, so `cover.deft.md` and the "Image" block of `social.deft.md` keep `{{median_lead_days}}` and `{{n_tenders_test}}`. Each file has an "As rendered" section with the filled text. The checker allows placeholders only in these two files.

## D2. Cover label names the test tenders

The draft label said "12,850 tenders in the dataset". The median lead time of 471 days comes from the test period, so the label now says "backtest on 37,303 test tenders". The social repository description uses the same count.

## D3. Hits and distinct tenders

The description says "55 hits on 42 distinct tenders". A hit is a prediction, and two predictions can hit one tender. The deck (`results.body`) and the video (s14, s25) say "55 tenders". The lead must decide whether to change them.

## D4. More than one dated case in the description

Spec 15.7 asks for one example. D12 asks to lead with the angles and the dated proof. The description has one worked example (Noodi) and one short paragraph with two more dated cases (FINTIMS, Turku), one per angle.

## D5. Turku stays honest

The papers name a Nikon Eclipse Ti2-E at the University of Turku from 1 Dec 2023, 889 days before the VEAT notice. The tender detective did not accept these papers as a reason (chain `chain:ted:FI:318596-2026`). The description says so.

## D6. The construction angle is not live

The Noodi chain is detective proof. The two construction playbooks fail the gate on lift (0.46 and 0.58). The known limits say so.

## D7. Number check sources

The checker accepts a number if it is in `backtest.json`, `BACKTEST.md`, `cases/*.yaml`, `viran-brief.md`, `budget.json`, `config.yaml` or the five chains that the copy cites. Shares also count as percent with one decimal, as the UI shows them. Small integers are in many places, so the check catches wrong large numbers and wrong decimals best.

## D8. Release notes without video length and slide count

`backcast.mp4` and `deck.pdf` did not exist when the text was written, so the release notes do not give the video length or the slide count.

## Review fixes (2026-11-29)

### D9. One worked example and one dated case (replaces D4 and D5)

The Turku case is out of the description. Its chain (`chain:ted:FI:318596-2026`) has 0 of 10 signals accepted, no families and no lead time, so it is not a Backcast find. The description keeps one worked example (Noodi) and one dated case of a live playbook (FINTIMS, 741 days, `cases/fintims.yaml`). Spec 15.7 asks for one example. D12 asks to lead with dated proof, so the FINTIMS case stays. The lead can cut that paragraph (about 370 characters) without other changes.

### D10. Lead time compared per tender

B1 and B2 medians in `backtest.json` are per covered tender. The description and the release notes now compare 504.5 days per tender (`baselines[Backcast].median_lead_days`) with 152 and 166, and give 471 days as the median per hit. The deck does the same (insight slide per tender, results text per hit).

### D11. What the MCP server does

No MCP tool runs the tender detective or the weekly signal desk. The description, the release notes, the README introduction (and README.md), and deck steps.4 now say: "Viran's own Claude can list, run and backtest playbooks, propose new ones, and read chains, signals and briefs."

### D12. Next steps and the problem paragraph

The PromptHack guide asks for what comes next. The description ends with a "Next steps" paragraph. Each step answers a known limit. The problem paragraph is two sentences and the product paragraph four (junction-submit rule).

### D13. Checker scope

`scripts/check_submission.py` now also checks `deck.deft.md` (placeholders allowed, the deck fills them) and `readme-intro.deft.md`, that README.md holds the README introduction text, and that `video/beats.json` is not frozen without `submission/copy/video-script.deft.md`. That last check fails today. The video script belongs to ws10, and the ws10 agent was editing `beats.json` during this fix, so this fixer did not write the video pass. CI runs `uv run pytest -q`, so `test_real_submission_passes` stays red until `video-script.deft.md` exists.

### D14. Files changed outside the ws9 part 2 list

- `submission/copy/deck.deft.md`: steps.1 ("building plans", "contract end dates"), steps.4 (MCP sentence), brief.body ("when the data has them"). Each fix is listed in its pass section.
- `submission/copy/readme-intro.deft.md` and `README.md`: the MCP sentence only.
- `submission/deck.pdf`: exported again from a build of the current files (`node scripts/export_deck.mjs --dist /tmp/ws9fix-dist --port 5186`), 12 pages, fit checks pass.
- `submission/copy/_deft-test.draft.md`: deleted (a Deft sign-in test, not a deliverable).

### D15. PromptHack write-up

Spec 15.7 step 2 and D10: the PromptHack MCP server sets the title, the tagline, the description and the links, with `published: false`. This fixer called `update_project` with the fields of `submission/submission.json` and read them back with `get_my_project`. It did not call `mark_submitted`. The cover upload stays a manual step for the user (D10).
