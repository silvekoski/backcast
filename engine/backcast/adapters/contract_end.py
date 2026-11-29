"""ContractEndSource (spec 7.12, K11, K23): predicted re-tenders from contract end dates.

Viran can replace AwardNoticeContractEnds with its own contract-end detection.
"""
from __future__ import annotations

from datetime import date
from typing import Protocol, runtime_checkable

from backcast.backtest.baselines import baseline_predictions


@runtime_checkable
class ContractEndSource(Protocol):
    def predictions(self, as_of: date) -> list[dict]:
        """Prediction dicts (fields of models.Prediction) whose window is still open on as_of."""
        ...


class AwardNoticeContractEnds:
    """Minimal version: award notices with contract end dates, cancellations and prior information notices,
    with the windows of the ws1 baselines (backtest/baselines.py, B1 and B2)."""

    def predictions(self, as_of: date) -> list[dict]:
        return baseline_predictions(as_of)
