from pathlib import Path

import numpy as np
import pytest

from drdaily import bot as B
from drdaily import wallet
from drdaily.reader import Reader
from drdaily.vision import read_image

STRIPS = sorted((Path(__file__).parent / "numbers").glob("*.png"))  # dải tài nguyên ở sảnh, tên tệp là số đúng


def screen(path):
    img = np.zeros((720, 1280, 3), np.uint8)
    img[12:46, 540:915] = read_image(path)
    return img


@pytest.mark.parametrize("path", STRIPS, ids=lambda p: p.stem)
def test_reads_real_screens(path):
    got = Reader().home(screen(path))
    if path.stem == "mo":  # bị popup phủ mờ
        assert got == {"kim_cuong": None, "vang": None, "the_luc": None}
    else:
        a, b, c = map(int, path.stem.split("_"))
        assert got == {"kim_cuong": a, "vang": b * 10000, "the_luc": [c, 360]}


def test_covered_digit_is_refused_not_guessed():
    for x in range(566, 612, 2):
        img = screen(STRIPS[0])
        img[18:38, x:x + 6] = 255
        assert Reader().home(img)["kim_cuong"] is None


class HomeBot:
    def __init__(self, stop=False):
        self.logs, self.stop = [], stop
        self.log = self.logs.append

    def go_home(self):
        if self.stop:
            raise B.Stopped()

    def shot(self):
        return None

    def see(self, screen, name):
        return True

    def sleep(self, sec):
        pass


class Numbers:
    def __init__(self, *values):
        self.values = list(values)

    def home(self, screen):
        return {"kim_cuong": self.values.pop(0) if self.values else None, "vang": 1, "the_luc": [1, 2]}


@pytest.fixture(autouse=True)
def own_file(tmp_path, monkeypatch):
    monkeypatch.setattr(wallet.player, "update", lambda screen: False)
    monkeypatch.setattr(wallet, "PATH", tmp_path / "w.json")


def test_meter_waits_for_steady_number():
    m = wallet.Meter(HomeBot(), Numbers(5000, 5000, 4100, 3500, 2940, 2940))
    m.start("a")
    m.finish("a")
    assert wallet.load()["days"][B.game_day()] == {"a": [2060]}
    assert wallet.load()["last"]["kim_cuong"] == 2940


def test_meter_records_unknown_instead_of_guessing():
    m = wallet.Meter(HomeBot(), Numbers(5000, 5000))
    m.start("a")
    m.finish("a")
    m.finish("khác")  # chưa từng đo: không ghi gì
    assert wallet.load()["days"][B.game_day()] == {"a": [None]}


def test_stop_while_measuring_does_not_undo_finished_flow():
    m = wallet.Meter(HomeBot(), Numbers(5000, 5000))
    m.start("a")
    m.bot.stop = True
    m.finish("a")
    assert wallet.load()["days"][B.game_day()] == {"a": [None]}


def test_spent_text():
    assert wallet.spent_text([]) == ""
    assert wallet.spent_text([2060]) == "Hôm nay đã tiêu: 2.060"
    assert "2 lần chạy: 2.060, không đo được" in wallet.spent_text([2060, None])
