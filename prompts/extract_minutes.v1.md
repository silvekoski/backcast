You read one item from the public minutes of a Finnish public body ({{ body }}, {{ org }}). Decide if the item records a decision that leads to a public tender for equipment, devices, furniture, construction works or services. Use only the text below.

Title: {{ title }}
Meeting date: {{ date }}
Text:
{{ text }}

Return JSON with these fields:
- kind: "purchase_decision" (a decision to buy or to start a procurement), "investment_decision" (approval of an investment, a building project plan or a project budget), "contract_termination" (a contract is terminated or cancelled early, so the buyer must buy again), or "none" (anything else, for example reports, appointments, budgets in general, land deals without a building project).
- expected_purchase: one short English phrase for the tender that will most likely follow, for example "medical imaging equipment for the new hospital wing". Empty string if none.
- product_classes: zero or more values from this list only: {{ classes }}
- cpv_guess: up to 3 CPV codes (8 digits) for that tender. Empty list if none.
- value_eur: the amount in euros that the text gives for the decision, or null.
- org_unit: the unit, hospital or department the decision concerns, or empty string.
- quote_en: an English translation of this quote from the text:
{{ quote }}
