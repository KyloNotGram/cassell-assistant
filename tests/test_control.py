"""Dừng sau trận, bỏ qua mục, và các số liệu ở Tổng Quan."""
from datetime import datetime
from pathlib import Path

import numpy as np
import pytest

from drdaily import battles, bot as B, plan, schedule
from drdaily.control import Control
from drdaily.vision import Templates, read_image
from test_core import F, FakeBot


def play(tmp_path, act, flows=("a", "b", "c"), **extra):
    """Chạy các mục giả; act(control) được gọi giữa mục đầu tiên."""
    bot, seen = FakeBot(), []
    bot.stop = Control()

    def run_flow(flow):
        bot.ran.append(flow["id"])
        if flow["id"] == flows[0]:
            act(bot.stop)
        if bot.stop.is_set():
            raise B.Stopped()

    bot.run_flow = run_flow
    try:
        B.run_flows(bot, [F(i, **extra) for i in flows], B.State(tmp_path / "s.json"), allow_spend=True,
                    on_status=lambda *a: seen.append(a))
        done = True
    except B.Stopped:
        done = False
    return bot, seen, done


def test_skip_goes_on_with_the_next_flow(tmp_path):
    bot, seen, done = play(tmp_path, lambda c: c.skip(gentle=False))
    assert bot.ran == ["a", "b", "c"] and done
    assert ("a", "đã dừng") in seen and ("b", "xong") in seen  # mục tốn Kim Cương bị ngắt phải được xem lại


def test_late_skip_does_not_eat_the_next_flow(tmp_path):
    bot, seen, done = play(tmp_path, lambda c: c.skip(gentle=True))  # mục a không có trận nào nên cứ thế xong
    assert bot.ran == ["a", "b", "c"] and done and ("b", "xong") in seen


@pytest.mark.parametrize("order", (("skip", "stop"), ("stop", "skip")))
def test_stop_beats_skip(tmp_path, order):
    def act(c):
        for name in order:
            c.skip(gentle=False) if name == "skip" else c.stop()
    bot, _, done = play(tmp_path, act)
    assert bot.ran == ["a"] and not done


def test_finish_stops_before_the_next_flow(tmp_path):
    bot, seen, done = play(tmp_path, lambda c: c.finish())
    assert bot.ran == ["a"] and not done and ("a", "xong") in seen


def test_finish_stops_between_battles():
    b = B.Bot(None, log=lambda *_: None, stop=Control())
    told = []
    b.on_report = lambda *a: told.append(a)
    b._step = lambda s: b.stop.finish() if b.progress.get("repeat", 0) == 1 else None
    run = B.Bot._repeat.__get__(b)
    with pytest.raises(B.Stopped):
        run({"times": 5, "steps": [{}]})
    assert b.progress["repeat"] == 2 and told == [(0, 5), (1, 5)]


def test_combat_names_exist():
    assert plan.EVA == {"cao_toc", "cot_truyen_kho", "hu_canh_vuot_ai", "kiem_vuc", "ngay_tu_do", "ngay_tu_do_ls"} <= plan.COMBAT
    assert plan.COMBAT <= {f["id"] for f in B.load_flows()}


def test_next_run():
    cfg = {"schedule_on": True, "schedule_time": "05:10", "schedule_time2": "20:00",
           "schedules": {"tham_hiem": {"on": True, "days": [0], "time": "01:00"}}}
    assert schedule.next_run(cfg, datetime(2026, 12, 12, 20, 0)) == (datetime(2026, 12, 13, 5, 10), "ngay")
    assert schedule.next_run(cfg, datetime(2026, 12, 13, 21, 0)) == (datetime(2026, 12, 14, 1, 0), "tham_hiem")
    assert schedule.next_run({**cfg, "schedule_on": False, "schedules": {}}, datetime(2026, 12, 12)) is None


def test_counts_recorded_wins():
    data = {"d": {"doi_khang_hoi": ["10:00  Đại Sảnh: 19407 vạn, thắng", "10:01  X, thua", "X, không rõ kết quả"],
                  "cao_toc": ["22:30  Thắng 12 trận"], "song_gio": ["10:05  Trận 1: thắng"]}}
    assert battles.wins(data, "d") == 14 and battles.wins(data, "e") == 0


def test_cost_matches_text():
    for flow in B.load_flows():
        assert bool(plan.cost(flow)) <= bool(plan.cost_text(flow))
        if plan.cost(flow):
            assert str(plan.cost(flow)) in plan.cost_text(flow)


def test_dropped_flow_is_never_started(tmp_path):
    bot, seen, done = play(tmp_path, lambda c: c.dropped.add("b"))
    assert bot.ran == ["a", "c"] and done and ("b", "bỏ qua") in seen


class FightScreen:
    """Trận đấu nuốt mất vài cú bấm đầu."""

    def __init__(self, lost):
        self.lost, self.taps = lost, []
        self.battle = np.zeros((720, 1280, 3), np.uint8)
        self.battle[0:90, 900:1280] = read_image(Path(__file__).parent / "shop" / "battle.png")
        self.end = np.zeros((720, 1280, 3), np.uint8)
        part = Templates().get("popup_blank_battle_end")
        self.end[600:600 + part.shape[0], 500:500 + part.shape[1]] = part

    def screenshot(self): return self.end if len(self.taps) > self.lost else self.battle
    def check_resolution(self, img): pass
    def tap(self, x, y): self.taps.append((x, y))
    def support_button(self): return None


@pytest.mark.parametrize("lost", (0, 3))
def test_battle_skip_is_pressed_until_it_works(lost):
    b = B.Bot(FightScreen(lost), log=lambda *_: None)
    b.sleep = lambda s: None
    b._wait_memory = lambda: None
    b._step({"do": "skip_battle", "image": ["popup_blank_battle_end"]})
    assert len(b.dev.taps) == lost + 1 and all(abs(x - 1243) < 4 and abs(y - 48) < 4 for x, y in b.dev.taps)
