# ws1 decisions (part 1: ingest)

1. **Link-only stub rows.** 3,169 dataset rows have no type, no date and no title. They hold only a portal link. The `Notice` model needs a date and a title. So these rows keep `notice_type` "unknown" and take the first `published_at` and the first title of the same `tender_id`. Every stub has a dated sibling.
   No signal comes from a stub. A contract request asks for a `stub` flag.
2. **Dates.** `published_at` and `deadline` are timestamps with a time zone. They become dates in the Europe/Brussels zone, which is the TED publication zone.
3. **Values.** `value_eur` uses the notice value, or else the sum of the lot values. The currency is the notice currency, or else the first lot currency. A static rate table converts to EUR. The rates are approximate (late 2026) and feed coarse tiers only. An unknown currency gives no value.
4. **Contract dates.** `contract_start` is the earliest lot start and `contract_end` is the latest lot end. `contract_duration_days` is the gap between them, or else the longest lot duration.
5. **TED fields.** `eu_funds` is true when any entry is "eu-funds". `is_framework` is true when any entry is "fa-w-rc", "fa-wo-rc" or "fa-mix". Both are null when `ted_fields` has no such key.
6. **Language.** A static map from the country. Belgium, Luxembourg, Switzerland and "INTL" give null because each has more than one main language.
7. **Buyer grouping.** Union-find per country over the normalized name and the normalized registration id. A registration id keeps only its digits when it has 4 or more digits, without leading zeros. A registration id that has more than 25 different names counts as a placeholder and does not merge. The buyer id is `<country>-<registration digits>`, or `<country>-n-<name slug>` when no id is known.
8. **Buyer type.** Keyword rules on the ASCII-folded name. The first match wins, in this order: defence, ministry, Spanish regional department, hospital, university, school, research institute, utility, region, municipality, central government. A university hospital is a hospital. A Finnish hyvinvointialue is a hospital.
   When no keyword matches, the TED `main_activity` and `buyer_legal_type` fields decide. About 28% of the buyers stay "other".
9. **Contract clock signals.** One signal per notice at most. A signal needs the notice URL. 208 eligible notices have no URL, so they give no signal.
   `quote_en` is a copy of the quote, and `details.needs_translation` is true when the language is not "en". `retrieved_at` is the time stamp of the dataset file.
10. **Documents.** `documents.search()` runs a case-insensitive regular expression over `hf_documents` in DuckDB. The page is the last `--- page N ---` marker before the first match. One search over all documents takes about 6 seconds.
