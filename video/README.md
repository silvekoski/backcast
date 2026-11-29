# Backcast video (Remotion)

The 4-minute video of spec 15.3. It is a copy of the remotion-video skill template (junction-2026). It follows the method of its SKILL.md: the voice sets the scene lengths, and the app is shown in real recordings.

```sh
npm install
npm run bind                  # beats.json + ui/public/data -> script.json and script.draft.md (reports open placeholders)
npm run timeline              # bind, then src/timeline.json, words.json, audio.json
npm run typecheck
REMOTION_BROWSER=$(readlink -f $(which chromium)) npm run studio     # or: npx remotion still Video out/x.png --frame=N
npm run credit                # ElevenLabs characters left (never prints the key)
npm run voicetest             # one voice line of 200 characters or fewer -> out/voicetest.mp3
npm run audio                 # bind --strict, then sounds, voice, music: only what is missing or changed
npm run tapes                 # terminal takes (VHS) -> public/rec/term-*.mp4
CHROME_PATH=$(readlink -f $(which chromium)) npm run rec             # UI and twin takes -> public/rec/R*.mp4
REMOTION_BROWSER=$(readlink -f $(which chromium)) npm run render     # out/video.mp4
bash finish.sh                # -14 LUFS, out/backcast.mp4, out/backcast.srt, out/poster.png, format checks
bash review.sh                # stills at start, middle, end of each scene + one contact sheet per scene (out/review)
REMOTION_BROWSER=... node stills.mjs 380 1850   # stills of single frames before a full render (out/stills)
```

| Path | What |
|---|---|
| `beats.json` | The script source: 8 parts, one scene per row, a `{{placeholder}}` for each number, the screen content and the source files of each line. Edit this file. |
| `script.json`, `script.draft.md` | Written by `npm run bind`. Do not edit them. |
| `vo/bind.py` | Fills the placeholders from `ui/public/data/backtest.json`, `cases.json` and `config.yaml`. `--strict` stops on a missing value, a value to confirm, or `frozen: false`. |
| `video.config.json` | Title, addresses, voice, sounds, music (ducked under the voice). |
| `src/site-theme.json` | The look measured from the Backcast UI, with hand fixes from `brand/tokens.json`. |
| `tapes/` | VHS tapes, one per terminal take. `record_all.sh` records them with the theme from `brand/vhs-theme.json`. |
| `rec/takes.mjs` | One Playwright take per UI page of spec 10.4, and the three twin takes. |
| `src/scenes/all.tsx`, `parts.tsx` | The scenes: each take in cuts, callouts and highlight boxes on their spoken word (`cue()`). |
| `vo/captions.py` | Caption lines from the word timings: `src/captions.json` (burned in) and `out/backcast.srt`. |

## Rules

- The voice comes last. First the numbers are final, the script passes the plain-English pass, and `beats.json` has `"frozen": true`.
- Recordings go to `public/rec/` and renders to `out/`. Git ignores both.
- The UI takes need a served build: `cd ui && bunx vite build --outDir /tmp/bc-ui-dist && python3 -m http.server 5183 --bind 127.0.0.1 -d /tmp/bc-ui-dist`, then `BASE_URL=http://127.0.0.1:5183/ npm run rec`.
- The terminal takes run in a sandbox copy of the repo with no LLM key (`BACKCAST_REPO=/tmp/bcrec bash tapes/record_all.sh`), so a take never changes a repo file and never spends budget. See docs/decisions/ws10.md, items 18 to 20.
- Each take also needs a `.hold.mp4` copy that holds its last frame: `ffmpeg -i X.mp4 -vf tpad=stop_mode=clone:stop_duration=20 X.hold.mp4`.
- The game take `R12-game` (video v2) records the live site: `BASE_URL=https://silvekoski.github.io/backcast/ npm run rec -- R12-game`.
- Charts (`src/scenes/charts.tsx`) import their numbers from `ui/public/data`. Credit logos are in `public/logos/credits/` (CREDITS.md).
- The twin takes need the GPU. `rec/helpers.mjs` starts Chromium with GPU flags (`CHROME_FLAGS` replaces them).
