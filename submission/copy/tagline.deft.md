Manual plain-English pass (Deft not available, see docs/DECISIONS.md D8).

# Tagline

Field: PromptHack `tagline`. Limit: 140 characters. Draft: `tagline.draft.md`. Source: the pitch line (spec 1.5).

## Text

We did not find one signal. We built a machine that finds and proves signals, months before the tender drops.

## Checks (spec 0.7)

- 109 characters, limit 140. Counted by `scripts/check_submission.py`.
- Same text as the draft and the README. The pitch line stays word for word.
- "Months before" holds: the median lead time of the live playbooks is 471 days (`ui/public/data/backtest.json`, overall.median_lead_days).
- No em dash, no semicolon, no new claim. The description does not repeat this line.
