# ws9 decisions (brand and copy, part 1)

## D1. No signed-in agent-browser profile exists

- `agent-browser profiles` finds no Chrome user data folder. No saved state file mentions cosmos.so or deftwriting.com. Each running session uses a temporary folder in /tmp.
- Decision: we used a fresh session named `ws9` and closed it at the end.

## D2. Cosmos: public pages, no sign-in

- The Cosmos search pages (`https://www.cosmos.so/search/elements/<term>`) and element pages (`/e/<id>`) open without a sign-in.
- We saved 20 references (plus 2 extra video frames) from the six search terms. Each has a source URL in `brand/inspiration/sources.tsv` and in `brand/MOODBOARD.md`.
- References 18 and 19 are videos. The screenshot shows one frame. We saved a second frame of each as 18b.png and 19b.png.

## D3. Deft needs a sign-in that is missing

- Without a sign-in, the Rewrite button shows "Create an account to keep using Deft. Free accounts include three requests per day." No output comes back.
- We did not create `submission/copy/_deft-test.deft.md`, because a file without real Deft output would be a fake result. `_deft-test.draft.md` exists.
- The lead does a manual plain-English pass instead. `docs/plans/ws9-deft.md` has the exact steps for a later run if a person signs in.
- A free Deft account allows 3 requests per day. A later run must join several texts in one request.

## D4. VHS theme colors

- Background `#ffffff` and foreground `#1c1a33` come from the kit. Cursor is the accent `#4a90f0`. Selection is the accent at 20 percent on white (`#dbe9fc`).
- `blue` is `#2f74e0` (kit chart series 1, 4.5:1 on white). `brightBlue` is the accent `#4a90f0` (3.2:1). The accent is too light for small body text, but bold text uses it. xterm.js draws bold text in bright colors.
- `yellow` is the kit `warn` color, so CLI warnings match the UI. `red` and `green` are the kit `bad` and `good` colors.
- `white` and `brightWhite` are greys (`#4f4b70`, `#8a86a8`), so text in "white" stays readable on a light background.
- Checked: `vhs` 0.12.1 renders a tape with this theme and all 16 colors read on white.

## D5. JetBrains Mono is not installed for VHS

- `fc-list` has no JetBrains Mono. A VHS test with `Set FontFamily "JetBrains Mono"` fell back to a serif font with wide letter gaps.
- The video workstream must install the JetBrains Mono TTF files in `~/.local/share/fonts` and run `fc-cache -f` before any terminal recording. We did not install it, because the brief does not include it.

## D6. tokens.json

- The kit CSS has one chart color (`--chart: #4a90f0`). We added the four categorical colors from `src/components/charts/palette.ts` as `chartSeries`, and the violet of the body wash as `washViolet`.
- Radius values are the Tailwind v4 defaults that the kit components use: cards and dialogs 16px, buttons and inputs 12px, badges 6px.

## D7. Copy drafts

- Every number is a `{{placeholder}}`. This includes the numbers that the spec draft writes out, for example "1 in 4", "6 to 18 months", "May 2024" and "32 countries".
- Each file lists the source file of each placeholder.
- The writing lint blocks three words of the spec 15.7 draft. The description now says "what a buyer will buy", "building approvals" and "the official early notices". The lead can put the official term for B1 back in the final text.
- The Noodi example: `cases/noodi.yaml` dates the building announcement 2024-05-07. That announcement names the Sähkötalo renovation and expansion. The case summary says Noodi is the new part. The lead must keep the example in line with the case file.
