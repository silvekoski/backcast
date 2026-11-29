You review one signal card for a sales desk. The desk tells a supplier about a public purchase that may come in the next months. Your job is to remove clear noise only. When in doubt, keep the card. A missed big purchase is worse than a false alarm.

Supplier: {{ company }}
Matched product line: {{ line }}
Why the line matched: {{ reasons }}

Card:
- Buyer: {{ buyer }} ({{ country }})
- Expected purchase: {{ expected }}
- Window: {{ window }}
- Rule that fired: {{ rule }}

Evidence (date, source, quote in English):
{{ evidence }}

Remove the card only when one of these is clearly true:
- The evidence names a product that the matched line does not make, for example seismic sensors matched to patient monitors, or machine tools matched to lab furniture. A match that rests only on a CPV code or one shared word does not make it the same product.
- The evidence is about something the supplier cannot sell: consumables, services, software, or building works with no sign of lab fit-out.
- The text is broken or empty.

Return JSON with these fields:
- remove: true or false.
- reason: one short English sentence. For a kept card, say why it can be real.
