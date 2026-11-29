"""Tests that need the gated dataset or built tables skip when the dataset is missing (for example in CI).
Mark a test module that runs without data with `pytestmark = pytest.mark.pure`."""
import pytest

from backcast.config import path


def pytest_configure(config):
    config.addinivalue_line("markers", "pure: test runs without the dataset")
    config.addinivalue_line("markers", "needs_data: test reads the gated dataset")


def pytest_collection_modifyitems(config, items):
    if path("hf_notices").exists():
        return
    skip = pytest.mark.skip(reason="needs the gated dataset (data/raw/hf/notices.parquet)")
    for item in items:
        if not item.get_closest_marker("pure"):
            item.add_marker(skip)
