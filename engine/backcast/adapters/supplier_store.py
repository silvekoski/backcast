"""SupplierProfileStore (spec 7.12, K23): where the desk gets supplier profiles.

Viran can replace YamlSupplierProfileStore with its own profile service (website plus private documents).
"""
from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable

from backcast.desk.profiles import load_profiles
from backcast.models import SupplierProfile


@runtime_checkable
class SupplierProfileStore(Protocol):
    def list(self) -> list[SupplierProfile]: ...

    def get(self, supplier_id: str) -> SupplierProfile | None: ...


class YamlSupplierProfileStore:
    """Minimal version: validated YAML files in suppliers/."""

    def __init__(self, folder: Path | None = None):
        self._profiles = {p.supplier_id: p for p in load_profiles(folder)}

    def list(self) -> list[SupplierProfile]:
        return list(self._profiles.values())

    def get(self, supplier_id: str) -> SupplierProfile | None:
        return self._profiles.get(supplier_id)
