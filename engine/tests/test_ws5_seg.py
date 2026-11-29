import numpy as np
import pytest

from backcast.cascade import segment as S


def test_wings_and_layer():
    m = S.wings([{"room_id": "a", "floor": 1, "polygon": [[0, 0], [0.5, 0], [0.5, 0.5], [0, 0.5]]}, {"room_id": "b", "floor": 2, "polygon": [[0, 0], [1, 0], [1, 1]]}], 1, (10, 20))
    assert m[2, 2] and not m[8, 15] and m.shape == (10, 20)
    a = np.asarray(S.layer(m))
    assert a.shape == (10, 20, 4) and a[2, 2, 3] == 255 and a[8, 15, 3] == 0


def test_infer_tiles_match_one_pass():
    torch = pytest.importorskip("torch")

    class Net(torch.nn.Module):  # per-pixel: the tiles must stitch back to the same image
        def forward(self, x):
            return x[:, :1] * 3

    rgb = np.random.default_rng(0).integers(0, 255, (300, 200, 3), np.uint8)
    whole = S.infer(Net(), rgb, tile=1024)
    tiled = S.infer(Net(), rgb, tile=160, pad=32)
    assert whole.shape == (1, 300, 200) and np.allclose(whole, tiled, atol=1e-6)


def test_straighten_gives_bars_with_door_gaps():
    m = np.zeros((40, 60), bool)
    m[10:13, 5:55] = True  # a 3 px thick wavy wall
    m[13, 20:30] = True
    door = np.zeros_like(m)
    door[:, 30:34] = True
    s = S.straighten(m, door)
    rows = np.where(s.any(1))[0]
    assert len(rows) == 2  # constant thickness 2
    assert not s[:, 30:34].any() and s[rows[0], 10] and s[rows[0], 40]
