# Credits

## Code and design

| What | Source | License | How I use it |
|---|---|---|---|
| ui-starter-kit | github.com/silvekoski/ui-starter-kit | MIT | Design system, components and charts of the UI, the deck and the cover. Copied and changed. |
| Remotion video template | github.com/henrikkvamme/junction-2026 (`.claude/skills/remotion-video`) | see the repository | Method and project structure for the video. |
| controlane video | github.com/silvekoski/controlane (`video/`) | see the repository | Beat structure, voice timing and stills review. Method only. |
| yard-simulation | github.com/silvekoski/yard-simulation | see the repository (same author as Backcast) | The field shift game in Walk mode (`ui/src/twin/game.ts`, `GameHud.tsx`). Adapted code: the round minimap that turns with the camera (`src/minimap.ts`), the HUD layout with the ticket, the radio call that types out and the toasts (`src/hud.ts`), the day and night colors (`src/sky.ts`), the controls table and the ring that opens after 0.8 s of standing still. |
| nightshift | github.com/silvekoski/nightshift | see the repository (same author as Backcast) | Adapted code in `ui/src/twin/game.ts`: the technician animation blend of idle, walk and run (`src/player.ts`), the follow camera with mouse look and the chase yaw (`src/follow-camera.ts`), the flashlight spot light. |
| Stoa desk studio | github.com/henrikkvamme/junction-2026 (`stoa-desk-studio`) | MIT, Copyright (c) 2026 Pixel Point | `ui/src/twin/homography.ts` is copied from `src/app/hud/homography.ts`. Only the `Point` import changed. The smallest-room hit rule of the twin follows the same project (method only). |
| Stoa desk and drawings | github.com/henrikkvamme/junction-2026 (`stoa-desk`, `stoa-drawings`) | no license file | Method only: the ink and walls layers and the offset blurred wall shadow. No code copied. |
| three.js | threejs.org | MIT | 3D twin. |
| React, Vite, Tailwind CSS, Radix | react.dev, vite.dev, tailwindcss.com, radix-ui.com | MIT | UI framework, through the ui-starter-kit. |
| Untitled UI icons | untitledui.com (`@untitledui/icons`) | MIT | Icons in the UI. |
| Remotion | remotion.dev | Remotion license | Video rendering. |

## Libraries

| Package | License | Use |
|---|---|---|
| DuckDB, PyArrow | MIT, Apache-2.0 | Tables in Parquet files and SQL over them. |
| Pydantic, Typer, Rich, PyYAML, jsonschema | MIT | Models, CLI, terminal tables, playbook files. |
| httpx, BeautifulSoup, lxml, feedparser | BSD-3-Clause, MIT, BSD-3-Clause, BSD-2-Clause | Connectors and page text. |
| PyMuPDF | GNU AGPL-3.0 or Artifex commercial license | PDF text and floor plan images of planning documents, case sources and papers. The Backcast code is MIT, and PyMuPDF keeps its own license. A product that bundles Backcast with PyMuPDF must follow the AGPL-3.0 or use the commercial license. |
| Unidecode | GPL-2.0 or later | Plain ASCII forms of names for matching. |
| mcp (Model Context Protocol SDK), FastAPI, Uvicorn | MIT, MIT, BSD-3-Clause | MCP server and read API. |
| NumPy, SciPy, RapidFuzz, OpenCV (headless), Pillow, python-dotenv, pytz | BSD-3-Clause, BSD-3-Clause, MIT, Apache-2.0, MIT-CMU, BSD-3-Clause, MIT | Statistics, fuzzy matching, floor plan images, settings. |
| pytest | MIT | Tests. |
| @react-three/fiber, @react-three/drei | MIT | 3D twin in React. |
| react-markdown, class-variance-authority, clsx, tailwind-merge | MIT, Apache-2.0, MIT, MIT | Playbook notes and UI styles. |
| Fontsource packages of the four fonts | SIL Open Font License | Fonts in the UI and the video. |
| Playwright | Apache-2.0 | Screen recordings for the video. |
| TypeScript | Apache-2.0 | UI and video code. |

## Data

| Source | License or terms | Use |
|---|---|---|
| Viran PromptHack 05 dataset (`viran-ai/win-before-the-tender-drops`) | Hackathon and research use. No outreach with personal data. | Notices, documents, backtest. Buyer contacts are not exported or used. |
| TED, Publications Office of the EU (api.ted.europa.eu) | Commission reuse policy | Older notices, deep cases, hit checks. |
| research.fi (Finnish research funding decisions) | CC BY 4.0 | Infrastructure grants. |
| CORDIS (EU research projects) | EU open data, reuse with attribution | EU projects. |
| OpenAlex | CC0 | Papers, institutions, instruments in methods sections. |
| PubMed Central (open access subset) | per article license (CC or public domain only) | Methods and acknowledgment sections. |
| Pirkanmaa wellbeing services county, public minutes | public documents | Purchase decisions and contract terminations. |
| City of Tampere, zoning plan 8757 documents | public planning documents, no open license stated | Floor plans of Sähkötalo (plans 1976) and the Noodi zone diagrams. Used for research and the demo, with attribution. |
| Tampere University news pages | public pages | Noodi construction announcements. |
| Research Council of Finland (aka.fi) | public press releases and roadmap pages | The forward list of the Finnish research infrastructure roadmap 2025 to 2028. |
| National procurement portals (Hilma, Doffin, Mercell and others) | public notice pages | Notices of the PromptHack 05 dataset. The signal cards and the deep cases link to them. |
| Europe PMC (open access full text) | per article license (CC or public domain only) | Full text XML of 102 papers, for the methods and acknowledgment sections. |
| Supplier websites (zeiss.com, waldner.de, philips.co.uk) | public pages | First drafts of the three supplier profiles in `suppliers/`. |
| Viran challenge brief and slides (prompthack.aaltoes.com, PromptHack 05) | challenge material | The two context facts "77 days" and "1 in 4" in the video, the deck and the description. Exact text in `docs/sources/viran-brief.md`. |

## Logos in the video

The video shows these logos small, unmodified and only as credits. They are on the intro card ("Built for the Viran challenge at PromptHack 05") and the end card. The Hugging Face logo is also in the "Data from" strip of scene s10. They do not show endorsement. The files are in `video/public/logos/credits/`. I downloaded them on 29 November 2026.

| Logo | Source URL (owner's own site) | Usage terms | In the video |
|---|---|---|---|
| Viran wordmark | https://viran.ai/brand/logo-typo.svg (the header logo of viran.ai) | viran.ai publishes no logo terms that I found. I use it as the credit of the challenge sponsor, unmodified. | Intro card, end card |
| PromptHack mark (chevron) | https://prompthack.aaltoes.com/icon.svg | The site wordmark is styled text, not a file. So the mark is the file, and "PromptHack 05" is plain text. The site publishes no logo terms that I found. | Intro card, end card |
| Hugging Face logo with title | https://huggingface.co/datasets/huggingface/brand-assets/resolve/main/hf-logo-with-title.svg, from https://huggingface.co/brand | The brand page says: "Download the official Hugging Face brand assets to use in your projects." | "Data from" strip (s10, end card) |

These sources show as names in text, with no logo:

- **TED and CORDIS (Publications Office of the EU).** The copyright notice of the Publications Office excludes logos from its general reuse permission: https://op.europa.eu/en/web/about-us/legal-notices/publications-office-of-the-european-union-copyright
- **research.fi.** The site did not load for my client, so I found no official logo file or terms.
- **OpenAlex.** The brand page (https://openalex.org/brand) blocks automated clients, so I could not read its terms.
- **Aaltoes.** The PromptHack site names Aaltoes in text only. I show no Aaltoes logo.

## 3D models and textures

| What | Source | License | Use |
|---|---|---|---|
| Technician (`ui/public/game/technician.glb`) | Microsoft Rocketbox `Construction_Male_01` and its clips, as built in github.com/silvekoski/nightshift | MIT, Copyright (c) 2020 Microsoft. The license file is `ui/public/game/LICENSE-Rocketbox.md`. | The player of the field shift game. |
| Spruce (`ui/public/game/spruce.glb`) | "Spruce" by randum (sketchfab.com/randum), sketchfab.com/3d-models/spruce-7505b872dd6a447ea698efc1ab2d8f8f, decimated in github.com/silvekoski/nightshift | CC BY 4.0 | The trees on the campus ground. |
| `asphalt_02` and `concrete_floor_01` (`ui/public/game/*_diff_1k.jpg`) | Poly Haven (polyhaven.com/a/asphalt_02, polyhaven.com/a/concrete_floor_01), from github.com/silvekoski/yard-simulation, shrunk to 1024 px | CC0 1.0 | The forecourt and the walks to the entrances. |

## Models

| What | Source | License | Use |
|---|---|---|---|
| Floor-plan segmentation model (U-Net, ResNet-34 encoder) supplied by the project owner | `data/models/floorplan-seg.pt`, not in git. It runs with segmentation-models-pytorch (MIT) and PyTorch (BSD-3-Clause). | Supplied for this project | The wall, opening and interior layers of the twin (`engine/backcast/cascade/segment.py`). |

## Fonts

Inter, Fredoka, JetBrains Mono and Newsreader, all under the SIL Open Font License.

## Voice and sound

Voice, sound effects and music of the video: ElevenLabs.
