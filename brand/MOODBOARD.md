# Backcast moodboard

We found these references on Cosmos (cosmos.so) on 2026-11-29. We used the public search pages without a sign-in. The screenshots are in `brand/inspiration/` (git ignores that folder). `brand/inspiration/sources.tsv` has the file name, the search term, the source URL and the credit line.

Rules for use:

- These images are inspiration only. Never put a Cosmos image, a crop of one, or a close copy of one in a deliverable.
- Every deliverable uses the ui-starter-kit look (`brand/tokens.json`) and the project logos (`brand/backcast.svg`, `brand/backcast-logo.txt`) as they are.
- We take layout, composition, motion and lighting ideas. We do not take colors from these images. The colors come from the kit.

## References

### Search: "isometric floor plan"

| File | Source | Credit | What we take |
|---|---|---|---|
| 01.png | https://www.cosmos.so/e/1943755693 | Toffu Co, "Axonometric Cad Home Furniture" | Layout and lighting. A whole floor drawn as one isometric line drawing in one blue ink on white, with no shading. This is the default look of the twin from above: kit foreground lines, `#4a90f0` for the selected room. |
| 02.png | https://www.cosmos.so/e/848201020 | anaelizammotta | Composition. The 3D floor floats above its own 2D plan, with dashed drop lines between them. Use this for the "plan becomes model" moment in the video and on the "Backcast in one picture" slide. |
| 03.png | https://www.cosmos.so/e/1970031565 | Dalia Nomeisky | Composition and motion. A tall frame with one 3D room on top and the flat plan below it. Animate the walls up from the plan, then separate the two layers. |
| 04.png | https://www.cosmos.so/e/1553329501 | patrizialechner | Lighting. A white cut-away model with soft ambient shadows, where one room has a single colored volume. Our twin: all rooms neutral, the predicted room in the accent. |

### Search: "architectural axonometric"

| File | Source | Credit | What we take |
|---|---|---|---|
| 05.png | https://www.cosmos.so/e/730998298 | Palette Academy | Composition. One building in warm detail inside a grey context of plain massing blocks. Use it for the cover: the target building in color, the campus around it as grey blocks. |
| 06.png | https://www.cosmos.so/e/284931629 | Katharina | Lighting and scale. A light isometric office with small people and furniture, flat soft shadows and a few accent colors. Use it for the room close-ups in the walk-through. |
| 07.png | https://www.cosmos.so/e/1043537513 | Dirk Denison Architects | Layout. An exploded axonometric with thin leader lines and short labels on the right. Use it for the playbook chain: one layer per signal, one label per layer. |
| 08.png | https://www.cosmos.so/e/144503747 | valentinelandsheere | Layout and type. A one-color line drawing on a pale ground with a small italic caption in a corner. Use the corner caption pattern with Newsreader italic for slide footnotes. |

### Search: "soft UI lavender"

| File | Source | Credit | What we take |
|---|---|---|---|
| 09.png | https://www.cosmos.so/e/326966737 | Marcin G | Layout for the cover and title slides. A white card, a soft lavender gradient block in the top half, a large title in the bottom left, small details below. |
| 10.png | https://www.cosmos.so/e/185962073 | ysf | Layout. Small dashboard cards on a lavender wash with even gaps. This matches the kit body wash. Use it for the funnel and cost slide. |
| 11.png | https://www.cosmos.so/e/347630993 | Julius Koroll | Lighting. Soft 3D controls with glow on a light gradient. Use it as the model for the kit `glow` cards in the deck. Do not take the pink tones. |

### Search: "data timeline"

| File | Source | Credit | What we take |
|---|---|---|---|
| 12.png | https://www.cosmos.so/e/1008578790 | enrico.t | Layout. Small multiples with thin strokes, small labels and wide margins. Use it for the backtest results and the lead time charts. |
| 13.png | https://www.cosmos.so/e/763774747 | Pitchform | Layout for key numbers. One large number, a short label under it, a small chart beside it. Use it for the close of the video and the proof slide. |
| 14.png | https://www.cosmos.so/e/476893989 | Visual Journal | Motion and layout. A day strip with one active date and short bars under it. Use it for the time slider: signal dates as ticks, the tender date as the end tick. |

### Search: "minimal 3D interior"

| File | Source | Credit | What we take |
|---|---|---|---|
| 15.png | https://www.cosmos.so/e/649778012 | Minh Pham | Composition and lighting. One cut-away room as a small diorama on a flat pale ground, with a warm key light from one side. Use it for the room click close-up and the photo mode render. |
| 16.png | https://www.cosmos.so/e/11100097 | cranio | Lighting. Hard sun from a high window that casts long soft-edged shadows on grey walls. Use one directional light with a cast shadow in the twin. |
| 17.png | https://www.cosmos.so/e/233411339 | king architecture + interiors | Lighting and camera. A white corridor view at eye height with daylight from the side. Use it for the walk-through camera height and the light level. |

### Search: "product launch video frames"

| File | Source | Credit | What we take |
|---|---|---|---|
| 18.png, 18b.png | https://www.cosmos.so/e/12989703 | AB Babaei | Motion. A tilted app page, then a hard zoom into one line of text with a highlight on a phrase. Use it to land each quoted source in the video: zoom to the quote, highlight it in the accent. |
| 19.png, 19b.png | https://www.cosmos.so/e/1066659949 | arthurpetrillo | Motion. A small mark opens into a ring of frames, then the ring fans out into a row. Use it for "the factory": many tenders become many playbooks. Do not use it for the logo. |
| 20.png | https://www.cosmos.so/e/1976150123 | Stradivarius | Layout. Three rounded frames stacked in a column with even gaps. Use it to show three UI pages at the same time in the video. |

## Direction

### Video

- White and lavender frames from the kit. One accent color, `#4a90f0`, for the thing the voice talks about.
- Each scene starts from a quiet frame and adds one element on its spoken word (refs 13, 18).
- Quotes from sources arrive as a zoom into the real page, with the quote highlighted (ref 18).
- The plan to model moment: the 2D floor plan lies flat and the walls rise. Then the model lifts off the plan with dashed drop lines (refs 02, 03).
- Key numbers: one large JetBrains Mono number with a short Inter label under it (ref 13).
- The intro and the end card use `brand/backcast.svg` on white with the kit wash. No new logo motion that changes the mark.

### Deck

- 1920x1080 white slides with the kit wash at the top. Fredoka for slide titles, Inter for body text, JetBrains Mono for numbers.
- Charts follow refs 12 and 13: thin strokes, small labels, wide margins, one accent series.
- The playbook chain slide is an exploded stack with one label per layer (ref 07).
- Cards use the kit `glow-soft`. One `glow` card per slide at most (ref 11).
- Footnotes and sources in Newsreader italic, small, in a corner (ref 08).

### Cover (1600x1200) and social image (1280x640)

- Layout from ref 09: a white card on the kit wash with the twin render in the top part.
- The title "Backcast" in Fredoka in the bottom left, with the tagline under it.
- The twin render follows ref 05: the target building in the accent and warm neutrals, the context as plain grey-lavender blocks.
- One key number in JetBrains Mono, in the bottom right, with a short label.
- The SVG logo in the top left. Check that the title and the number read at 400x300.

### 3D twin

- The view from above is a clean isometric line drawing in the kit foreground color, with no texture (ref 01).
- Rooms are neutral white volumes with soft ambient shadow. The selected or predicted room fills with `#4a90f0` at low opacity (ref 04).
- One directional light with a soft cast shadow, from one side (refs 15, 16).
- The walk-through camera stays at eye height with daylight from the side (ref 17).
- Room facts open in a kit card next to the room, with a thin leader line (ref 07).
