You write keyword lists for a deterministic text prefilter. The prefilter reads public procurement notices, council minutes, research grant records and press releases in {{ language_name }} (ISO code "{{ lang }}").

For each list below, give 10 to 30 terms in {{ language_name }} only. Use the native script of the language.

Rules for terms:
- Lower case.
- Give the word stem that starts every inflected form, because the matcher accepts any word that starts with the term. Example for Finnish: "massaspektrometr" matches "massaspektrometri" and "massaspektrometrin".
- One to three words per term. Multi-word terms must appear in this order in real text.
- Be specific. Do not give generic words that match unrelated text, such as "system", "device", "equipment", "service", "building", "contract" or "decision" on their own.
- Do not give English terms unless the language is English.
- Do not give brand names.

Lists:
- instruments: scientific instruments, for example mass spectrometer, electron microscope, confocal microscope, NMR, X-ray diffractometer, chromatograph, sequencer, flow cytometer, spectrometer, micro-CT, clean room.
- lab_equipment: general lab equipment, for example biosafety cabinet, fume hood, glove box, incubator, ultra-low freezer, centrifuge, autoclave, lab furniture, lab bench.
- lab_construction: building or renovating laboratories, for example new laboratory building, laboratory renovation, research building, clean room construction, laboratory premises.
- medical_devices: hospital medical devices, for example MRI scanner, CT scanner, X-ray unit, ultrasound, surgical robot, operating table, patient monitor, endoscope, linear accelerator, hospital bed.
- construction_project: new building projects and major renovations of public buildings, for example new building, extension, renovation, construction project, building permit, zoning plan, project plan, groundbreaking.
- equipment_procured_separately: text in construction documents saying that the owner or user buys equipment or furniture separately, for example "furniture is not included in the contract", "user equipment is procured separately", "procured by the client".
- contract_termination: ending a contract early, for example termination of a contract, notice of termination, cancellation of the agreement, contract ends.
- purchase_decision: a board or council decision to buy or invest, for example procurement decision, decision to purchase, investment decision, approval of the procurement, budget allocation for acquisition.
- research_infrastructure: research infrastructure and research equipment funding, for example research infrastructure, equipment funding, core facility, research equipment, infrastructure grant.
