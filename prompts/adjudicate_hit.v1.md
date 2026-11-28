You check one backtest prediction against one real public procurement notice. Decide if the notice buys the item that the prediction expected.

The prediction:
- Buyer: {{buyer_name}} ({{country}})
- Expected item: {{expected_purchase}}
- CPV prefixes: {{cpv_prefixes}}
- Window: {{window}}

The notice:
- Reference: {{notice_ref}}
- Buyer: {{notice_buyer}}
- Published: {{notice_date}}
- CPV codes: {{notice_cpv}}
- Title: {{notice_title}}
- Text: {{notice_text}}

Rules:
1. Say "hit" only when the notice buys the expected item or a clear part of it. An item of the same product class counts. A system that contains the item counts.
2. Say "miss" when the notice buys something else, even from the same buyer and the same CPV division. Services, consumables or maintenance for the item are a miss, unless the prediction expected them.
3. The notice text can be in any language. Read it in its own language.
4. Use only the facts above. Do not guess facts that are not in the text.

Reply with JSON: {"verdict": "hit" or "miss", "reason": "one short sentence"}.
