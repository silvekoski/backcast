# ws8 decisions (part 1: deep case fact checks)

1. TED detail pages render in JavaScript, and the HTML body is empty. For a TED event, `url` is the human page. The quote comes from the notice XML (`https://ted.europa.eu/en/notice/<pub>/xml`). `cases.fetch_url()` maps one to the other.
2. Hilma pages also render in JavaScript. For Hilma-only Noodi tenders, the event has `source: hf`. The test checks the quote against the dataset copy (`hf_notices` and `hf_documents`).
3. TED 514087-2026 (SEM) and 512824-2026 (micro-CT) are not Noodi events. The SEM replaces an existing FE-SEM in the existing clean room. The micro-CT notice names no building. Neither notice names Noodi, and neither is in the dataset. The tender documents are behind a Cloudia login, so we did not read them.
4. Noodi starts earlier than the spec says. Hilma 43988 (17 Mar 2026) and TED 274661-2026 (22 Apr 2026) name Noodi as the delivery site.
5. The RF chamber (420958-2026) stays in the Noodi case as a Sähkötalo event, because Noodi is a part of the Sähkötalo project.
6. Dates with month precision (Noodi complete, August 2026) use the first day of the month. The title says "month only".
7. The roadmap case (fi-roadmap) has one `grant` event for each of the 21 infrastructures. The quote is the name and the host list from the official PDF of 3 Dec 2024.
8. The golden test skips the raw-cache check when `CI` is set, because `data/` is not in git. On a local run with the cache, the test fails if a quote is missing.
9. The quotes for awards are the winner names, because the award XML has no sentence that names the winner.

## Open issues for the lead

- `connectors/http.py` writes a cache file also when the response body is empty. The TED detail page gave an empty body. We deleted that file. A zero-length guard in `fetch()` prevents this.
- The 2016 award notice for the Turku microscope (the original supplier) is not in the TED API search results.
- The SEM and micro-CT notices are not in `hf_notices`. If ws1 adds TED API notices, their refs are `ted:FI:514087-2026` and `ted:FI:512824-2026`.
