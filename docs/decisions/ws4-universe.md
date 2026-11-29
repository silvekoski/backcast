# ws4 part 2a decisions (TED API hit universe)

1. **Buyers.** The buyers are the distinct `buyer_id` values of `predictions` (all parts) and `signals`. A row without a `buyer_id` counts by its name and country. The names are the `buyers` name and variants plus the published names, at most 3 per buyer. Buyers of the country "INTL" have no TED country code and are left out.
2. **Queries.** Each buyer is in one query only. Up to 8 buyers of one country share a query (an OR of `buyer-name ~` phrases). This needs about 8 times fewer queries than one query per buyer. A group with more than 2,000 notices splits into one query per buyer.

   **Scope of a query.** The dates are 2025-06-01 to 2026-11-26, so train and test get the same universe. The notice types are only those that the harness can count as a hit: calls (`cn-*`, `pin-cfc-*`, `qu-sy`) and awards with the procedure type `neg-wo-call`.

   PINs never hit in the harness, and other awards had a call before them. A first run with all types had about 1,400 notices per group, too slow and too large in memory. Descriptions keep 1,000 characters (the matcher reads 600).
3. **Page size.** The connector pages by 250, the API maximum. `ted_api.search_all` pages by 100, so the connector does its own paging with `ted_api.search`. The cache and the rate limit are the same.
4. **Buyer check.** A notice is kept for a queried buyer only when one of its published buyers matches. These are the match rules:
   - the same reg id,
   - `lookup_buyer_id` gives the same entity,
   - a normalized name with `token_sort_ratio` of 90 or more.

   Other notices are dropped (count `dropped_no_buyer_match`).
5. **Joint procurement.** A notice with two queried buyers gives one row per buyer. The first row has the normal `notice_ref`. The next rows add `#<buyer_id>`. All rows keep the same URL.
6. **Tender id.** A PIN keeps `ted:<publication-number>`. Calls and awards of one TED procedure (`procedure-identifier`) share the tender id of the earliest of them. So the harness sees the first call date of the procedure.
7. **Awards.** A TED API award enters the hit matcher index only with the procedure type `neg-wo-call`. Any other award had a call before it, in the dataset or in TED. Dataset awards keep the old rule.
8. **Known notices.** A publication number that is in table `notices` already (dataset or TED history) is skipped. The check reads every part except `ted_api_test`, so a rerun gives the same rows.
9. **Hits.** A match on a TED API notice is a hit by the same rule as a dataset tender. The rule applies to the playbooks and to B1 and B2:
   - the matcher verdict is "hit",
   - the notice is a call or an award without a call,
   - the first call is in the window and in the period,
   - the tender is not the tender of the own signal.

   The TED history part (`notices/ted_api`, origin `ted_api`) now counts too. Before, it was reported apart.
10. **Origin flag.** Each scored prediction has `hit_origin` ("dataset", "ted_api" or None). A hit keeps `matched_notice_ref` and `matched_url`.
11. **Buyer flags unchanged.** `Data.history` gives the derived flags `has_prior_tender_same_cpv` and `n_tenders_before`. It leaves out the tenders of part `ted_api_test`. The universe only scores outcomes, so the playbooks fire as before.
12. **Baseline cover.** Two numbers use `baselines.compute`: "hits missed by B1 and B2" and the gate baseline median. Both now include the TED API tenders of the period.
13. **Dataset twins.** A national portal notice in the dataset (for example Hilma) can also be on TED under another number. The connector does not remove such twins. Two predictions can then hit the same tender under two tender ids. This is a known limit.
14. **Dataset hit first.** A prediction can match a dataset tender and a TED API tender. Then the best dataset hit counts. So the dataset hit count in the test fold stays as before. The matcher now returns the top 100 candidates (before 25), so a TED API notice never pushes a dataset hit out.
15. **TED copy of the own tender.** A TED API tender with a first call 7 days or less from the first call of the own tender is not a hit. It is probably the TED copy of the same national notice.
16. **Run size.** 2,406 buyers, 316 groups, 356 queries (5 groups split), 831 requests, 7 empty queries. Two single-buyer queries hit the cap of 2,000 notices. The part has 153,380 rows (144,155 calls, 9,225 awards without a call).
