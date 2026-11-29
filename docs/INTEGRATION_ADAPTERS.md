# Adapters for Viran's tools (spec 7.12, K23)

Viran already has five tools that Backcast also needs. Backcast puts each one behind a Python `Protocol` in `engine/backcast/adapters/`. Each Protocol has a minimal implementation. Viran can write its own class with the same methods and pass it to the desk. The desk does not need other changes.

| Protocol | File | Minimal implementation | Used by |
|---|---|---|---|
| `ContractEndSource` | `adapters/contract_end.py` | `AwardNoticeContractEnds` | desk predictions |
| `GrantSource` | `adapters/grants.py` | `SignalTableGrants` | roadmap forward rule |
| `OrgMapper` | `adapters/org_mapper.py` | `PublicSourceOrgMapper` | brief contacts |
| `SupplierProfileStore` | `adapters/supplier_store.py` | `YamlSupplierProfileStore` | desk and briefs |
| `PriceAdvisor` | `adapters/price_advisor.py` | `AwardPercentiles` | brief price intel |

## ContractEndSource

```python
def predictions(self, as_of: date) -> list[dict]: ...
```

- Returns prediction dicts with the fields of `models.Prediction`. A window that closed before `as_of` gives no prediction.
- Minimal version: the B1 and B2 baselines in `backtest/baselines.py`. An award notice with a contract end date predicts a new tender 12 to 3 months before the end. A cancellation predicts a new tender within 6 months. A prior information notice (an early notice that a buyer plans to buy) predicts a call within 12 months.
- Replace it with Viran's contract-end detection. Keep `playbook_id` stable, because the card shows the rule of that id.

## GrantSource

```python
def grants(self, as_of: date, source: str | None = None) -> list[dict]: ...
```

- Returns grant signals that were public on or before `as_of`. Each row has the columns of `models.Signal` and `title_en`.
- Minimal version: the research.fi and CORDIS connectors (spec 7.2), read from table `signals`.
- Replace it with Viran's EU and national grant scraper. The roadmap rule joins grants to roadmap infrastructures by title.

## OrgMapper

```python
def contacts(self, buyer_id: str | None, org_unit: str | None, product_class: str,
             chain: list[dict]) -> list[models.Contact]: ...
```

- Returns roles first, then public names. Each name has a source URL and a source kind (`paper`, `grant` or `minutes`).
- Minimal version: roles by product class group. Names come from the chain: paper authors (OpenAlex), grant persons (research.fi `fundingGroupPerson` in the raw cache) and the decision body in minutes. When the chain has few names, paper authors at the same buyer and product class follow.
- It never reads the contact fields of procurement notices. The dataset terms forbid the use of buyer contacts for outreach.
- Replace it with Viran's organization mapper of decision makers. Keep the rule about notice contacts.

## SupplierProfileStore

```python
def list(self) -> list[models.SupplierProfile]: ...
def get(self, supplier_id: str) -> models.SupplierProfile | None: ...
```

- Minimal version: validated YAML files in `suppliers/`. The cheap tier drafts each file from the public website, and a person reviews it.
- Replace it with Viran's profile service, which also reads the private documents of the supplier.

## PriceAdvisor

```python
def advise(self, product_class: str, cpv_prefixes: list[str], buyer_id: str | None,
           country: str | None) -> models.PriceIntel: ...
```

- Returns the incumbent, up to five past awards and the 25th, 50th and 75th percentiles of award values.
- Minimal version: award notices of the same product class (title terms) or the same CPV group. The scope is the same buyer when it has three or more award values. Else the scope is the same country, else all countries. The incumbent is the latest winner at the same buyer.
- Values are coarse. An award value can be a framework ceiling or a placeholder.
- Replace it with Viran's price recommendation.

## Example: your own price advisor

The same pattern works for each Protocol. Write a class with the same method, then create it in place of the minimal version.

```python
from backcast import models


class MyPriceAdvisor:
    """Calls your own price service. Here: a fixed answer."""

    def advise(self, product_class: str, cpv_prefixes: list[str], buyer_id: str | None,
               country: str | None) -> models.PriceIntel:
        return models.PriceIntel(incumbent=None, p25_eur=300_000, p50_eur=450_000, p75_eur=700_000,
                                 note="From the price service of Viran.")
```

In `desk_run()` of `desk/run.py`, change `org, price = PublicSourceOrgMapper(), AwardPercentiles()` to `org, price = PublicSourceOrgMapper(), MyPriceAdvisor()`. Then run `uv run backcast desk --week 2026-W48`. The briefs now carry the price range of your service.

## How the desk uses them

`backcast.desk.run.desk_run(week=None, supplier_id=None, dry_run=False)` runs the desk for one ISO week. The other functions for the MCP server and the CLI are `get_signals(supplier_id, week)`, `get_brief(signal_id)` and `write_cards_export()`. To swap an adapter, change the class that `desk_run` creates (in `predictions()` and `desk_run()` of `desk/run.py`). The desk sends nothing and has no export of contact lists.
