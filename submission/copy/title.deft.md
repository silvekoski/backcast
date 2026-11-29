Manual plain-English pass (Deft not available, see docs/DECISIONS.md D8).

# Title

Field: PromptHack `title`. Limit: 80 characters. Draft: `title.draft.md`.

## Text

Backcast: see public tenders before they drop

## Checks (spec 0.7)

- 45 characters, limit 80. Counted by `scripts/check_submission.py`.
- Same text as the draft. No numbers, no em dash, no semicolon, no new claim.
- The deck splits this line at the colon: "Backcast" is the name, the rest is the subtitle of slide 1.
