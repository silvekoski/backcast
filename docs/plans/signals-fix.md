# Plan: signals fix

Inputs: review findings on signal data, tables `notices`, `signals`, `hf_notices`.

Outputs:
- signals/contract_clock and signals/contract_clock_ted with the new kind `direct_award_notice` for VEAT and direct-award notices.
- procedures/main without direct-award notices as `prior_info_ref`.
- signals/construction without lab-service notices as construction projects.
- quote_en in English for every non-English signal in every part.

Steps:
1. Add a deterministic direct-award test to connectors/contract_clock.py: procedure type, eForms subtype 25 to 28, TED notice type `veat`, and text phrases in the dataset languages.
2. Rewrite the two contract clock parts from the notices tables. Keep `retrieved_at`.
3. Skip direct-award notices in linker/procedures.py and rebuild procedures/main.
4. Fix the construction rule in cascade/signals.py and run `twin.write_signals`.
5. Translate quotes with the cheap tier in batches of 20 (extract/translate.py, prompt translate_batch.v1). Dry-run first, limit USD 1.0.

Checks: counts before and after, pure tests for the new rules, the existing tests of the touched files.
