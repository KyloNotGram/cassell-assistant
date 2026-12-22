"""Các lỗi 16-22/12/2026: số dính nhau, số trên nền có vệt sáng, thanh khóa chương dịch chỗ, màn chào che bản đồ."""
from pathlib import Path

import numpy as np
import pytest

from drdaily import bot as B
from drdaily import doi_khang_hoi as D
from drdaily import gian_diep as G
from drdaily import hu_canh as H
from drdaily import ngay_tu_do as N
from drdaily.reader import Reader
from drdaily.shop import BALANCE
from drdaily.vision import Templates, read_image

img = lambda path: read_image(Path(__file__).parent / f"{path}.png")
READER = Reader()


class Fake(B.Bot):
    """Mỗi cú chạm chuyển sang ảnh kế tiếp, ảnh cuối giữ nguyên."""

    def __init__(self, *screens):
        self.lines = []
        super().__init__(None, log=self.lines.append, templates=Templates())
        self.screens, self.taps = list(screens), []

    def shot(self): return self.screens[0]
    def sleep(self, s): pass

    def tap(self, *at):
        self.taps.append(at)
        if len(self.screens) > 1:
            self.screens.pop(0)

    def wait_for(self, name, step=None): return self.see(self.shot(), name, step)
    def _step(self, s): pass


def balance(number):
    screen = np.zeros((720, 1280, 3), np.uint8)
    x1, y1, x2, y2 = BALANCE["kc"]
    screen[y1:y2, x1:x2] = img(f"shop/so_du_{number}")
    return screen


@pytest.mark.parametrize("number", [18443, 24483])
def test_reads_three_glued_digits(number):
    assert READER.text(balance(number), BALANCE["kc"]) == str(number)


def test_a_covered_glued_digit_is_refused_not_dropped():
    for x in range(1185, 1204, 2):
        screen = balance(18443)
        screen[18:38, x:x + 6] = 255
        assert READER.text(screen, BALANCE["kc"]) in (None, "18443")


def test_reads_own_power_over_a_bright_streak():
    assert D.read_own(READER, img("doi_khang_hoi/doi_vet_sang")) == 24740
    assert D.read_own(READER, img("doi_khang_hoi/doi")) == 22910


def test_own_power_with_a_hidden_first_digit_is_still_refused():
    screen = img("doi_khang_hoi/doi_vet_sang")
    screen[66:96, 336:350] = screen[66:96, 330:331]  # "4740" trông như yếu hơn năm lần
    assert D.read_own(READER, screen) is None


@pytest.mark.parametrize("name", ["khoa_8_phut", "khoa_1_ngay", "khoa_3_ngay"])
def test_locked_chapter_is_not_an_error(monkeypatch, name):
    monkeypatch.setattr(H, "enter", lambda *a: True)
    bot = Fake(img(f"hu_canh/{name}"))
    H.stages(bot, 10)
    assert len(bot.taps) == 1 and "chưa mở khóa" in bot.lines[-1]


def test_welcome_screen_over_the_plaza_map_is_closed():
    bot = Fake(img("ngay_tu_do/man_chao"), img("ngay_tu_do/ban_do"))
    N.enter(bot)
    assert bot.taps == [N.HEADER]


def test_unreleased_spy_game_is_skipped_without_an_error():
    bot = Fake(img("gian_diep/sap_ra_mat"))
    G.run(bot, {"count": 3, "wait": 1})
    assert bot.taps == [] and "chưa ra mắt" in bot.lines[-1]
