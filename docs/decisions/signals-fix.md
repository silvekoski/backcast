# Signals fix decisions

1. **New signal kind `direct_award_notice`.** The dataset files VEAT notices and direct-award announcements under `prior_info`. No open tender follows them. `connectors/contract_clock.py` now gives them the kind `direct_award_notice` and the headline "Direct award or VEAT notice". The notice table keeps `notice_type` "prior_info", because that is the dataset vocabulary.
2. **Detection rules (deterministic, any one is enough).**
   - `procedure_type` is "direct_award" (dataset), "neg-wo-call" (eForms) or "V" or "T" (old TED codes).
   - The eForms subtype is 25, 26, 27 or 28. The rule reads `ted_fields.notice_subtype`, or the portal field `form_type`, `noticeSubType` or `codiceEform` in `raw`.
   - The TED API notice type is `veat` (TED history notices).
   - A phrase in the title or description. Examples: "ex ante", "VEAT", "suorahankin", "direktupphandl", "frivillig förhandsinsyn", "direkte tildel", "Vergabe ohne", "affidamento diretto", "vrijwillige transparantie", "z wolnej ręki".
   - "Direct award" and "intention to award" alone are not used. Real UK PINs contain them ("Direct Award procurement routes").
3. **Rewrite without new notices.** `python -m backcast.connectors.contract_clock` re-derives signals/contract_clock and signals/contract_clock_ted from notices/main and notices/ted_api. The notices and buyers tables do not change. `retrieved_at` stays the same. The full ingest paths (`hf_dataset.run`, `ted_history.run`) pass the same refs.
4. **B1 and procedures.** B1 reads only `prior_info_notice` signals, so it skips direct awards with no change to `baselines.py`. `linker/procedures.py` no longer uses a direct-award notice as `prior_info_ref`.
5. **Procedures scope.** `procedures.load_notices` now reads only notices/main and notices/ted_api. The ws4 universe part notices/ted_api_test arrived later. A rebuild over the full view gave 121,979 procedures and 34,745 test tenders, not the 17,153 procedures of the last backtest. The harness reads that universe part on its own.
6. **Construction rule.** A construction project needs CPV 45 or a design CPV (710, 712, 713, 714, 715). CPV 716 to 719 (testing, monitoring, laboratory services) do not count. `project_signals_from_notices` reads notices/main and notices/ted_api only, as when the part was first built.
7. **Translations.** `extract/translate.py` translates every non-English quote whose `quote_en` is a copy or empty. It uses the cheap tier, 20 quotes per call, structured output, prompt `translate_batch.v2`. The provider content filter can cut a whole batch. Then the quotes of that batch go one by one.
   Results are kept in data/cache/translate_quotes.json. After a producer rewrites its part, run the module again. Stored quotes cost nothing.
   `details.needs_translation` is removed when `quote_en` is set. It stays true only for the 2 quotes that the content filter blocks.
8. **Mixed quotes.** Prompt v1 copied quotes with an English prefix and text in another language, for example "Hungary – Food products – ...". Prompt v2 tells the model to translate the rest. `--retry-copies` sends such quotes again one by one.
