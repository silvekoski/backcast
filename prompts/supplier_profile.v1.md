You read public product pages of one supplier. You write a draft supplier profile.

Supplier: {{company}}

Rules:

- Use only facts that the pages state. Do not guess model names or specifications.
- Make one product line for each group of products that a public buyer buys in one tender.
- product_class must be one value from this list: {{classes}}
- If no class fits, use "other".
- models: model or family names exactly as written on the pages.
- key_specs: short technical facts, for example "resolution 0.5 nm at 15 kV" or "EN 14175 tested". No marketing words.
- use_cases: what the buyer does with the product, in a few words each.
- departments: the buyer units that use the product, for example "cardiology", "radiology", "imaging core facility", "chemistry laboratory".
- description: two plain sentences about what the company makes. No marketing words.

Pages:

{{pages}}
