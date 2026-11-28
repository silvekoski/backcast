import pytest

pytestmark = pytest.mark.pure

from backcast.db.store import connect, delete_part, read_rows, write_table
from backcast.models import Buyer


def test_parts_union_and_replace():
    write_table("buyers", [Buyer(buyer_id="t-a", name="A", country="FI")], part="_test_a")
    write_table("buyers", [Buyer(buyer_id="t-b", name="B", country="SE")], part="_test_b")
    try:
        ids = {b.buyer_id for b in read_rows("buyers", "WHERE buyer_id LIKE 't-%'")}
        assert ids == {"t-a", "t-b"}
        write_table("buyers", [Buyer(buyer_id="t-c", name="C", country="SE")], part="_test_b")
        n = connect().execute("SELECT count(*) FROM buyers WHERE buyer_id LIKE 't-%'").fetchone()[0]
        assert n == 2
    finally:
        delete_part("buyers", "_test_a")
        delete_part("buyers", "_test_b")
