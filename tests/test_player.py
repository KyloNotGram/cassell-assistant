from pathlib import Path

import numpy as np
import pytest

from drdaily import player
from drdaily.vision import read_image

img = lambda n: read_image(Path(__file__).parent / "player" / f"{n}.png")


@pytest.fixture(autouse=True)
def folder(monkeypatch, tmp_path):
    monkeypatch.setattr(player, "FOLDER", tmp_path)


def test_same_letters_on_different_backgrounds():
    a, b = player.extract(img("nha")), player.extract(img("nha_xanh"))
    assert abs(a["name"].shape[1] - b["name"].shape[1]) <= 12  # tên dừng trước huy hiệu
    assert 110 * player.SCALE < a["name"].shape[1] < 130 * player.SCALE
    assert 70 * player.SCALE < a["power"].shape[1] < 85 * player.SCALE  # chỉ còn "23050 vạn", không có "LC"
    assert a["power"].shape[1] == pytest.approx(b["power"].shape[1], abs=6)


def test_unclear_screen_keeps_the_old_picture():
    assert player.stamp() == 0 and player.load() is None
    assert player.update(img("nha"))
    before = player.stamp()
    assert not player.update(np.zeros((720, 1280, 3), np.uint8)) and not player.update(img("khac"))
    assert player.stamp() == before and set(player.load()) == {"avatar", "name", "power"}
