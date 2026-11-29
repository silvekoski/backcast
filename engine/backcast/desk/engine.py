"""Desk side of the ws4 playbook runtime (factory/runtime.py): which playbooks run, their firings as of a date,
and the readable rule for the card. Playbook source order: playbooks/live, else playbooks/candidate (R19: a card
from a candidate playbook says so in its rule text).
"""
from __future__ import annotations

from datetime import date

from backcast.backtest import harness as H
from backcast.factory import runtime as R
from backcast.models import Playbook


def load_playbooks() -> tuple[list[tuple[Playbook, dict]], str]:
    """([(playbook, raw yaml)], source) with source 'live', 'candidate' or 'none'."""
    for status in ("live", "candidate"):
        files = R.playbook_files((status,))
        if files:
            raws = [R.load_raw(f) for f in files]
            return [(Playbook.model_validate(r), r) for r in raws], status
    return [], "none"


def fire_all(playbooks: list[tuple[Playbook, dict]], as_of: date, use_llm: bool = False) -> list[dict]:
    """Prediction dicts of every playbook on the signals public on or before as_of with a window still open."""
    d = H.data()
    out = []
    for pb, raw in playbooks:
        for ctx in H.triggered(pb, d, as_of):  # stops at as_of, so no fact from after the date is used
            p = R.fire(pb, ctx, as_of, raw, H._resolve_buyer, use_llm)
            if p:
                p["prediction_id"] = f"desk:{pb.id}:v{pb.version}:{ctx['signal']['signal_id']}"
                out.append(p)
    return out


def rule_text(pb: Playbook, raw: dict | None = None) -> str:
    parts = [f"family {pb.trigger.family}"]
    if pb.trigger.kinds:
        parts.append("kind in " + ", ".join(pb.trigger.kinds))
    for key in ("all", "any"):
        conds = [c for c in getattr(pb.trigger.rules, key) or [] if hasattr(c, "field")]
        if conds:
            parts.append(f"{key} of: " + ", ".join(f"{c.field} {c.op}" + ("" if c.value is None else f" {c.value}")
                                                   for c in conds))
    w = pb.window
    anchor = R.anchor_path(raw)
    text = f"{pb.name}. Trigger: " + "; ".join(parts) + f". Window {w.min_days} to {w.max_days} days from {anchor}."
    return ("Candidate playbook, not yet gated. " if pb.status != "live" else "") + text
