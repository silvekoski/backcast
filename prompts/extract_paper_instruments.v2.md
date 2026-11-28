You read snippets from a research paper. Extract facts that a scientific instrument supplier can use. Use only the text below. Do not guess. Think briefly and answer directly.

Paper: {{title}} ({{year}})
Author affiliations: {{affiliations}}

Methods sentences that name instruments:
{{methods}}

Acknowledgments and funding:
{{ack}}

Abstract:
{{abstract}}

Return JSON with these fields:

- instruments: each laboratory or clinical instrument that the authors used. Skip reagents, kits, antibodies, software and consumables. For each one give:
  - brand: the manufacturer as written (for example "Nikon", "Carl Zeiss", "Thermo Scientific"), or null.
  - model: the model name as written (for example "Eclipse Ti2-E", "LSM 880", "Orbitrap Exploris 480"), or null.
  - instrument_class: one value from the allowed list. A widefield, inverted, stereo or high-content microscope is "light_microscope". Confocal, spinning disk, two-photon and super-resolution microscopes are "confocal_microscope". A plate reader or spectrophotometer is "spectrometer". Use "other" when nothing fits.
  - facility: the core facility, imaging centre or lab that runs the instrument if the text names it, else null.
  - quote: the exact sentence from the methods sentences or the abstract that names the instrument. Copy it character for character.
- grants: each funder in the acknowledgments. Give the funder name, the grant number exactly as written (or null) and the program name (or null). Examples of program names are "Horizon 2020" and "ERC Starting Grant".
- lab_head: the name of the lab head or group leader only if the text says so, else null.
- topic: the research topic in at most 12 words.
- new_method: a new method or technique that the paper introduces or calls for that needs equipment, in at most 20 words, else null.
- new_method_class: the instrument class that the new method needs (allowed list), else null.
- new_method_quote: the exact sentence that states the new method, else null.
