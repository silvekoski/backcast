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

## Rules

- The voice comes last. First the numbers are final, the script passes the plain-English pass, and `beats.json` has `"frozen": true`.
- Recordings go to `public/rec/` and renders to `out/`. Git ignores both.
- The UI is served on port 5181 (5180 belongs to another project): `cd ui && bun run build && bunx vite preview --host 127.0.0.1 --port 5181`.
- The twin takes need the GPU. `rec/helpers.mjs` starts Chromium with GPU flags (`CHROME_FLAGS` replaces them).
