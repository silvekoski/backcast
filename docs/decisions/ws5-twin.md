# ws5 part 2 decisions (3D twin page)

1. **Plain three.js, no React Three Fiber.** The engine is one class in `ui/src/twin/engine.ts`. It imports `three/webgpu`. `WebGPURenderer` uses WebGPU when the browser has it and WebGL 2 otherwise. The twin chunk loads only on the Buildings page (768 kB, 216 kB gzip).
2. **One canvas texture per floor.** Each floor canvas holds the paper, the room tints by state and the soft wall shadow. It also holds the item contact shadows, the ink and the room names. It is repainted only when a room state, the hover or the selection changes. The check `stats().floorTextures === floors` passes.
3. **Shadows are baked.** The wall shadow is the walls layer in black, blurred and offset toward the bottom left (the Stoa sheet-painter method). The sun light comes from the top right to match. A blurred square under the stack is the ground shadow. No shadow map is used, so the view stays light on laptops.
4. **Walls from the walls layer.** The walls image is sampled at one cell per 2 pixels. A cell with alpha above 100 is a wall. Runs per row merge down into boxes, and one `InstancedMesh` per floor draws them (2,690 boxes for the three Noodi floors). The same cell grid is the collision map in walk mode.
5. **Scale.** The plans have no scale (`meters_per_unit` is null). The twin uses 0.2 m per pixel, which makes the 7.2 m column grid about 36 px. It uses `meters_per_unit` when the export has it. Floors of different image sizes are centered on one another.
6. **Floors.** One floor shows with the floors under it at their real elevations. "All" spreads the floors apart (16% of the plan size per floor) so a 3D view shows each one. The start floor is the one with the most published tenders (floor 1 for Noodi).
7. **Camera.** `OrbitControls` with `zoomToCursor`. From above, the polar angle is locked at zero and a left drag pans. In 3D a left drag orbits and a right drag pans. A room panel shifts the projection with `setViewOffset`, so the scene centers in the free part of the view.
8. **Hit test.** On each frame the engine projects four plan points around the view target, solves the plan-to-screen homography and inverts it (Stoa studio method). The pointer maps to a plan point, and the smallest room that holds it wins. The check maps two room centroids back to the same rooms.
9. **Items.** Each item class has a recipe of boxes, cylinders and tori. The recipes cover the lab equipment, the microscopes, the instruments, the RF chamber and the cleanroom. They also cover benches, office furniture, IT racks, AV screens and the medical classes. The class `other` is a crate. Items show at 4 times real size in the overview and 1.25 times in walk mode, so they read from above.
10. **States.** Predicted is a transparent lavender ghost. Signal public is a faint body with blue edges. Tender published is solid with a pulsing blue accent and a halo on the floor. Awarded is solid with a green accent and an HTML label with the winner. An item with no date at all counts as predicted from the start.
11. **Replay range.** From the first dated fact (events and item dates) to the last one. The default date is the end of the range. With `autoplay=1` the date starts at the start of the range.
12. **Evidence.** The panel joins item `signal_ids` with `chains.json` and `cards.json`. The Noodi items cite `constr-*` signals that are in neither file, so the panel shows the ids and the dated, linked events from `events.json`. Events after the slider date are faded. A contract request asks for quotes in the twin export.
13. **WebGPU device loss.** Headless Chromium 157 on SwiftShader destroys a WebGPU device a few frames after it starts, even for a bare clear pass. The engine then rebuilds on WebGL 2. In that same headless run Chromium also refuses WebGL afterwards, so the page shows a clear error. For recordings, run headless Chromium without `--enable-unsafe-webgpu`. Then it uses WebGL 2 directly.
14. **Headless speed.** The WebGL 2 path on SwiftShader renders at about 4 frames per second. For smooth takes, drive time with Playwright `page.clock` and take one screenshot per step. Everything in the twin runs on `performance.now()` and `requestAnimationFrame`.
15. **Scripting.** URL: `#/buildings?b=<id>&mode=replay|room|walk|photo&t=YYYY-MM-DD&room=<room_id>&floor=all|1|2|3&autoplay=1&renderer=webgl`. `window.__twin` has `ready`, `backend`, `setDate`, `setMode`, `setFloor`, `setView("top"|"orbit")`, `flyTo`, `openRoom(roomId, tab)`, `playReplay(seconds)`, `walk(keyCodes, ms)`, `look(yaw, pitch)`, `roomAtScreen`, `screenOfRoom` and `stats()`. `floor` and the extra calls are additions to the brief, for the deck and the video.
16. **Building id.** `?b=`, then the route segment, then `meta.json` `default_building`, then the first id in `buildings/index.json`. `ui/public/data/buildings/index.json` is new: `["tuni-sahkotalo-noodi"]`.

## Copied code (for CREDITS.md)

- `ui/src/twin/homography.ts`: copied from `refs/junction-2026/stoa-desk-studio/src/app/hud/homography.ts`. MIT License, Copyright (c) 2026 Pixel Point. Only the `Point` import changed.
- Methods taken without copied code:
  - the tinted layer and the offset blurred wall shadow (`stoa-desk/src/features/desk/sheet-painter.ts`, MIT),
  - the smallest-room hit rule (`stoa-desk-studio`, MIT),
  - walk input, the interact key, the minimap and the controls overlay (`yard-simulation`). No yard-simulation code or asset is in the app.
- No 3D assets: every item is procedural.

## Issues for the lead

- **App.tsx crash on navigation.** `useEffect(() => window.scrollTo(0, 0), [path])` returns a Promise in Chromium 157 (`window.scrollTo` now returns a Promise). React calls the Promise as a cleanup on the next route change and throws "destroy is not a function". In dev it fails on the first render (StrictMode). Fix: `useEffect(() => { window.scrollTo(0, 0); }, [path]);`. I did not edit App.tsx because it is not in my brief.
- The ws7 smoke test opens each route in a new page, so it does not see this crash.

## Review fixes (twin area, 2026-11-29)

17. **Evidence per building.** `backcast export ui` now writes `buildings/<id>/signals.json` (the signals that the items cite) and `buildings/<id>/chains.json` (the chains to the item tenders). The Buildings page reads these two files and no longer loads `cards.json` and `chains.json` (2.4 MB). Every item signal id now resolves to a quote and a URL. The test is `engine/tests/test_ws5_twin_evidence.py`.
18. **Room chains.** A room shows only the chains to its own tender refs. A chain shows its accepted links once per quote, with the source link of each signal. A chain with no accepted link does not show. A tender, a published range and a chain after the slider date are hidden or faded with the tag "later".
19. **Hover and selection.** The outline of the hovered or selected room is a flat band on the wall tops (one reused mesh for each kind). A hover change does not repaint a floor canvas. The hovered room tip has its own React state, so a hover change does not render the whole twin again.
20. **Winner labels.** Only the selected floor shows labels (all floors in "All"). Items of one tender share one label. A label that covers another label moves up, at most four steps, and then hides.
21. **Framing.** Home and photo mode fit the projected corners of the visible floors into the free part of the view. Top and 3D on "All" frame the stack again. Leaving walk mode flies to the selected room or to the floor.
22. **Photo mode.** A plan attribution chip shows in the frame and in photo mode. The Photo button, the P key or a tap show "Exit photo mode (P or Esc)" for 2 s. A photo from the URL or from `__twin.setMode` has no hint, so the deck and video shots stay clean.
23. **Walk mode.** The ink is fainter in walk mode, and the floor texture uses the maximum anisotropy. The plans have about 5 px per metre and the Noodi wing has no interior walls in the walls layer. More detail needs new source data.
24. **Ready status.** Only the current engine sets the ready status. In dev, StrictMode disposed the first engine, and its ready promise opened walk mode on an engine without controls.

## Twin data fix (2026-11-29, second review)

25. **Playbook per item.** Every item cites the playbook whose rule predicts it. Room-map items, department-rule items and tender items use `pb-k3-construction-fitout`. An item with an item-specific grant uses `pb-k7-grant-names-instrument`. The test `test_ws5_twin_data.py` runs each trigger on a cited signal.
26. **State dates.** `predicted_at` is the first construction signal of the room. That is the zoning plan (2023-06-30) for Noodi and the construction start release (2024-05-07) for the renovated wings. `signal_public` is the date of an item-specific signal after `predicted_at`, or null. So the ghost shows from `predicted_at` to the next state.
27. **Item-specific signals.** Two sources count. The first is an accepted chain link to the item tender that is not a construction signal (RF chamber: grant `rfi:81970`, 2024-12-02). The second is a Tampere grant that names an instrument class and the room programme word (K6). This gives a new item: the X-ray micro-CT of grant `rfi:86344` (2025-11-20) in the Noodi floor 2 room (Material Science). The room placement is an inference from the programme word.
28. **Supplier match.** `desk.profiles.product_match` runs per item and supplier. A match counts only when the line has the item class and the score is at least `MIN_MATCH`. 21 of 54 items have a match (Zeiss microscopes and micro-CT, Waldner fume hoods, glove boxes and lab furniture).
29. **Evidence.** `TwinEvent` has no quote field, so the JSON has none. `build()` now writes `signals.json` and `chains.json` after `items.json`, so every cited id resolves. The Facts panel shows the quote of the signal with the same URL as an event.
30. **Windows per class.** A window is the construction start release plus the lag range of the room map examples for that class (5 or more examples). Other classes use the `pb-k3-construction-fitout` window (120 to 1,100 days). The Noodi biosafety tender (2026-05-19) falls after its class window (end 2026-03-02).
31. **Room types and height.** A wing typed `other` or `office` takes the type of the first programme word of its department: A-siipi is a workshop (Fablabs) and F-siipi is an electron microscopy room (Mikroskopiakeskus). SF212A is 5.5 m high. The RF tender gives the available space as "7.8 m x 6.15 m x 5.5 m". The other rooms keep 3.2 m, because no section drawing is read.
32. **Two more tenders.** "Noodin laboratoriokalusteiden hankinta" (lab furniture, 2025-12-23) and the lab washers (2026-03-17) now match rooms. No Noodi tender is unmatched.

Open for the lead: `engine.ts` draws walls with `WALL_H = 3.0` from one walls layer per floor. It does not read `room.height_m`.
