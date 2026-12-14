"""Chạy bù giờ hẹn đã trôi qua lúc máy tắt hoặc ngủ."""
from datetime import datetime, timedelta

import pytest

from drdaily import config, schedule
from test_gui import app  # noqa: F401
from test_schedule import cfg


@pytest.fixture(autouse=True)
def seen(monkeypatch, tmp_path):
    monkeypatch.setattr(schedule, "SEEN", tmp_path / "seen.json")


def at(day, clock):
    return datetime.fromisoformat(f"2026-12-{day} {clock}:30")


def late(delay=5, **own):
    return {**cfg(daily=True, **own), "catch_up": True, "catch_up_delay": delay}


def opened(c, before, now):
    """Ứng dụng chạy tới "before" rồi tắt, mở lại lúc "now"."""
    schedule.CatchUp(before).check(c, before, [])
    return schedule.CatchUp(now)


def test_runs_once_after_the_delay():
    c, now = late(), at(14, "21:00")
    k = opened(c, at(14, "05:00"), now)  # lỡ cả 05:10 lẫn 20:00
    assert k.check(c, now, []) == (["ngay"], [])
    assert k.late["ngay"][0].hour == 20 and k.at(c, "ngay") == now + timedelta(minutes=5)
    assert k.check(c, now + timedelta(minutes=4), []) == ([], [])
    end = now + timedelta(minutes=5)
    assert k.check(c, end, []) == ([], ["ngay"])
    assert k.check(c, end + timedelta(seconds=1), ["ngay"]) == ([], [])  # đang đợi máy rảnh
    k.check(c, end + timedelta(seconds=2), [])
    assert schedule.CatchUp(end + timedelta(minutes=9)).check(c, end + timedelta(minutes=9), []) == ([], [])


def test_sleep_counts_and_no_delay_runs_now():
    c = late(delay=0)
    k = schedule.CatchUp(at(14, "19:50"))
    k.check(c, at(14, "19:50"), [])
    assert k.check(c, at(14, "20:40"), []) == (["ngay"], ["ngay"])


def test_shutdown_while_waiting_is_not_forgotten():
    c = late(delay=30)
    k = opened(c, at(14, "19:00"), at(14, "21:00"))
    k.check(c, at(14, "21:00"), [])
    k.check(c, at(14, "21:10"), [])
    assert schedule.CatchUp(at(14, "21:20")).check(c, at(14, "21:20"), [])[0] == ["ngay"]


def test_nothing_to_catch_up():
    c = late()
    for before, now, conf in ((at(14, "20:01"), at(15, "04:00"), c),                        # không lỡ giờ nào
                              (at(14, "19:00"), at(15, "05:05"), c),                        # đã sang ngày game mới
                              (at(14, "19:00"), at(14, "20:00"), c),                        # đúng phút hẹn: lịch thường lo
                              (at(14, "19:00"), at(14, "21:00"), {**c, "catch_up": False}),
                              (at(14, "19:00"), at(14, "21:00"), {**c, "schedule_on": False})):
        assert opened(conf, before, now).check(conf, now, []) == ([], [])
    assert schedule.CatchUp(at(14, "21:00")).check(c, at(14, "21:00"), []) == ([], [])      # lần đầu dùng


def test_next_regular_time_replaces_the_late_run():
    c = late(delay=600)
    k = opened(c, at(14, "05:00"), at(14, "12:00"))
    k.check(c, at(14, "12:00"), [])
    assert k.check(c, at(14, "20:00"), ["ngay"]) == ([], []) and not k.late


def test_two_schedules_run_in_the_order_they_were_missed():
    c = late(delay=0, tham_hiem={"days": [0], "time": "19:30"})
    assert opened(c, at(14, "19:00"), at(14, "21:00")).check(c, at(14, "21:00"), [])[1] == ["tham_hiem", "ngay"]


def test_app_runs_the_late_schedule(app, monkeypatch):  # noqa: F811
    runs = []
    monkeypatch.setattr(app, "run_all", lambda auto=None: runs.append(auto))
    app.sched.select()
    app.late_switch.select()
    app.late_entry.delete(0, "end")
    app.late_entry.insert(0, "7")
    app._save_schedules()
    assert config.load()["catch_up"] and config.load()["catch_up_delay"] == 7
    app.late_entry.insert(0, "x")
    app._save_schedules()
    assert config.load()["catch_up_delay"] == 7
    app.catch_up = opened(app.cfg, at(14, "19:00"), at(14, "21:00"))
    app._check_schedule(at(14, "21:00"))
    app.pages["tong_quan"].refresh()
    assert not runs and app.catch_up.late
    app._check_schedule(at(14, "21:07"))
    for sec in range(1, 4):
        app._check_schedule(at(14, "21:07") + timedelta(seconds=sec))
    assert runs == ["ngay"] and not app.due and not app.catch_up.late
