"""Plan geometry and layers (no data, no network)."""
import numpy as np
import pytest
from PIL import Image, ImageDraw

from backcast.cascade import plan as P
from backcast.cascade.room_map import buyer_key, product_class
from backcast.cascade.signals import page_of

pytestmark = pytest.mark.pure


def _sheet() -> Image.Image:
    img = Image.new("L", (400, 300), 245)
    d = ImageDraw.Draw(img)
    d.rectangle([50, 50, 350, 250], outline=10, width=8)   # thick outer wall
    d.line([200, 50, 200, 250], fill=120, width=1)           # thin grey line
    return img


def test_ink_alpha_follows_darkness():
    a = np.asarray(P.ink_layer(_sheet()).getchannel("A"))
    assert a[50, 100] > 200 and a[150, 120] == 0


def test_walls_keep_thick_drop_thin_and_cleared_zone():
    img = _sheet()
    w = np.asarray(P.walls_layer(img, []).getchannel("A"))
    assert w[52, 150] > 100 and w[150, 200] < 50
    dropped = np.asarray(P.walls_layer(img, [], drop=[[[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]]]).getchannel("A"))
    assert dropped.max() < 50
    banded = np.asarray(P.walls_layer(img, [[[0.125, 0.1667], [0.875, 0.1667], [0.875, 0.8333], [0.125, 0.8333]]],
                                      drop=[[[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]]]).getchannel("A"))
    assert banded[52, 150] > 100  # the band along a known outline brings the wall back


def test_polygon_checks():
    sq = [[0.1, 0.1], [0.5, 0.1], [0.5, 0.5], [0.1, 0.5]]
    assert P.closed_ok(sq) and not P.closed_ok([[0.1, 0.1], [0.2, 0.2], [0.1, 0.1]])
    assert not P.closed_ok([[0.1, 0.1], [1.2, 0.1], [0.5, 0.5]])
    assert P.overlap_share(sq, [[0.3, 0.3], [0.7, 0.3], [0.7, 0.7], [0.3, 0.7]]) == pytest.approx(0.25, abs=0.03)
    assert P.overlap_share(sq, [[0.6, 0.6], [0.9, 0.6], [0.9, 0.9], [0.6, 0.9]]) == 0


def test_snap_rect_moves_to_wall():
    walls = np.zeros((300, 400), dtype=np.float32)
    walls[50, 50:350] = walls[250, 50:350] = 1
    walls[50:250, 50] = walls[50:250, 350] = 1
    out = P.snap_rect([[0.14, 0.18], [0.86, 0.18], [0.86, 0.82], [0.14, 0.82]], walls)
    assert out[0] == pytest.approx([0.125, 0.1667], abs=0.005) and out[2] == pytest.approx([0.875, 0.8333], abs=0.005)


def test_buyer_key_and_classes():
    assert buyer_key("Tampereen korkeakoulusäätiö sr") == buyer_key("Tampere University Foundation sr") == "university|tampere"
    assert buyer_key("HUS-Kiinteistöt Oy") == buyer_key("HUS-yhtymä") == "hospital|hus"
    assert buyer_key("Pirkanmaan sairaanhoitopiiri") == buyer_key("Pirkanmaan hyvinvointialue")
    assert buyer_key("Suomen Yliopistokiinteistöt Oy") is None and buyer_key("Tampereen kaupunki") is None
    assert product_class("33152000") == "incubator" and product_class("38511000") == "electron_microscope"
    assert product_class("42514000") == "biosafety_cabinet" and product_class("34110000") == "other"


def test_page_of():
    text = "--- page 1 ---\nabc\n--- page 2 ---\nkalusteet hankitaan erikseen"
    assert page_of(text, text.index("kalusteet")) == 2 and page_of("no marks", 3) is None
