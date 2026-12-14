import itertools
import json
from datetime import datetime

import numpy as np
import pytest

from drdaily import bot as B
from drdaily.record import TouchParser, to_screen
from drdaily.vision import Templates, write_image


def noise(h, w, seed=1):
    return np.random.default_rng(seed).integers(0, 255, (h, w, 3), np.uint8)


@pytest.fixture
def tpl(tmp_path):
    for i, name in enumerate(["home_anchor", "home_icons", "btn_home", "assistant_title", "lixi_title", "popup_tap_x", "nut"]):
        write_image(tmp_path / f"{name}.png", noise(30, 60, i + 10))
    return Templates(tmp_path)


def screen(tpl, **at):
    img = np.full((720, 1280, 3), 90, np.uint8)
    for name, (x, y) in at.items():
        img[y:y + 30, x:x + 60] = tpl.get(name)
    return img


class FakeDevice:
    """Trả lần lượt các màn hình; mỗi cú chạm chuyển sang màn kế tiếp."""

    def __init__(self, screens, running=True):
        self.screens, self.taps, self.running = list(screens), [], running

    def screenshot(self):
        return self.screens[min(len(self.taps), len(self.screens) - 1)]

    def check_resolution(self, img):
        pass

    def tap(self, x, y):
        self.taps.append((x, y))

    def support_button(self):
        return None

    def game_running(self):
        return self.running


def make(tpl, screens):
    bot = B.Bot(FakeDevice(screens), log=lambda *_: None, templates=tpl)
    bot.sleep = lambda s: None
    bot._wait_memory = lambda: None  # kết quả không được phụ thuộc bộ nhớ trống của máy
    return bot


def test_find_ignores_dimmed_button(tpl):
    img = screen(tpl, nut=(100, 200))
    assert tpl.find(img, "nut").center == (130, 215)
    dim = (img * 0.3).astype(np.uint8)
    assert tpl.find(dim, "nut") is None
    assert tpl.is_dimmed(dim, "nut")


def test_find_all_counts_each_once(tpl):
    img = screen(tpl, nut=(100, 200))
    img[200:230, 400:460] = tpl.get("nut")
    assert [m.x for m in tpl.find_all(img, "nut")] == [100, 400]


def test_region_offsets_result(tpl):
    img = screen(tpl, nut=(100, 200))
    assert tpl.find(img, "nut", region=[50, 150, 300, 300]).center == (130, 215)
    assert tpl.find(img, "nut", region=[300, 0, 600, 600]) is None


def test_flat_screen_matches_nothing(tpl):
    for value in (0, 90, 255):
        img = np.full((720, 1280, 3), value, np.uint8)
        assert not any(tpl.find(img, n) for n in tpl.names())


def test_go_home_taps_home_button(tpl):
    bot = make(tpl, [screen(tpl, btn_home=(200, 20)), screen(tpl, home_anchor=(900, 200))])
    bot.go_home()
    assert bot.dev.taps == [(230, 35)]


def test_go_home_closes_dimmed_popup(tpl):
    dim = (screen(tpl, home_icons=(985, 10)) * 0.3).astype(np.uint8)
    bot = make(tpl, [dim, screen(tpl, home_anchor=(900, 200))])
    bot.go_home()
    assert bot.dev.taps == [B.BLANK]


def test_go_home_never_taps_unknown_screen(tpl):
    bot = make(tpl, [screen(tpl)])
    with pytest.raises(B.FlowError):
        bot.go_home(timeout=0.2)
    assert bot.dev.taps == []


def test_tap_xy_refuses_wrong_screen(tpl):
    bot = make(tpl, [screen(tpl)])
    with pytest.raises(B.FlowError):
        bot._step({"do": "tap_xy", "at": [1, 1], "require": "home_anchor", "timeout": 0.1})
    assert bot.dev.taps == []


def test_tap_all_stops_when_gone(tpl):
    a = screen(tpl, nut=(100, 200))
    bot = make(tpl, [a, a, a, screen(tpl)])
    bot._step({"do": "tap_all", "image": "nut"})
    assert len(bot.dev.taps) == 3


def test_flow_needs_require_for_blind_taps(tmp_path):
    p = tmp_path / "x.json"
    p.write_text(json.dumps({"name": "x", "steps": [{"do": "tap_xy", "at": [1, 2]}]}), encoding="utf-8")
    with pytest.raises(B.FlowError):
        B.load_flow(p)


def test_shipped_flows_valid_and_templates_exist():
    names = set(Templates().names())
    flows = B.load_flows()
    assert len({f["id"] for f in flows}) == len(flows)

    def images(steps):
        for s in steps:
            for key in ("image", "require", "expect", "unless", "until", "while"):
                value = s.get(key, [])
                yield from [value] if isinstance(value, str) else value
            yield from images(s.get("steps", []))

    for f in flows:
        options = f.get("options", [])
        for combo in itertools.product(*[o.get("values") or ([o["default"]] if "choices" in o else map(str, o["range"])) for o in options]):
            chosen = dict(zip([o["key"] for o in options], combo))
            missing = set(images(B.resolve(f, chosen)["steps"])) - names
            assert not missing, (f["id"], chosen, missing)



def test_game_day_changes_at_5am():
    assert B.game_day(datetime(2026, 12, 12, 4, 59, tzinfo=B.VN)) == "2026-12-11"
    assert B.game_day(datetime(2026, 12, 12, 5, 0, tzinfo=B.VN)) == "2026-12-12"


class FakeBot:
    def __init__(self, fail=(), running=True):
        self.ran, self.fail, self.ready = [], set(fail), 0
        self.dev = FakeDevice([None], running)
        self.log = lambda *_: None

    def run_flow(self, flow):
        self.ran.append(flow["id"])
        if flow["id"] in self.fail:
            raise B.FlowError("hỏng")

    def ensure_ready(self):
        self.ready += 1

    def save_error(self, label):
        pass


def F(i, **k):
    return {"id": i, "name": i, "steps": [], **k}


def test_failure_does_not_stop_other_flows(tmp_path):
    bot = FakeBot(fail=["a"])
    assert B.run_flows(bot, [F("a"), F("b")], B.State(tmp_path / "s.json")) == {"a": "lỗi", "b": "xong"}


def test_spending_flow_needs_permission(tmp_path):
    bot = FakeBot()
    assert B.run_flows(bot, [F("a", spends=True)], B.State(tmp_path / "s.json")) == {"a": "bỏ qua"}
    assert bot.ran == []


def test_done_flow_not_repeated_same_day(tmp_path):
    st, bot = B.State(tmp_path / "s.json"), FakeBot()
    B.run_flows(bot, [F("a")], st)
    B.run_flows(bot, [F("a")], st)
    assert bot.ran == ["a"]


def test_crash_retries_free_flow_but_never_spending_flow(tmp_path):
    free = FakeBot(fail=["a"], running=False)
    B.run_flows(free, [F("a")], B.State(tmp_path / "1.json"))
    assert free.ran == ["a", "a"]
    paid = FakeBot(fail=["a"], running=False)
    B.run_flows(paid, [F("a", spends=True)], B.State(tmp_path / "2.json"), allow_spend=True)
    assert paid.ran == ["a"] and paid.ready == 1


def test_touch_rotation():
    assert to_screen(533, 41, 720, 1280, 1) == (41, 187)
    assert to_screen(187, 1239, 720, 1280, 3) == (41, 187)


def feed(lines):
    ups, downs = [], []
    p = TouchParser(lambda: downs.append(1), lambda *a: ups.append(a))
    for l in lines:
        p.feed("[ 1.0] EV_ABS " + l if l.startswith("ABS") else "[ 1.0] EV_SYN " + l)
    return downs, ups


def test_touch_parser_tap_swipe_and_same_spot():
    down = ["ABS_MT_TRACKING_ID 0000004d", "ABS_MT_POSITION_X 00000215", "ABS_MT_POSITION_Y 00000029", "SYN_REPORT 00000000"]
    up = ["ABS_MT_TRACKING_ID ffffffff", "SYN_REPORT 00000000"]
    again = ["ABS_MT_TRACKING_ID 0000004e", "SYN_REPORT 00000000"]  # chạm lại đúng chỗ cũ: kernel không gửi lại X/Y
    move = ["ABS_MT_POSITION_Y 00000100", "SYN_REPORT 00000000"]
    downs, ups = feed(down + up + again + up + down + move + up)
    assert len(downs) == 3
    assert ups == [(0x215, 0x29, 0x215, 0x29)] * 2 + [(0x215, 0x29, 0x215, 0x100)]


def test_tap_random_only_hits_matches(tpl):
    img = screen(tpl, nut=(100, 200))
    img[200:230, 400:460] = tpl.get("nut")
    hit = set()
    for _ in range(40):
        bot = make(tpl, [img])
        bot._step({"do": "tap_random", "image": "nut"})
        hit.update(bot.dev.taps)
    assert hit == {(130, 215), (430, 215)}


def test_unless_skips_step(tpl):
    bot = make(tpl, [screen(tpl, nut=(100, 200), lixi_title=(600, 50))])
    bot._step({"do": "tap", "image": "nut", "unless": "lixi_title"})
    assert bot.dev.taps == []
    bot = make(tpl, [screen(tpl, nut=(100, 200))])
    bot._step({"do": "tap", "image": "nut", "unless": "lixi_title"})
    assert bot.dev.taps == [(130, 215)]


def test_tap_all_offset(tpl):
    bot = make(tpl, [screen(tpl, nut=(100, 200)), screen(tpl, home_anchor=(0, 0))])
    bot._step({"do": "tap_all", "image": "nut", "offset": [-35, 30]})
    assert bot.dev.taps == [(95, 245)]


def test_resolve_uses_choice_and_falls_back_to_default():
    flow = {"steps": [{"image": "x_${a}", "times": "${n}"}], "options": [
        {"key": "a", "default": "Một", "values": {"Một": "1", "Hai": "2"}},
        {"key": "n", "default": "ba", "values": {"ba": 3}}]}
    assert B.resolve(flow, {"a": "Hai"})["steps"] == [{"image": "x_2", "times": 3}]
    assert B.resolve(flow, {"a": "lạ"})["steps"] == [{"image": "x_1", "times": 3}]


def test_repeat_resumes_after_crash(tpl):
    bot = make(tpl, [screen(tpl, nut=(100, 200))])
    bot.progress = {"repeat": 1}
    bot._step({"do": "repeat", "times": 3, "steps": [{"do": "tap", "image": "nut"}]})
    assert len(bot.dev.taps) == 2


def test_expect_taps_again_when_tap_is_lost(tpl):
    old, new = screen(tpl, nut=(100, 200)), screen(tpl, lixi_title=(600, 50))
    bot = make(tpl, [old, old, new])
    bot.wait_for = lambda name, step=None: bot.see(bot.shot(), name, step)
    bot._step({"do": "tap", "image": "nut", "expect": "lixi_title"})
    assert len(bot.dev.taps) == 2


def test_frozen_dialog_is_answered_first(tpl, tmp_path):
    write_image(tmp_path / "popup_tap_anr.png", noise(30, 60, 99))
    t = Templates(tmp_path)
    bot = make(t, [screen(t, popup_tap_anr=(300, 400)), screen(t, nut=(100, 200))])
    assert bot.see(bot.shot(), "nut")
    assert bot.dev.taps == [(330, 415)]


def test_flow_opens_at_ten():
    at = lambda h, m=0: datetime(2026, 12, 12, h, m, tzinfo=B.VN)
    flow = {"opens": "10:00"}
    assert [B.is_open(flow, at(*t)) for t in [(4, 59), (5, 0), (9, 59), (10, 0), (23, 0), (0, 30)]] == [True, False, False, True, True, True]
    assert B.is_open({}, at(6))


def test_repeat_flow_runs_again_but_not_before_open(tmp_path, monkeypatch):
    state = B.State(tmp_path / "s.json")
    flows = [{"id": "a", "name": "A", "steps": [], "repeat": True}, {"id": "b", "name": "B", "steps": []},
             {"id": "c", "name": "C", "steps": [], "repeat": True, "opens": "10:00"}]
    for f in flows:
        state.mark(f["id"], "xong")
    monkeypatch.setattr(B, "is_open", lambda f, now=None: "opens" not in f)
    bot = FakeBot()
    result = B.run_flows(bot, flows, state)
    assert bot.ran == ["a"] and result["c"] == B.WAITING
    assert state.today()["c"] == "xong"


def test_mark_fixed_keeps_slow_steps_that_could_double_tap():
    steps = [{"image": "a"}, {"image": "b"}, {"image": "b"}, {"image": "c"}]
    assert [bool(s.get("fixed")) for s in B.mark_fixed(steps)] == [False, True, False, True]


def test_decode_raw_screencap():
    from drdaily.device import decode_raw
    img = noise(4, 6)
    raw = np.array([6, 4, 1, 1], np.uint32).tobytes() + np.dstack([img[..., ::-1], np.full((4, 6), 255, np.uint8)]).tobytes()
    assert (decode_raw(raw) == img).all()
    assert decode_raw(raw[:-1]) is None


def test_scan_tap_stops_at_end_of_list(tpl):
    a, b = screen(tpl, lixi_title=(600, 50)), screen(tpl, lixi_title=(600, 50), nut=(400, 300))
    pages = [a, b, a, a]
    bot = make(tpl, pages)
    at = {"i": 0}
    bot.dev.screenshot = lambda: pages[min(at["i"], 3)]
    bot.dev.swipe = lambda *_: at.update(i=at["i"] + 1)
    bot.dev.tap = lambda x, y: (bot.dev.taps.append((x, y)), at.update(i=at["i"] + 1))
    bot._step({"do": "scan_tap", "image": "nut", "require": "lixi_title", "region": [380, 200, 500, 500], "from": [1, 1], "to": [1, 1]})
    assert bot.dev.taps == [(430, 315)]
