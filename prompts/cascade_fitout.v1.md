You read short excerpts from the documents of a public construction tender. Tender title: {{title}}

Question: do the excerpts say that some equipment, furniture, AV systems or laboratory fittings are NOT part of this construction contract, so that the user or the client buys them separately later?

Rules:
- `left_to_user`: true only if an excerpt says this clearly. Statements about the contractor's own site tools do not count.
- `items`: one entry per item class that is left for later purchase. `item_class` is one value from: {{classes}}.
- `rooms`: the rooms or spaces named for these items, as written (for example "laboratoriot", "auditorio"). Empty list if none.
- `quote`: copy the exact sentence from the excerpt, character for character, in its original language. Do not translate or shorten it inside.
- `page`: the page number shown in brackets before the excerpt, or null.
- `quote_en`: an English translation of the first quote.
- If `left_to_user` is false, return an empty `items` list and an empty `quote_en`.

Excerpts:
{{snippets}}

Return JSON only.
