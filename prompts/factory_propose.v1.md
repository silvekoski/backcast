You write playbooks for Backcast. A playbook is a deterministic rule that turns public signals into predicted public tenders. A backtest on real tenders checks every playbook. Only playbooks that pass a strict gate go live.

# Task

{{task}}

# Playbook format

{{playbook_spec}}

JSON schema of a playbook (generated from the pydantic model):

```json
{{schema}}
```

# Runtime facts (follow them exactly)

- The trigger makes zero LLM calls. Use `family`, `kinds`, `sources` and `rules` only.
- Condition fields are dotted paths: `signal.<column>`, `details.<key>`, `buyer.<field>`, `text`, `value_tier`.
- Use only the details keys that the catalog lists for the kind.
- `buyer` fields: buyer_type, country, n_notices, has_prior_tender_same_cpv, n_tenders_before.
- `keyword_list` values must be one of: {{keyword_lists}}.
- Link fields (`buyer_from`, `unit_from`, `expected_purchase_from`) are expressions in the same safe language as `score.add[].when`.
- In a link field, a dotted path, a quoted string literal, or `details.a or signal.b` all work. Use `buyer_from: signal.buyer_id` by default.
- `window` counts days from the signal public date.
- You can add `anchor_from: details.<date key>` inside `window` to count from another date, for example a contract end. Then negative offsets are allowed.
- `fields.buyer_types`, when not empty, is a filter on the buyer type of the linked buyer.
- `expected_cpv_prefixes` (2 to 8 digits) describe the predicted tender. When empty, the CPV guess of the signal is used.
- A prediction is a hit only when a real tender of the SAME buyer appears inside the window.
- Its CPV must match at 3 digits. Its title must share a product class or words with the text of `expected_purchase_from`.
- So `expected_purchase_from` must name concrete products (for example "confocal microscope", "fume hood"), not a vague category.
- Leave `llm_steps` empty. The signals already carry extracted fields.
- Set `status: candidate`, `version: 1`, `backtest: {}`, `suppliers_served: []`.
- The `id` starts with `pb-` and uses lower case letters, digits and hyphens.
- The gate on the test period: at least {{min_hits}} distinct tenders hit, from at least {{min_buyers}} buyers.
- The gate also needs precision of {{min_precision}} or more (at most 9 false alarms for each hit).
- It also needs a median lead time of {{min_lead}} days or more.
- The playbook must be stable on two time folds and better than the baselines (notices of planned tenders and contract end dates).
- Aim for signals that come early and name a concrete product. A narrow, precise trigger is better than a broad one.

# Signal catalog (what exists in the signals table)

{{catalog}}

# Existing playbooks (train period numbers only)

{{existing}}

{{pattern}}

# Output

Return JSON: {"playbooks": [{"yaml": "<playbook YAML>", "note_md": "<markdown note>"}]}.

The note has at most 200 words. It tells what the playbook watches and why it predicts a tender. It gives two example chains with links, known failure modes, and fields where it does not work.
Use only URLs that this prompt gives. If you have none, write "no example chain yet". Write short, plain sentences.
