import copy
import json

import pytest

from drdaily import bot as B
from drdaily import config, history, plan


def cfg(**k):
    return {**copy.deepcopy(config.DEFAULTS), **k}


def F(i, **k):
    return {"id": i, "name": i, "steps": [], "default": True, **k}


def ids(flows):
    return [f["id"] for f in flows]


def test_auto_run_holds_back_unfinished_spending_flow():
    paid, free = F("a", spends=True), F("b")
    for status in plan.UNSURE:
        assert plan.hold_back([paid, free], {"a": status, "b": status}) == ([free], [paid])
    for done in ({}, {"a": "xong"}):  # chưa chạy, hoặc đã xong: vẫn chạy như thường
        assert plan.hold_back([paid, free], done) == ([paid, free], [])


def test_tournament_waits_for_ten_and_others_still_run(tmp_path, monkeypatch):
    from datetime import datetime
    from test_core import FakeBot
    flows = [f for f in B.load_flows() if "closes" not in f and not f.get("hide_closed")]  # sự kiện theo ngày có kiểm thử riêng
    is_open = B.is_open
    for hour, opened in ((5, False), (9, False), (10, True), (20, True)):
        monkeypatch.setattr(B, "is_open", lambda f, now=None, h=hour: is_open(f, datetime(2026, 12, 12, h, 10, tzinfo=B.VN)))
        bot, logs = FakeBot(), []
        bot.log = logs.append
        result = B.run_flows(bot, flows, B.State(tmp_path / f"{hour}.json"), allow_spend=True)
        assert ("giai_dau" in bot.ran) == opened
        assert len(bot.ran) == len(flows) - (not opened)
        assert (result["giai_dau"] == B.WAITING) == (not opened)
        assert any("Giải Đấu" in l and "10:00" in l for l in logs) == (not opened)


def test_shipped_flows_fit_the_menu():
    flows = B.load_flows()
    for f in flows:
        assert f.get("section", "tin_chi") in plan.SECTION_KEYS
        assert "batch" not in f
    by = {f["id"]: f for f in flows}
    assert plan.section_of(by["li_xi_hoi"]) == "nhan_thuong"
    assert by["li_xi_hoi"]["repeat"] and by["tro_ly"]["repeat"]
    assert "2060" in plan.cost_text(by["tro_ly"])


def test_history_keeps_days(tmp_path, monkeypatch):
    monkeypatch.setattr(history, "PATH", tmp_path / "h.json")
    monkeypatch.setattr(history, "STATE", tmp_path / "s.json")
    assert history.sync() == {}
    for day, done in [("2026-12-11", {"a": "xong"}), ("2026-12-12", {"a": "xong", "b": "lỗi"})]:
        history.STATE.write_text(json.dumps({"day": day, "done": done}), encoding="utf-8")
        history.sync()
    assert list(history.load()) == ["2026-12-11", "2026-12-12"]
    assert history.count(history.load()["2026-12-12"]) == (1, 1)


def test_todo_lists_are_tuples():
    assert all(isinstance(s.todo, tuple) for s in plan.SECTIONS)


def test_menu_order():
    assert [s.title for s in plan.SECTIONS] == [
        "Tổng Quan", "Nhiệm Vụ", "Phúc Lợi", "Shop", "VIP", "Nâng Cao", "Sự Kiện",
        "PvP", "Thám Hiểm", "Lối Chơi Hạn Giờ",
        "Lịch Hẹn", "Cộng Đồng", "Hướng Dẫn", "Cài Đặt"]


@pytest.mark.parametrize("names, ran", (
    (("giai_dau", "boc_que", "tin_chi"), ["giai_dau", "tin_chi"]),  # còn trong danh sách: nhận ở cuối như thường
    (("giai_dau",), ["giai_dau", "tin_chi"]),                       # chạy riêng Giải Đấu
    (("tin_chi", "boc_que"), [])))                                  # không đánh Giải Đấu thì không nhận lại
def test_credits_are_claimed_again_after_the_tournament(tmp_path, names, ran):
    from test_core import FakeBot
    by = {f["id"]: {k: v for k, v in f.items() if k != "opens"} for f in B.load_flows()}
    state, bot = B.State(tmp_path / "s.json"), FakeBot()
    state.mark("tin_chi", "xong")
    state.mark("boc_que", "xong")
    B.run_flows(bot, [by[i] for i in names], state, skip={"tin_chi"})
    assert bot.ran == ran


def test_once_a_day_flows_rerun_only_when_unfinished(tmp_path):
    from test_core import FakeBot
    names = ("tin_chi_1", "giai_dau", "doi_khang_hoi", "tin_chi")
    by = {f["id"]: f for f in B.load_flows()}
    # Bỏ giờ mở cửa để kiểm thử không phụ thuộc lúc chạy.
    flows = [{k: v for k, v in by[i].items() if k not in ("opens", "closes", "closed")} for i in names]
    for before, runs in (("xong", False), ("lỗi", True), ("đã dừng", True), (None, True)):
        state, bot = B.State(tmp_path / f"{before}.json"), FakeBot()
        if before:
            for i in names:
                state.mark(i, before)
        B.run_flows(bot, flows, state)
        assert bot.ran == (list(names) if runs else [])


def test_resume_goes_on_from_the_interrupted_flow():
    flows = [{"id": i, "order": n} for i, n in (("shop", 16), ("odin", 41), ("giai_dau", 42), ("song_gio", 44), ("tin_chi", 90), ("xa", 99))]
    order = lambda status: [f["id"] for f in plan.resume_order(flows, status)]
    assert order({"shop": "lỗi", "odin": "đã dừng"}) == ["odin", "giai_dau", "song_gio", "shop", "tin_chi", "xa"]
    assert order({"shop": "lỗi", "odin": "lỗi", "giai_dau": "chờ giờ mở", "song_gio": "đã dừng"}) == [
        "song_gio", "giai_dau", "shop", "odin", "tin_chi", "xa"]
    assert order({"shop": "lỗi", "tin_chi": "đã dừng"})[0] == "tin_chi"
    flows = [{"id": i, "order": n} for i, n in (("dien_tap", 40), ("het_the_luc", 51.5), ("hu_canh_boss", 52), ("tin_chi", 90))]
    assert order({"dien_tap": "lỗi"}) == ["dien_tap", "het_the_luc", "hu_canh_boss", "tin_chi"]  # thử lại khi còn Thể Lực
