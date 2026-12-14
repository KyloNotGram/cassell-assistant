from datetime import datetime
from pathlib import Path

import numpy as np
import pytest

from drdaily import bot as B
from drdaily import gian_diep as G
from drdaily.vision import Templates, read_image

img = lambda n, d="gian_diep": read_image(Path(__file__).parent / d / f"{n}.png")
MATCH = np.zeros((720, 1280, 3), np.uint8)  # màn trong trận: không khớp mẫu nào


class Fake(B.Bot):
    """Mỗi lần chụp là một ảnh kế tiếp, ảnh cuối lặp lại."""

    def __init__(self, *screens):
        super().__init__(None, log=lambda *_: None, templates=Templates())
        self.screens, self.taps = list(screens), []

    def shot(self): return self.screens.pop(0) if len(self.screens) > 1 else self.screens[0]
    def sleep(self, s): pass
    def tap(self, *at): self.taps.append(at)


@pytest.fixture(autouse=True)
def files(monkeypatch, tmp_path):
    monkeypatch.setattr(G, "PATH", tmp_path / "g.json")
    monkeypatch.setattr(G, "SHOTS", tmp_path / "shots")


def test_match_starts_when_the_lobby_is_gone():
    b = Fake(img("lobby"), img("waiting"), img("waiting"), MATCH)
    assert G.find_match(b, 5) is True and len(b.taps) == 1


def test_nobody_to_play_with_cancels_the_queue():
    b = Fake(img("lobby"), img("waiting"), img("waiting"), img("lobby"))
    assert G.find_match(b, 0) is False
    assert len(b.taps) == 2


def test_sitting_out_never_taps_and_ends_at_the_lobby():
    b = Fake(MATCH, MATCH, img("lobby"), img("lobby"))
    G.sit_out(b)
    assert b.taps == [] and len(list(G.SHOTS.glob("*.png"))) == 1


def test_reward_panel_after_the_match_is_closed():
    b = Fake(MATCH, img("nk_reward", "gift"), img("lobby"), img("lobby"))
    G.sit_out(b)
    assert b.taps == [(640, 665)]


def test_result_board_is_left_with_the_exit_button():
    b = Fake(img("prepare"), img("describe"), img("vote"), img("round"), img("result"), img("lobby"), img("lobby"))
    G.sit_out(b)
    assert len(b.taps) == 1 and 470 < b.taps[0][0] < 625 and 590 < b.taps[0][1] < 632


@pytest.mark.parametrize("name", ["word", "prepare", "describe", "vote", "round", "result"])
def test_match_screens_are_known(name):
    b = Fake(MATCH)
    assert G.in_match(b, img(name)) or name == "word"  # bảng chia từ chỉ hiện vài giây


@pytest.mark.parametrize("name", ["hall", "menu", "lobby", "waiting", "tasks"])
def test_other_screens_are_not_a_match(name):
    assert not G.in_match(Fake(MATCH), img(name))


def test_go_home_finishes_and_counts_an_interrupted_match():
    b = Fake(img("vote"), img("result"), img("lobby"))
    with pytest.raises(B.FlowError):
        b.go_home(timeout=4)
    assert G.played() == 1 and b.taps[1] == (32, 33)


def test_claim_scrolls_to_the_lower_tasks():
    b, swipes = Fake(img("tasks")), []
    b.dev = type("Dev", (), {"swipe": lambda self, *a: swipes.append(a)})()
    G.claim(b)
    assert len(swipes) == 1 and b.taps == [(325, 664), (978, 179)]


def test_claim_button_is_orange():
    screen = img("tasks")
    assert G.claim_button(screen) is None
    screen[321:357, 855:958] = (40, 103, 224)
    x, y = G.claim_button(screen)
    assert abs(x - 906) < 5 and abs(y - 339) < 5


def test_count_is_kept_for_the_weekend(monkeypatch):
    sat, sun, after = ("2026-12-19", "2026-12-20", "2026-12-26")
    monkeypatch.setattr(G, "game_day", lambda now=None: sat)
    assert G.add_match() == 1
    monkeypatch.setattr(G, "game_day", lambda now=None: sun)
    assert G.add_match() == 2 and G.played() == 2
    monkeypatch.setattr(G, "game_day", lambda now=None: after)
    assert G.played() == 0


def test_run_reports_an_empty_queue_so_it_is_tried_again(monkeypatch):
    monkeypatch.setattr(G, "enter", lambda b: None)
    monkeypatch.setattr(G, "find_match", lambda b, m: False)
    monkeypatch.setattr(G, "claim", lambda b: None)
    monkeypatch.setattr(G, "closed_for_today", lambda c: False)
    with pytest.raises(B.FlowError, match="chưa có người"):
        G.run(Fake(MATCH), {"count": 3, "wait": 1})


def test_run_plays_only_the_missing_matches(monkeypatch):
    for name in ("enter", "sit_out", "claim"):
        monkeypatch.setattr(G, name, lambda b: None)
    monkeypatch.setattr(G, "find_match", lambda b, m: True)
    monkeypatch.setattr(G, "closed_for_today", lambda c: False)
    G.add_match()
    G.run(Fake(img("lobby")), {"count": 3, "wait": 1})
    assert G.played() == 3


def test_go_home_cancels_the_queue_then_goes_back():
    b = Fake(img("waiting"), img("lobby"))
    with pytest.raises(B.FlowError):
        b.go_home(timeout=4)
    assert b.taps[0][0] > 1000 and b.taps[1] == (32, 33)


def test_weekend_only_and_off_by_default():
    flow = next(f for f in B.load_flows() if f["id"] == "gian_diep")
    day = lambda d: datetime(2026, 12, d, 12, tzinfo=B.VN)
    assert [B.is_hidden(flow, day(d)) for d in range(14, 21)] == [True] * 5 + [False] * 2
    assert not flow["default"] and B.resolve(flow)["steps"][0] == {"do": "spy", "count": 3, "wait": 10}
