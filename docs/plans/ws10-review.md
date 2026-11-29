# ws10 review: the final video

Render: `video/out/backcast.mp4` (render 3, after the review fixes at the end of this file). Stills and contact sheets: `bash video/review.sh` writes `video/out/review/<scene>-{a,b,c}.png` (start, middle, end, 6 frames inside the scene edges), `sheet-<scene>.png` (one per scene) and `all.png`. I looked at every sheet of render 1, the overview and the sheets of every changed scene of render 2 (s01, s06, s07, s09, s17, s21, s25, s26).

## Format (`bash video/finish.sh`)

| Check | Target | Result |
|---|---|---|
| Length | 4:00 within 5 s | 240.000 s |
| Video | 1920x1080, 30 fps, H.264 | h264, 1920x1080, 30/1; audio AAC 192 kb/s, 48 kHz |
| Loudness | about -14 LUFS | -14.1 LUFS integrated, LRA 3.3 LU, sample peak -1.1 dBFS (two-pass loudnorm, render 3) |
| File size | under 95 MB | 86 MB (render 3) |
| Captions | burned in, plus a separate .srt | burned in from `src/captions.json`, `video/out/backcast.srt` (79 lines, same lines) |
| Poster | | `video/out/poster.png` (the intro card, 2.0 s) |

## Review checklist (spec 15.3)

| Item | Result | How it was checked |
|---|---|---|
| No word cut at a scene edge | pass | Each scene is its voice clip plus a 6 frame lead-in and at least an 18 frame tail (`src/timeline.json`, checked in code). The clips play to their end, the next clip starts 6 frames into the next scene. |
| No element before its word | pass | Every card, callout and highlight box starts on the frame of its spoken word (`cue()`, no negative offsets). The hook cards show their number on "77" and "1". The detective output appears on "searches", the backtest table on "saw", the dated proof cards on "May". A recording can show its own page before the voice names a number on it (for example the KPI tiles). The highlight box on that number arrives on its word. |
| Every number matches its source | pass | `uv run --project .. python vo/check_numbers.py`: 22 checks pass (scene text and voice text against backtest.json, BACKTEST.md, cases/noodi.yaml, chains.json, config.yaml, the playbook YAML, viran-brief.md). The terminal takes show the numbers of the same files: detective 742 days (chains.json), factory estimate USD 0.3876 (dry run, no call), backtest --report of run bt-20261129-050905: 26 tested, 5 live, 55 hits, 0.6627, 471 days (backtest.json), budget USD 4.5758 of 30.00 (budget.json 4.575827). |
| Every UI page appears | pass | Signals s20, Signal detail with the brief s21, Playbooks list and detail (YAML, note, gate checks) s11 and s12, Backtest s13 and s14, Funnel and cost s15, Buildings s16 to s19, Cases (Noodi replay) s09 and s10, About s25. |
| 3D twin | pass | Time slider replay from above s17, room click with the evidence tab s18, walk-through s19. The twin takes keep the bottom of the page, so the time slider and the evidence panel are in the frame. |
| Terminal and MCP | pass | Banner s05, detect s06, factory dry run s07, backtest s08, budget s15, Claude Code with the backcast MCP server s22 and s23: the list_playbooks, explain_signal and run_playbook call lines and the budget_status result are on screen (the cuts nearly stop on each line). |
| Terminal text readable | pass | The tapes use JetBrains Mono 28 px (MCP 24 px) at 1920x1080. In the 1600 px window that is 23 px (MCP 20 px). All text in the sheets reads at full size. |
| No key, token or e-mail in any frame | pass | The take shells have no LLM key (sandbox, `unset OPENROUTER_API_KEY`). The Claude Code header shows "Claude Code v2.1.332, Opus 5.5 with low effort, Claude Ultra, /tmp/backcast-demo" and no e-mail. Its personal status line is off (`--setting-sources project`). I checked the MCP take at 1 frame per 5 s plus every tool call frame, the other tapes at their start and end, and the UI takes at 6 frames each. No machine has OCR, so this was a visual check. |
| Captions match the voice | pass | The captions come from the ElevenLabs alignment of the same text that the voice reads. One line per sentence, long sentences split at a comma or near the middle, never between a number and its unit. "M-C-P" shows as "MCP". |
| Total time 4:00 within 5 s | pass | 240.0 s. |

## Sound

- Voice: 26 ElevenLabs clips (`lFlVeySAnvqZnJlprb7g`, `eleven_v4`), each with the previous and next line as context. 507 words in 211 s of voice (144 words per minute).
- Sound effects on words (`src/audio.json` and `src/cues.ts`): 25 whooshes at scene starts (not the first scene, and the end card has the logo sound instead), 10 pings on result numbers, 2 soft low impacts on "built" under both pitch lines, 1 pop on "anticipate", 2 logo sounds (intro and end card), 10 typing sounds where the tapes type, 5 clicks on the UI clicks (playbook row, twin room, evidence tab, Removed tab, signal card).
- Music: ElevenLabs Music bed (calm, minimal, warm electronic, soft pulses, no vocals), volume 0.12, ducked to 55 percent while the voice speaks, faded out before its end.

## Defects found in the stills, and their fixes

1. s15: the budget take was blank after the cut (its Sequence ended early). Fixed before render 1: the take sits in its own Sequence from the cut frame.
2. s01: the "77" card arrived on "From", before the voice said 77. Now the card and label arrive on "From" and the number on "77". The "1 in 4" card arrives on "1". A heading "Viran's challenge brief" fills the first seconds.
3. s06: the detective output (with "742") was on screen 6 s before the voice said 742. The cut is now on "searches", 2.4 s before "742".
4. s07: a highlight box marked "proposals 0" while the voice said "new angles". Removed. Only the cost estimate is marked.
5. s09: the date cards arrived on "announced" and "tender". They now arrive on each "May".
6. Twin scenes: the 16:9 crop hid the time slider. The twin takes now keep the bottom of the page.
7. About page (page 8 of spec 10.4) was missing. s25 opens on the About page with its pitch line, then the second sentence goes full screen.
8. s26: the voice names the backtest report, the end card did not. The end card now lists demo, code, backtest report and video.
9. Captions: "742 / days earlier" split a number from its unit. The splitter now keeps them together.
10. s21: the brief section was on screen for 3 s only. The cut now holds the contacts and the price intel for most of the scene.

## Not done

- A reviewer subagent that watches the full render with sound (spec 15.3): this session has no subagent tool. I checked the sound by measurement (ebur128, cue frames against word frames), not by ear. The lead should watch it once with sound.
- Part lengths differ from the spec 15.3 table: proof 71 s, building 28 s, Viran's Claude 17 s. This follows D12 (lead with the dated proof and the readable playbooks).

## Review fixes (render 3)

A reviewer report listed 11 findings on render 2. Each fix, and the check I ran on it:

| # | Finding | Fix | Check |
|---|---|---|---|
| 1 | The backtest take showed one playbook's numbers labelled "overall / live" | New take: `backcast backtest --report` prints the published run bt-20261129-050905 (backtest.json). The CLI now labels a `--playbook` run with its own slice. | Last frame of term-backtest.mp4 reads run_id bt-20261129-050905, 26 tested, 5 live, 55 hits, 0.6627, 471. `test_ws10_backtest_cli.py` (3 tests). |
| 2 | The brief never showed installed base or talking points | R2-signal scrolls one brief section per phrase. Cuts on "contact", "paid", "what is", "what to say". | Stills at s21 frames 70, 115, 160, 230. |
| 3 | A hidden fourth tool call, Claude's explanation cut | New s23 cuts: each call line about 1.5 s, the explanation, the third question, the budget_status result, run_playbook. Callout "4 MCP tools". | Stills at s22 frame 200 and s23 frames 0, 60, 110, 155, 230, 305. |
| 4 | "7+ years" arrived 2 s before its word | Two callouts: "3+ instruments" on "three", "7+ years" on "seven". | Still at s12 frame 140. |
| 5 | Other lead times, tender dates and costs next to the spoken ones | s09 zooms on the Cases timeline (the Facts panel stays out). s15 starts the funnel shot after its $4.44 tile. | Stills at s09 frames 30, 100, 150, 230, 300 and s15 frame 60. |
| 6 | The factory table ("proposals 0") arrived on "proposes" | The banner holds, the table arrives on "dry". | Stills at s07 frames 160 and 250. |
| 7 | The playbook table clipped "Signal cost per hit" ("$0.0") | `PlaybookDetail.tsx`: the table headers wrap, all 10 columns fit. | Probe: table scrollWidth 787 = clientWidth 787 at 1280 px. Still at s11 frame 160 shows "$0.01". |
| 8 | Empty states in the hero shots | s11 and s12 zoom above the note's empty "Example chains" line. The R3b take (16:9) scrolls the empty block under the app bar. The brief shot starts at the named contacts. | Stills at s11, s12 and s21. |
| 9 | Title bar "backtest1" | The new take is `term-backtest`: the bar reads "backcast · backtest". | Still at s08 frame 260. |
| 10 | Walk-through hint, room panel, no waiting rooms | The take clicks once (pointer lock, no hint) and walks outside the tender rings (no panel). Marks on the minimap and on "Predicted", callout "rooms that wait". | Still at s19 frame 120. |
| 11 | No real Finnish tender in the hook | Card on s02 from "tender": the Turku direct award (VEAT). | Still at s02 frame 300. |

New numbers on screen, with their source:

- s02: TED 318596-2026, 8 May 2026, 2016 EU tender, BergmanLabora AB, EUR 218,026: `cases/turku-microscope.yaml` (events of 2016-06-24 and 2026-05-08).
- s08 (terminal output): bt-20261129-050905, 2026-06-01 to 2026-11-26, 26, 5, 21, 55, 28, 156, 0.6627, 471: `ui/public/data/backtest.json` (run_id, test_period, by_playbook, n_live, n_candidate, overall).
- s12: "3+ instruments" and "7+ years": `playbooks/live/pb-aging-instrument-fleet-replacement.yaml` (details.fleet_count gte 3, details.age_at_signal_years gte 7).
- s23: "4 MCP tools": `engine/backcast/mcp_server.py` (list_playbooks, explain_signal, budget_status, run_playbook).

`vo/check_numbers.py` checks all of them: 22 of 22 pass.

## Walk take retake (render 5)

Walk mode is now the field shift game. Only the `R11-twin-walk` take and scene s19 changed (decisions 41 to 46 in docs/decisions/ws10.md).

| Check | Target | Result |
|---|---|---|
| Length | 4:00 within 5 s | 243.400 s, the same 7,301 frames as render 4 |
| Video | 1920x1080, 30 fps, H.264 | h264, 1920x1080, 30/1, audio AAC 192 kb/s, 48 kHz |
| Loudness | about -14 LUFS | -14.1 LUFS integrated, LRA 2.9 LU, sample peak -1.3 dBFS |
| File size | under 95 MB | 94,806,725 bytes: 91 MB with `du -m` (MiB), 94.8 MB in SI units |
| Captions | burned in, plus a separate .srt | `out/backcast.srt`, 82 cues, byte for byte the same as render 4 |
| Poster | the intro card | `out/poster.png` is byte for byte the same as before |
| Other scenes | no change | Frames at 174 s (s18), 184 s (s20) and 238 s (s26) match render 4 exactly (PSNR inf) |
| Numbers | `vo/check_numbers.py` | 23 of 23 pass |

Stills of s19 (`out/stills/f5337.png` to `f5472.png`, `out/review/sheet-s19.png`):

- Frames 0 to 61: the technician walks on the concrete walk to the facade and through the entrance. The signal ticket, the radio call and the minimap show.
- Frame 62: cut to the step into the blue ring. The prompt "E: open evidence" shows.
- Frame 76 ("rooms"): a mark on the signal ticket.
- Frame 92 ("wait"): the evidence panel opens. The room turns green on the minimap, and the toast says "742 days lead time" (the same chain as s06). The callout "rooms that wait" arrives.

The s19 game footage has more detail (gravel, grass, trees), so the file grew by 3.9 MB. In SI units the margin to 95 MB is now 0.2 MB.
