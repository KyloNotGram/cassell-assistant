from datetime import datetime

from drdaily import bot as B
from drdaily import events as E

at = lambda day, hour, minute=0: datetime(2026, 12, day, hour, minute, tzinfo=B.VN)
EVENT = {e[0]: e for e in E.EVENTS}


def open_on(day):
    return {name for name, e in EVENT.items() if E.state(e, at(day, 12))}


def test_calendar_matches_the_game():
    """Bảng Lịch Sự Kiện trong game, tuần 13–19/12/2026."""
    hunt, guild, sword, free, cross, table, fun = EVENT
    assert [open_on(d) for d in range(13, 20)] == [
        {hunt, free, cross, fun}, {hunt, table}, {guild}, {hunt, sword, table}, {guild}, {hunt, table}, {guild, sword, table, fun}]


def test_state_follows_the_clock():
    free, hunt = EVENT["Ngày Tự Do"], EVENT["Săn Bắn Thế Giới"]
    assert [E.state(free, at(13, h, m)) for h, m in ((19, 54), (19, 55), (20, 19), (20, 20))] == [E.SOON, E.LIVE, E.LIVE, E.OVER]
    assert E.state(hunt, at(13, 23, 59)) == E.LIVE
    assert E.state(hunt, at(14, 0)) == E.OVER  # trước 5h sáng vẫn là ngày game hôm trước
    assert E.state(hunt, at(14, 5)) == E.SOON


def test_today_lists_only_todays_events():
    assert E.today(at(15, 12)) == [("Đối Kháng Hội", "10:00–23:00", E.LIVE)]
    assert [e[0] for e in E.today(at(13, 12))] == ["Săn Bắn Thế Giới", "Ngày Tự Do", "Ngày Tự Do Liên Server", "Game Giải Trí"]
    assert E.day_name(at(14, 3)) == "CN 13/12" and E.MOST == 4


def test_days_agree_with_the_flows():
    flows = {f["id"]: f for f in B.load_flows()}
    for name, fid in (("Đối Kháng Hội", "doi_khang_hoi"), ("Thí Luyện Kiếm Vực", "kiem_vuc"), ("Ngày Tự Do", "ngay_tu_do"), ("Ngày Tự Do Liên Server", "ngay_tu_do_ls"), ("Đấu Trường Bàn Tròn", "ban_tron")):
        assert set(EVENT[name][1]) == set(range(7)) - set(flows[fid]["closed"])
