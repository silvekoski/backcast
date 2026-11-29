# ws5-seg: floor-plan segmentation model and the building look

## Model

- The project owner supplied the model: a U-Net with a ResNet-34 encoder (segmentation-models-pytorch). It has 4 output channels and a canonical scale of 59.06 px per metre.
- The file is at `data/models/floorplan-seg.pt` (git-ignored, 47 MB). We load it only with `torch.load(path, map_location="cpu", weights_only=True)`. The pickle holds plain tensors only.
- The decoder channel sizes come from the shapes in the state dict (256, 128, 64, 32, 16). The class count comes from `segmentation_head.0.weight` (4).
- The channel order follows the order of the checkpoint metrics: interior, wall, boundary, opening. The loss is BCE plus Dice, so each channel gets a sigmoid.
- The overlays confirm the order: channel 1 follows the wall lines and channel 3 sits in the wall gaps.
- Checkpoint metrics (owner validation set, step 17600): IoU interior 0.990, wall 0.935, boundary 0.762, opening 0.912. BCE 0.013, Dice loss 0.086.
- Packages: `torch` and `segmentation-models-pytorch`. They are not in pyproject.toml. Run the step with `uv run --with torch --with segmentation-models-pytorch`.

## Inference

- Script: `engine/backcast/cascade/segment.py`. Input: the plan pages `plan_f1.png` to `plan_f3.png`. Scale: `meters_per_unit`, else 0.2 m per pixel (docs/decisions/ws5.md).
- We run the model at half the canonical scale (29.5 px per metre, the plan pixels times 5.9). Reason: at the full scale a 300 x 300 px crop took 36 s on the CPU (about 6 minutes per floor). The full scale also marked more of the column grid lines as walls. Half scale took 8 s for the same crop.
- Normalisation: ImageNet mean and standard deviation (the smp default for resnet34). Tiles of 1024 px with 64 px overlap. A test checks that the tiles stitch back to one pass.
- Back to plan pixels: a plan pixel is a wall when more than 16 % of its model pixels are walls. This keeps the thin walls. Wall specks under 6 plan pixels go away.

## What the twin gets

- `walls_f*.png`: (model walls inside the wing polygons) plus (the old outline walls), minus the model openings. The old layers stay as `walls_f*.ink.png`.
- Why the wing clip: the plans are 1976 scans at about 5 px per metre. The model also marks the column grid lines that cross the whole sheet, also on the lawn. Inside the wings most of those lines fall on real partitions.
- Why the old outline stays: the model walls have small breaks. The twin finds the inside of the building with a flood fill from the plan edge.
- Without a closed outline, that fill leaks, and the game loses its floor mask and minimap.
- The openings cut real gaps in the walls, so doors in the plan are gaps in the twin.
- The twin raises walls from the wall layer only. So Replay, Room, Photo and the game all get the same walls.
- Straight walls: the twin raises one box per run of wall cells, so a ragged mask gives stair-step walls. So `straighten()` turns the mask into straight bars first.
- `straighten()` keeps the horizontal and vertical runs of 6 px or more (a morphological opening). Each run becomes one bar of 2 px (0.4 m) on its centre line.
- Each bar runs on by 1 px at both ends to close the corners. The plans are axis-aligned, so the snap is to 0 and 90 degrees only.
- The new Noodi part is not on the 1976 sheet. Its room box becomes its outer wall.
- Clean floor: the floor shows only inside the building outline, in the light kit paper color. The scan shows at 16 % (10 % in the game). The sheet frame slab is hidden.
- `openings_f*.png` and `interior_f*.png` are written for reference. The twin does not read them.

## Building look in the game

- Storey height 3.6 m, from the floor elevations in building.json. The game scales the 3.0 m walls to 3.6 m, so each floor meets the next one. Replay and Room keep 3.0 m walls under the 0.5 m slabs.
- Outside, the game shows all floors and a roof on the top floor walls. The roof has the shape of the top floor outline.
- Inside, the floors above the player hide, so the camera can see the player.
- Facade faces have mid grey concrete. Each storey has one window band from 0.9 m to 2.7 m. A mullion stands every 1.6 m.
- The ground floor facade has a dark plinth. The upper floors have a slab edge band. Interior walls are pale.
- Entrances: the engine cuts gaps of 4 m in the ground floor walls. Each gap gets a lintel at a height of 2.6 m, with the blue kit canopy under it.
