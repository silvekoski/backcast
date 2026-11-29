# ws5 game decisions (field shift in Walk mode)

The user asked for a demo more like yard-simulation and nightshift. Walk mode (`#/buildings?mode=walk`) is now a third-person "field shift" game on the real Sähkötalo and Noodi plans. Each mechanic shows one part of Backcast.

| Game mechanic | Backcast part | Data |
|---|---|---|
| Signal ticket (top left) | A prediction: the items, the buyer, the room, the window and the playbook | `items.json`, `playbooks.json` |
| Radio call (top centre) | A new public signal: source, public date, quote in English | chain signals in `buildings/<id>/chains.json` and `signals.json` |
| Blue ring in the ticket room | The evidence chain behind the tender (the Facts panel) | `chains.json`, `events.json` |
| Toast after the ring | Signal date, tender date, lead time, window check | `chains.json` `earliest_lead_days`, item window |
| Twin date | Moves forward to the signal, then to the tender, then to the end | item timelines |
| Minimap | Rooms colored by state, the ticket marker and its distance | room states |
| Win card | The supplier brief and three backtest numbers | `cards.json`, `backtest.json` |

## Decisions

1. **Tickets come from the data.** A ticket is a building chain with accepted links (`ui/src/twin/tickets.ts`). For Noodi that gives the three tenders: biosafety cabinets (`ted:FI:340043-2026`), incubators (`ted:FI:448371-2026`) and the RF chamber (`ted:FI:420958-2026`). The fourth chain has no accepted link. The tickets go by floor, then by tender date. So the two floor 1 tickets come first, and the RF chamber on floor 2 comes last.
2. **Radio signals.** Each radio call reads a signal that no earlier ticket read. An item-specific signal (not a construction signal) goes first. This gives the construction start news (2024-05-07), the roof height news (2025-10-28) and the FUWIRI grant (2024-12-02).
3. **Ticket window.** The window is the window of the ring item, not of all items of the tender. The biosafety cabinet window ends 2026-03-02, so the toast says that the tender came after the window. This matches decision 30 of ws5-twin.
4. **The player is the instrument supplier.** The win card shows the best-ranked card with a brief for the building buyer and `sup-instruments`. For Noodi that is "Confocal laser scanning microscopes at University of Tampere" (rank 3). It shows roles only, no names. `cards.json` (2.3 MB) loads in the background when the game starts, and the rest of the twin does not need it.
5. **Headline numbers.** The win card shows `overall.median_lead_days` (471 days), `overall.precision` (66.3 %) and `overall.hits` (55) from `backtest.json`.
6. **Building outline.** A flood fill from the plan edge finds the cells inside the building (`insideMask` in `model.ts`). The walls grow by 3 cells for the fill, so small breaks in the outer wall do not leak. The inside cells next to the outside become a closed facade. In the game, the floor canvas is cut to the outline, so the campus ground shows around the building.
7. **Entrances.** The ground floor gets four 4 m gaps (`cutDoors`). They are on the row and the column through the centroid of the largest ground floor room (Noodi). A concrete walk and a blue canopy mark each entrance. The overview shows the facade and the gaps too.
8. **Campus.** A lawn (a small noise canvas), an asphalt forecourt 12 m wide and concrete walks to the doors. 70 spruces stand on the lawn at seeded places. They also block the player in the nav grid. The campus reaches 45 m beyond the plan.
9. **No shadow maps.** The player has a blob shadow. The flashlight is a spot light. The floors switch to a lit material in the game, so night darkens them and the flashlight shows on them.
10. **Sky.** A gradient dome with vertex colors, zenith to horizon, for day and night, and 900 star points at night. The `SkyMesh` addon was too bright without tone mapping, so it is not used.
11. **Navigation.** One grid per floor at the wall cell size (0.4 m). The ground floor grid has a 45 m margin. Upper floors end at the building outline. Movement slides along the walls. Solid items (tender or awarded) block, ghost items do not.
12. **Lift.** One lift spot is free on all floors and stands next to the first ticket ring on an upper floor. On the ground floor, the spawn must reach it. A breadth-first search checks this. The lavender ring goes to the floor of the open ticket, else to the next floor. The lift ring keeps at least two ring radii plus 0.3 m from every ticket ring, so the two rings never overlap. After a ride, the lift stays off until the player steps out of its ring. Before the review fix it turned on again in the same frame, so a player who stood still rode up and down without end.
13. **Rings.** A ring opens after 0.8 s of standing still in it, as in yard-simulation. E opens it at once. A closed ticket ring turns green and still opens its evidence. The old room rings of Walk mode are gone.
14. **Scripted walks.** `walkTo` finds a path with a breadth-first search and shortens it by line of sight. It moves by real time, so a take has the same length at 4 fps and at 60 fps. A path to another floor goes through the lift.
15. **Full window.** Walk mode fills the window, as photo mode does. The mode bar, the floor buttons, the legend and the time strip hide. "Leave" goes back to Replay. Progress stays when the user leaves and comes back.
16. **Software renderers.** After 5 frames under 10 fps, the trees hide. Headless SwiftShader runs at 2 to 4 fps. With the GPU flags of `video/rec/helpers.mjs`, the game runs at about 59 fps.
17. **No sound and no van.** Sound and the van were optional. Both are cut, so M (mute) has no function.
18. **Assets.** `ui/public/game/` holds 3.3 MB: the technician (1.8 MB, MIT), the spruce (0.8 MB, CC BY 4.0) and two 1024 px textures (CC0). See CREDITS.md.
19. **Camera on foot.** The mouse alone turns the follow camera, as in both reference games. Their chase behind the heading is for the van and the helicopter only. The chase made S, A and D walk in circles, so it now runs only during a scripted `walkTo`. The left and right arrow keys turn the view, so a player without a mouse can still turn. W, S and the up and down arrows move.
20. **Start view.** The camera starts straight behind the player, so the first W walks to the door. The old three-quarter view sent the first W into the facade.
21. **Spruce needles.** The needle material follows `refs/nightshift/src/forest.ts`: a color node from the map, an opacity node of the map alpha times 2.5, an alpha test at 0.5 and two sides. The color node is needed. Without it, the map alpha multiplies in a second time, and the trees showed as bare poles. The needle map is dark olive, so its color is lifted by 2.4 (nightshift adds snow). Alpha to coverage is off: the canvas is transparent over the page, so it showed white specks.
22. **Walls in the game.** In Walk mode, the walls get a node material: a pale concrete tone with grain from the shipped concrete texture, a dark cap on top, and a band of windows on the facade faces. A face is facade when a point 0.6 m out from it is outside the building outline or off the plan. Replay, Room and Photo keep the plain lilac walls. The Twin bundle grows by about 90 kB (25 kB gzipped), because any TSL import keeps the whole TSL namespace.
23. **Evidence from a ring.** The Facts panel puts the chain to the focused item's tender first in the Evidence tab, with a glow. Before, the chain came after about 15 timeline events. The panel remounts per room and item, so it opens at the top.
24. **HUD at small widths.** Under 1536 px, the prompt and the toast sit above the key hints, which they covered at 1280 px. On the minimap, a distance label near the centre moves away from the centre, so it never covers the player arrow.
25. **Credits in the game.** The F1 controls card in Walk mode names the 3D assets and their licenses (spruce CC BY 4.0, technician MIT, textures CC0). The About page is not in the ws5 scope.

## Scripting

`window.__twin.game` has `start()`, `teleport(roomId)`, `walkTo(roomId, seconds)`, `setNight(on)` and `state()`. `walkTo` goes to the ring of the open ticket in that room, else to the room center. `state()` returns the floor, the position, `outside`, `night`, `flashlight`, `ring`, the tickets with `done`, `active`, `won` and the twin date. The old calls `walk(keys, ms)` and `look(yaw, pitch)` drive the player and the follow camera.

## Checks

- `bun src/twin/model.check.ts` (from `ui/`): new checks for the outline, the doors and the three tickets from the real export.
- `node src/twin/game-shots.mjs <baseUrl>`: a scripted shift through the three tickets with screenshots in `/tmp/game-shots/` and no console errors.
- `node src/twin/shots.mjs <baseUrl>`: the walk part now walks into the first ticket ring with `game.walkTo`, then checks the evidence and the E key.

## Open for the lead

- The video take `R11-twin-walk` (`video/rec/takes.mjs`) opens Walk mode. It now starts outside the building in the game HUD. The take still runs, but the shot is different. A new take can use `__twin.game.walkTo`.
- The plans have about 5 px per metre, so the walls are coarse boxes and the Noodi wing is one large hall.
- The About page credits (`ui/src/pages/About.tsx`) do not name the game assets. The F1 card in the game does. A line for About: 3D game assets: "Spruce" by randum (CC BY 4.0), Microsoft Rocketbox technician (MIT), Poly Haven textures (CC0).
- The Twin bundle is now about 1015 kB (288 kB gzipped). The wall and needle node materials add about 90 kB of it (decision 22).
