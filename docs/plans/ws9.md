# ws9: Brand and copy, part 1

## Inputs

- Spec sections 0.6, 0.7 and 15.5. Section 15.7 for the starting drafts.
- refs/ui-starter-kit/src/index.css and src/components/charts/palette.ts for the tokens.
- brand/backcast.svg and brand/backcast-logo.txt. We read them. We never change them.
- The agent-browser profile with the cosmos.so and deftwriting.com accounts.

## Outputs

- brand/tokens.json: kit colors as hex, fonts, radius.
- brand/vhs-theme.json: a light VHS theme from the kit tokens.
- brand/inspiration/: about 20 PNG references and sources.json. Git ignores this folder.
- brand/MOODBOARD.md: per reference, the source URL and what we take. Then a direction section.
- docs/plans/ws9-deft.md: exact agent-browser steps for the Deft Rewrite mode.
- submission/copy/_deft-test.draft.md and _deft-test.deft.md.
- submission/copy/{title,tagline,description,readme-intro,cover,social,release-notes}.draft.md.
- docs/decisions/ws9.md.

## Steps

1. Read the kit CSS. Write tokens.json and vhs-theme.json.
2. Check that vhs accepts the theme with a short tape.
3. Search Cosmos for the six terms. Save screenshots and source URLs.
4. Write MOODBOARD.md.
5. Open Deft. Find the sign-in state and the Rewrite flow. Test one sample.
6. Write the copy drafts with placeholders for every number.

## Checks

- Both JSON files parse. Every color is a 7-character hex value.
- vhs renders a test tape with the theme.
- brand/inspiration/ has about 20 images. Each has a source URL in MOODBOARD.md.
- Each draft has a placeholder for every number. No em dashes. No semicolons.
- Every agent-browser session is closed at the end.
