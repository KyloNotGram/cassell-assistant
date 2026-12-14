import copy
import json
from datetime import datetime

import pytest

from drdaily import bot as B
from drdaily import config, plan, schedule


def cfg(daily=False, **own):
    c = copy.deepcopy(config.DEFAULTS)
    c["schedule_on"] = daily
    for key, value in own.items():
        c["schedules"][key].update(on=True, **value)
    return c


def at(day, clock):
    return datetime.fromisoformat(f"2026-12-{day} {clock}:30")  # 14/12/2026 là thứ 2


def ids(flows):
    return {f["id"] for f in flows}


def test_each_schedule_has_its_own_days_and_time():
    c = cfg(daily=True, tham_hiem={"days": [0, 6], "time": "05:10"})
    assert schedule.due(c, at(14, "05:10")) == ["ngay", "tham_hiem"]
    assert schedule.due(c, at(15, "05:10")) == ["ngay"]
    assert schedule.due(c, at(20, "05:10")) == ["ngay", "tham_hiem"]
    assert schedule.due(cfg(), at(14, "05:10")) == [] and not schedule.any_on(cfg())


def test_daily_leaves_out_tabs_with_their_own_schedule():
    flows = B.load_flows()
    tab = lambda key: {f["id"] for f in flows if plan.section_of(f) == key}
    assert ids(schedule.pick(cfg(daily=True), flows, "ngay")) == ids(flows)
    both = cfg(daily=True, tham_hiem={})
    assert ids(schedule.pick(both, flows, "ngay")) == ids(flows) - tab("tham_hiem")
    assert ids(schedule.pick(both, flows, "tham_hiem")) == {"cao_toc", "cot_truyen_kho", "hu_canh_vuot_ai"}
    no_days = cfg(daily=True, tham_hiem={"days": []})  # bật mà chưa chọn ngày: đừng để tab này không bao giờ chạy
    assert tab("tham_hiem") <= ids(schedule.pick(no_days, flows, "ngay"))


def test_time_format():
    assert all(map(schedule.valid_time, ("05:10", "23:59"))) and not any(map(schedule.valid_time, ("5:10", "24:00", "", "ab")))


def test_old_config_keeps_its_speed(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PATH", tmp_path / "c.json")
    for saved, expected in (({"fast": False}, "Chậm"), ({"fast": True}, "Thường"), ({"speed": "Rất nhanh"}, "Rất nhanh"),
                            ({"speed": "gì đó"}, "Thường"), ({}, "Thường")):
        config.PATH.write_text(json.dumps(saved), encoding="utf-8")
        assert config.load()["speed"] == expected


class Clock(B.Bot):
    """Bot thật, chỉ ghi lại các khoảng chờ."""
    def __init__(self, speed):
        class Dev:
            def tap(self, x, y): pass
            def support_button(self): return None

        class Event:
            waits = []
            def is_set(self): return False
            def wait(self, sec): self.waits.append(round(sec, 2))

        Event.waits = []
        super().__init__(Dev(), log=lambda *_: None, stop=Event(), templates=object(), **config.pace({"speed": speed}))
        self.waits = Event.waits


@pytest.mark.parametrize("speed,first", [("Thường", 2), ("Nhanh", 1.4), ("Rất nhanh", 0.9)])
def test_only_the_wait_right_after_a_tap_gets_shorter(speed, first):
    b = Clock(speed)
    b.tap(1, 1)
    b.sleep(2)
    b.sleep(2)  # vòng lặp dò màn hình: giữ nguyên, không thì hết giờ chờ sớm
    assert b.waits == [first, 2]


def test_trading_and_pay_pages_never_speed_up():
    b = Clock("Rất nhanh")
    b.careful = True
    b.tap(1, 1)
    b.sleep(2)
    b.careful, b.fence = False, ([0, 0, 9, 9],)
    b.tap(1, 1)
    b.sleep(2)
    assert b.waits == [2, 2]
    by = {f["id"]: B.resolve(f) for f in B.load_flows()}
    assert all(B.is_trade(by[i]) for i in ("gia_cong", "shop_tinh_hach", "shop_doi_khang", "shop_thu", "tro_ly"))
    assert not B.is_trade(by["odin"])


def test_fixed_step_waits_in_full_unless_the_next_screen_is_checked(monkeypatch):
    for step, wait in (({}, 4), ({"expect": "man_moi"}, 1.8)):
        b = Clock("Rất nhanh")
        monkeypatch.setattr(b, "wait_for", lambda *a: True)
        b._step({"do": "tap_xy", "at": [1, 1], "require": "x", "after": 4, "fixed": True, **step})
        assert b.waits == [wait]


def test_removed_schedule_is_dropped_from_saved_config(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PATH", tmp_path / "c.json")
    config.PATH.write_text(json.dumps({"schedules": {"tuan": {"on": True}, "tham_hiem": {"on": True, "time": "21:00"}}}), encoding="utf-8")
    assert config.load()["schedules"] == {"tham_hiem": {"on": True, "days": [0, 1, 2, 3, 4, 5, 6], "time": "21:00"}}
