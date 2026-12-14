from datetime import datetime

import numpy as np
import pytest

from drdaily import bot as B
from drdaily import kiem_vuc as K
from drdaily.vision import Match


def at(day, clock):
    return datetime.fromisoformat(f"2026-12-{day} {clock}").replace(tzinfo=B.VN)


def flow():
    return next(f for f in B.load_flows() if f["id"] == "kiem_vuc")


@pytest.mark.parametrize("day,clock,live", [
    (12, "19:59", False), (12, "20:00", True), (12, "20:14", True), (12, "20:15", False),  # thứ 7
    (13, "20:05", False), (16, "20:05", True), (17, "20:05", False),                       # chủ nhật, thứ 4, thứ 5
])
def test_only_live_on_wednesday_and_saturday_evening(day, clock, live):
    assert B.is_live(flow(), at(day, clock)) == live


def test_options_reach_the_step():
    step = B.resolve(flow())["steps"][0]
    assert (step["sword"], step["rally"], step["fight"]) == ("Tham Lam", 1, 1)
    step = B.resolve(flow(), {"kiem": "Dục Vọng", "tap_ket": "Không", "danh_nguoi": "Không"})["steps"][0]
    assert (step["sword"], step["rally"], step["fight"]) == ("Dục Vọng", 0, 0)
    assert set(flow()["options"][0]["values"]) == set(K.SWORDS)


class Eyes:
    """Bot giả: chỉ thấy các ảnh có trong danh sách."""

    def __init__(self, *seen):
        self.seen = seen

    def see(self, screen, name, step=None):
        return Match(1214, 300 if name == "kv_fight" else 196, 30, 26, 1.0) if name in self.seen else None


def screen(auto_on=False):
    img = np.full((720, 1280, 3), 100, np.uint8)
    if auto_on:
        img[196:222, 1214:1244] = (20, 60, 220)
    return img


def what(*seen, auto_on=False, waited=0, **k):
    todo = K.next_tap(Eyes(*seen), screen(auto_on), waited, **k)
    return todo and todo[0]


def test_rally_first_then_auto_then_top_player():
    assert what("kv_rally", "kv_flag", "kv_auto") == "đi tới điểm tập kết Hội"
    assert what("kv_auto", fight=True) == "bật tự động đánh boss"
    assert what("kv_auto", "kv_fight", auto_on=True, fight=True) == "khiêu chiến người trên cùng"
    assert what("kv_auto", "kv_fight", auto_on=True, fight=False) is None  # không bấm lại để khỏi tắt tự động


def test_keeps_fighting_at_the_rally_after_the_boss_dies():
    assert what("kv_here", "kv_flag", "kv_fight", fight=True) == "khiêu chiến người trên cùng"
    assert what("kv_here", "kv_flag", "kv_fight", fight=False) is None


def test_never_taps_rally_without_the_flag():
    assert what("kv_rally", "kv_move") is None  # còn chờ Hội đặt điểm
    assert what("kv_rally", "kv_move", waited=K.WAIT_RALLY) == "tự đi lên"


def test_rally_can_be_switched_off():
    assert what("kv_rally", "kv_flag", "kv_move", follow=False) == "tự đi lên"


def test_live_event_jumps_the_queue(tmp_path, monkeypatch):
    from test_core import FakeBot
    flows = [{"id": i, "name": i, "steps": []} for i in "ab"]
    flows.append({"id": "k", "name": "k", "steps": [], "opens": "20:00", "closes": "20:15"})
    for clock, order, last in (("20:05", ["k", "a", "b"], "xong"), ("20:20", ["a", "b"], B.MISSED), ("19:00", ["a", "b"], B.WAITING)):
        class Clock(datetime):
            @classmethod
            def now(cls, tz=None):
                return at(12, clock)
        monkeypatch.setattr(B, "datetime", Clock)
        bot = FakeBot()
        result = B.run_flows(bot, flows, B.State(tmp_path / f"{clock[:2]}{clock[3:]}.json"))
        assert bot.ran == order and result["k"] == last


def test_hidden_from_the_run_list_on_days_off():
    from datetime import datetime
    day = lambda d, hour=12: datetime(2026, 12, d, hour, tzinfo=B.VN)
    assert [B.is_hidden(flow(), day(d)) for d in range(14, 21)] == [True, True, False, True, True, False, True]  # thứ 2 tới chủ nhật
    assert not B.is_hidden(flow(), day(17, 4))  # trước 5h sáng thứ 5 vẫn là ngày game thứ 4
