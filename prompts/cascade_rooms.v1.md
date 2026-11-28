You read a scanned architectural floor plan. Floor number: {{floor}}.

Context: {{context}}

Image 1 is the floor plan. Image 2 (if present) is a key diagram from the building owner. It shows the wing letters of the building as seen from above, in the same orientation as the plan.

Task: find each building wing that is drawn on image 1, and return one polygon per wing.

Rules:
- Coordinates are normalized to image 1: x from 0 (left edge) to 1 (right edge), y from 0 (top edge) to 1 (bottom edge).
- A polygon follows the outer walls of the wing. Use 4 corners for a rectangular wing. List corners clockwise from the top-left corner.
- Do not draw courtyards, open yards, or the structural grid lines outside the building.
- `label`: the wing letter from the key diagram (for example "F" or "C"). If a wing has no letter in the key diagram, use the text written on the plan, or "unlabeled".
- `room_type`: one value from this list: bsl2_lab, cell_culture_lab, chemistry_lab, cleanroom, imaging_suite, electron_microscopy_room, rf_lab, operating_room, patient_room, lecture_hall, seminar_room, office, open_office, silent_room, workshop, storage, technical_room, corridor, other. Choose from what the plan shows (for example rows of seats give lecture_hall, small cells along a corridor give office). Use "other" if you cannot tell.
- `area_m2`: only if a number with m2 is written on the plan for that wing, else null.
- `department`: only if a department is written on the plan, else null.
- Do not invent wings that are not drawn. Wings do not overlap.

Return JSON only: {"rooms": [{"label": ..., "polygon": [[x, y], ...], "room_type": ..., "area_m2": null, "department": null}, ...]}
