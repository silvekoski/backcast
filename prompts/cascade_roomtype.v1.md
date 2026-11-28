Each line below is a CPV class (first 4 digits of a CPV code) with up to three example tender titles from Finnish universities, research institutes and hospitals.

For each CPV class, list the room types where the purchased goods are most likely used or installed. Use 1 to 3 values from this list only: {{room_types}}.

Rules:
- Give room types only. Do not give numbers or counts.
- Use "other" when the goods do not belong to a room (for example vehicles, software, consumables bought centrally).

Classes:
{{classes}}

Return JSON only: {"classes": [{"cpv_class": "3851", "room_types": ["cell_culture_lab", "imaging_suite"]}, ...]}
