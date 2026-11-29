# Playbook specification

A playbook is a readable rule that turns public signals into predicted tenders. It lives in `playbooks/<status>/<id>.yaml` with a note in `<id>.md`. The JSON schema is `docs/playbook.schema.json`, generated from `engine/backcast/models.py` (class `Playbook`).

## Life cycle

1. `candidate`: written by the factory (`origin: mined` or `origin: proposed`) or by a person (`origin: human`).
2. `live`: passed every gate check on the test period (see `config.yaml`, key `gate`).
3. `retired`: a live playbook that failed the gate on two runs in a row. The reason is in `retired_reason`.

The factory never edits a live playbook in place. It writes a new version.

## Trigger

The trigger selects signals with zero LLM calls.

- `family`: one signal family.
- `kinds`: signal kinds that the trigger accepts. An empty list accepts all kinds.
- `sources`: signal sources that the trigger accepts. An empty list accepts all sources.
- `rules`: a group with `all` (every item must pass) or `any` (one item must pass). Groups can nest.

A condition has `field`, `op` and `value`. The field is a dotted path into the evaluation context (below).

| op | Passes when |
|---|---|
| `in` / `not_in` | the field value is (not) in the list `value` |
| `eq` / `neq` | the field value is (not) equal to `value` |
| `gte` / `lte` | the field value is greater or equal / less or equal to `value` |
| `contains_any` | the field text (lower case) contains one of the strings in `value`, or the field list shares an item with `value` |
| `keyword_list` | the field text contains a term from the keyword list named `value`, in any language file under `engine/backcast/prefilter/keywords/` |
| `exists` | the field is not null and not empty |
| `regex` | the field text matches the regular expression `value` (case insensitive) |

## Evaluation context

| Name | Content |
|---|---|
| `signal` | every column of the `signals` row |
| `details` | the parsed `signal.details_json` object |
| `buyer` | the `buyers` row of `signal.buyer_id`, plus derived flags such as `buyer.has_prior_tender_same_cpv` |
| `text` | `signal.title + " " + signal.quote + " " + signal.quote_en` |
| `value_tier` | `signal.value_tier` |

## Expression language (`score.add[].when`)

A `when` string is one expression in a small safe subset of Python syntax. The engine parses it with `ast` and rejects every node that is not in this list:

- literals: numbers, strings, lists, `True`, `False`, `None`
- names and dotted names from the context, for example `buyer.buyer_type` or `details.funding_type`
- comparison: `==`, `!=`, `<`, `<=`, `>`, `>=`, `in`, `not in`
- boolean: `and`, `or`, `not`

A missing name evaluates to `None`. There are no function calls, no attribute calls, no subscripts and no imports.

Example: `"value_tier in ['1M-10M', '>10M'] and buyer.buyer_type == 'university'"`.

## Link and window

- `link.buyer_from`, `link.unit_from` and `link.expected_purchase_from` are expressions in the same safe language as `score.add[].when`. A dotted path into the context still works. A string literal lets a playbook state what it predicts, for example `'"laboratory furniture"'`. `a or b` returns the first true value, as in Python.
- `fields.buyer_types` is a filter when it is not empty. A playbook with `buyer_types: [university]` fires only for signals whose buyer is a university. An empty list accepts every buyer type.
- `window` gives the expected time from the signal public date to the tender: `min_days`, `max_days`, `typical_days`.
- `expected_cpv_prefixes` describes the predicted tender. The hit matcher compares it with the CPV codes of real tenders.

## LLM steps

LLM steps only extract fields from signals that already passed the trigger. Each step names a tier, a versioned prompt file in `prompts/` and an output schema (a pydantic class name).

## Score

`score.base` plus the `value` of each `score.add` item whose `when` is true. The score is clipped to 0..1.

## Product classes

`Signal.product_classes`, `ProductLine.product_class` and `RoomItem.item_class` use this vocabulary. Add a class here before you use it.

- Scientific instruments: `mass_spectrometer`, `electron_microscope`, `light_microscope`, `confocal_microscope`, `micro_ct`, `nmr`, `xray_diffractometer`, `chromatography`, `sequencer`, `flow_cytometer`, `spectrometer`, `lab_analyzer`, `cleanroom`
- Lab equipment: `biosafety_cabinet`, `fume_hood`, `glove_box`, `incubator`, `ult_freezer`, `centrifuge`, `autoclave`, `rf_chamber`
- Lab furniture: `lab_furniture`, `lab_bench`
- Medical: `imaging_mri`, `imaging_ct`, `imaging_xray`, `ultrasound`, `surgical_robot`, `operating_table`, `patient_monitor`, `endoscopy`, `radiotherapy`, `lab_diagnostics`, `hospital_beds`
- Building fit-out: `office_furniture`, `av_system`, `it_equipment`
- Vehicles and machines: `fire_truck`, `construction_machine`
- Services and goods with light specifications: `payroll_service`, `consumables`, `cleaning_service`
- Works: `construction_works`
- Fallback: `other`

## Room taxonomy

`bsl2_lab`, `cell_culture_lab`, `chemistry_lab`, `cleanroom`, `imaging_suite`, `electron_microscopy_room`, `rf_lab`, `operating_room`, `patient_room`, `lecture_hall`, `seminar_room`, `office`, `open_office`, `silent_room`, `workshop`, `storage`, `technical_room`, `corridor`, `other`.
