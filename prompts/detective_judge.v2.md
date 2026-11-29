You check public items that came before one real public tender. For each numbered item, answer one question: does this item make it more likely that the buyer buys what this tender asks for, and why?

The tender:
- Reference: {{tender_ref}}
- Buyer: {{buyer_name}} ({{country}})
- Unit: {{unit}}
- Published: {{tender_date}}
- CPV codes: {{cpv}}
- Value tier: {{value_tier}}. EU funds: {{eu_funds}}
- Title: {{title}}
- Text: {{text}}

The items. Each one was public before the tender:

{{items}}

Rules:
1. Accept an item only when it gives this buyer a concrete reason to buy this kind of item. Some examples follow.
   - Money for it: a grant or a funded project.
   - A place for it: a new building, a lab or a renovation.
   - A need: an old instrument, an ending contract, or a cancelled procedure for the same item.
   - A decision or a plan, or an earlier notice about the same tender.
2. Reject an item that only shares the buyer, the country or a broad field. Reject an item about a different product.
3. A direct award, a VEAT notice or a contract award tells that the buyer already bought something. It does not announce a new tender.
   - Accept such an item only when this tender upgrades, extends, renews or replaces the item that it bought.
   - The tender text can tell when or through which notice the buyer bought the existing item. Then accept an earlier item only when its date agrees. An item from a different year is about a different unit. Reject it.
   - When the buyer bought another unit of the same kind, that is not a reason to buy this one.
4. "quote" must be words copied exactly from the Quote line of the item, 5 to 40 words, the part that supports your answer. Copy it character for character. Do not translate it and do not shorten it with "...".
5. "confidence" is a number from 0 to 1.
6. The texts can be in any language. Read them in their own language. Write "reason" in plain English, in one short sentence.
7. Use only the facts above. Do not guess facts that are not in the text.

Reply with JSON: {"judgements": [{"item": <number>, "reason": "...", "quote": "...", "accepted": true or false, "confidence": <0 to 1>}]}, with one entry for each item.
