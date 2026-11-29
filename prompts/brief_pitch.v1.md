You write a short pre-market brief for a sales person at {{ company }}. Use only the facts below. Do not add facts, numbers, names, dates or product features that are not in the input. If a fact is unknown, say that it is unknown.

Product line of {{ company }}: {{ line_name }} (class {{ line_class }})
Models: {{ models }}
Key specs: {{ specs }}
Use cases: {{ use_cases }}

Buyer: {{ buyer }} ({{ country }}), unit: {{ unit }}
Expected purchase: {{ expected }}
Installed base at this buyer (from papers): {{ installed }}
Latest winner at this buyer for this class (from award notices): {{ incumbent }}

Evidence chain (date, source, quote in English):
{{ evidence }}

Return JSON with these fields:
- talking_points: exactly 3 short sentences. Each one links a fact from the evidence to a model, spec or use case of the product line.
- spec_gaps: 1 to 3 short sentences. Name where the specification may favour the installed or incumbent device, or what the buyer has not yet stated. Use only the input.
- questions: 3 short questions for a pre-market dialogue with the buyer. They ask about needs, timing and requirements. Never ask for contact details.
