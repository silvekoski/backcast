# ws2 decisions (sources)

1. **Keyword files.** One file per dataset language code: `no.yaml` for Norwegian (the dataset uses "no"), and `nb` is an alias. `is.yaml` (Icelandic) is added because the dataset has Icelandic notices. A ninth list `research_infrastructure` is added for the CORDIS and research.fi filters.
2. **Keyword matching.** Text and terms are ASCII-folded and lower case. A term matches a word that starts with it. In compound languages (de, nl, sv, da, no, fi, et, hu, is) a term of 7 or more letters also matches inside a word. 27 terms were removed by hand after a frequency check against the notices (generic terms such as "budowa", "analizor", "javno naroč", "budget allocation").
3. **Buyer resolution** (`extract/buyer_match.py`). Registration id first, then exact normalized name, then fuzzy name inside the country (token_sort_ratio 94 or more). Names drop a trailing "(ABBR)" and fold German ae/oe/ue. The threshold 94 rejects "Parma" against "Palermo".
4. **research.fi.** Source is the public portal index behind research.fi (`researchfi-api-production.2.rahtiapp.fi/portalapi/funding/_search`). EU funding records are excluded because CORDIS covers them. One signal per funding record (each consortium partner has its own record). The buyer is the record's own organisation, by business id.
   `public_date` is `fundingApprovalDate` (high). Every record since 2019 has it, so no record needed the low-confidence start-year rule.
   The quote is the Finnish record text (title and the first keyword sentence). `quote_en` is the record's own English text, so the LLM translates only records without English text.
   Records that the LLM marks `purchase_likely: false` are dropped, also for infrastructure grants (for example survey or data infrastructures).
5. **research.fi prompt version.** research.fi uses `extract_grant.v1`, CORDIS uses `extract_grant.v2` (same text, source name as a variable). v1 stays so that the LLM cache keeps working.
6. **CORDIS.** Horizon Europe and H2020 CSV dumps. Projects signed or started on or after 2018-01-01. Companies (PRC) are not matched. One signal per matched participant with an EU contribution of EUR 100k or more.
   `public_date` is the EC signature date with confidence medium, because CORDIS publishes the project some weeks later and the dump has no first publication date. `details.date_basis` records this.
7. **Minutes.** Helsinki Ahjo is not connected. The open API needs a key and the public site has no listing with titles. Pirkanmaan hyvinvointialue (Tays) minutes on CloudNC are connected instead: regional board, premises sub-committee and regional council since 2022.
   `public_date` is the meeting date with confidence medium. The quote is the decision sentence, or the termination sentence when the title is about a termination.
8. **Press.** tuni.fi answers 406 to its news listing for our client, so the connector reads seed article URLs from a manual web search. The date comes from the "Published on" line (high). No LLM.
9. **Signal ids** are stable: `rfi:<projectId>`, `cordis:<projectId>:<buyer_id>`, `min:<itemId>:<meetingId>`, `press:<url slug>`. Every fetch is cached in data/raw/<source>/, so reruns are offline and give the same ids.

## Fix pass (2026-11-29, data truthfulness)

10. **research.fi field languages.** research.fi often stores text in the wrong language field. 111 shortlisted records have an English `projectNameFi`. 9 have English text in `projectDescriptionFi`, 18 have Swedish text there, and 2 (rfi:26333) have Finnish text in `projectDescriptionEn`. The connector now sorts each text by its language (`extract/lang.py`), not by the field name.

11. **Quote rule.** The quote is text in one language: Finnish first, then Swedish, then English. `quote_en` is the English text of the record. The cheap tier translates only when the record has no English text. Text that is only a link is skipped.

12. **Counts.** Before the fix, 87 of 188 research.fi signals had a quote with two languages or a link line. After the fix, 81 quotes changed. The audit flags 2 signals, and both are false alarms. They are Finnish sentences that hold the English name "Facility for Antiproton and Ion Research".

13. **Grant fill (`extract/grants.fill`).** It runs for every grant that names equipment (`instruments_named` or `expected_purchase` not empty). `expected_purchase` falls back to the named instruments. `product_classes` adds the classes that the detective matcher finds in the instrument names. "other" goes away when a real class exists. `cpv_guess` comes from the class (longest prefix in `cascade/room_map.CPV_CLASS`).

14. **Cheap tier for CPV.** `prompts/grant_cpv.v1.md` gives a CPV only when no rule does. It made 65 calls for USD 0.0033. Grants that name no equipment keep empty fields (26 research.fi infrastructure grants such as INAR RI). One CORDIS project (101073026, aerosol chamber) gets no answer from the model, so its 3 signals have no CPV.

15. **Audit (`extract/audit.py`).** It takes a random sample of 40 signals per source (seed 7). It checks each quote line against the raw cache, with uniform whitespace. It checks the URL (cached copy, else a GET through `connectors/http.py`) and the public date rule of each connector. research.fi pages return HTTP 200 for every path, because research.fi is a single page app. So the record check uses the cached portal API answer.
