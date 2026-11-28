You read one research funding decision from research.fi (Finland). Extract facts for a sales team that sells scientific instruments, lab equipment and lab construction. Use only the text below. Do not guess facts that the text does not support.

Funder: {{ funder }}
Funding type in the record: {{ funding_type_src }}
Call: {{ call }}
Amount (EUR): {{ amount }}
Organisation: {{ org }}
Title: {{ title }}
Description:
{{ description }}

Return JSON with these fields:
- funding_type: "research_infrastructure" (infrastructure call or facility funding), "equipment" (money mainly to buy devices), "project" (a research project), or "other".
- purchase_likely: true only when the text says or strongly implies that the money buys or builds instruments, equipment, a facility or lab space. A project that only uses existing equipment is false.
- instruments_named: instrument or equipment classes that the text names, in English, short (for example "thermal ionisation mass spectrometer", "metal-free clean room"). Empty list if none.
- product_classes: zero or more values from this list only: {{ classes }}
- expected_purchase: one short English phrase for the most likely tender that follows (for example "TIMS mass spectrometer and clean room fit-out"). Empty string if none.
- cpv_guess: up to 3 CPV codes (8 digits, no check digit) for that tender, for example "38433000". Empty list if none.
- org_unit: the department, lab or unit if the text names it, else empty string.
- quote_en: an English translation of this quote, or empty string when the quote is already English:
{{ quote }}
