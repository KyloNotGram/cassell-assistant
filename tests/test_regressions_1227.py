"""Các lỗi gặp khi chạy thật 24–27/12/2026."""
from pathlib import Path

import numpy as np
import pytest

from drdaily import ban_tron, bot as B
from drdaily import gian_diep as G
from drdaily import lop_hoc as L
from drdaily.device import DeviceError
from drdaily.vision import Templates, read_image

img = lambda n: read_image(Path(__file__).parent / f"{n}.png")
BLANK = np.zeros((720, 1280, 3), np.uint8)


class Fake(B.Bot):
    def __init__(self, *screens):
        self.lines = []
        super().__init__(None, log=self.lines.append, templates=Templates())
        self.screens, self.taps, self.steps = list(screens), [], []

    def _shot(self): return self.screens.pop(0) if len(self.screens) > 1 else self.screens[0]
    def sleep(self, s): pass
    def tap(self, *at): self.taps.append(at)
    def _step(self, s): self.steps.append(s.get("image"))


def test_soon_label_belongs_to_its_own_card():
    b = Fake(BLANK)
    spy_open, spy_soon = img("gian_diep/lop_hoc_khoa"), img("gian_diep/sap_ra_mat")
    assert not G.locked(b, spy_open, "gd_spy") and G.locked(b, spy_open, "lh_card")
    assert G.locked(b, spy_soon, "gd_spy")
    assert not G.locked(b, img("lop_hoc/games"), "lh_card")


def test_open_spy_game_is_entered_and_closed_classroom_is_skipped():
    b = Fake(img("gian_diep/lop_hoc_khoa"))
    assert G.enter(b) is True and b.steps[-1] == "gd_spy"
    b = Fake(img("gian_diep/lop_hoc_khoa"))
    L.run(b, {})
    assert "lh_card" not in b.steps and b.taps == []


def test_notice_board_on_the_login_screen_is_closed():
    b = Fake(BLANK)
    assert b.dismiss_popup(img("popup/thong_bao")) and b.taps == [B.NOTICE_CLOSE]


def test_waits_without_tapping_while_the_game_reconnects():
    lost, back = img("popup/mat_mang"), img("workshop/empty")
    b = Fake(lost, lost, lost, back)
    assert b.shot() is back and b.taps == [] and len(b.lines) == 1


def test_reconnecting_for_too_long_is_a_stuck_game(monkeypatch):
    monkeypatch.setattr(B, "OFFLINE_WAIT", 0)
    with pytest.raises(B.StuckError):
        Fake(img("popup/mat_mang")).shot()


def test_round_table_button_is_pressed_again_after_the_summary(monkeypatch):
    b, seen = Fake(BLANK), iter([None, True])
    b.wait_for = lambda name, step=None: next(seen)
    monkeypatch.setattr(ban_tron, "delegate", lambda bot: None)
    ban_tron.run(b, {})
    assert b.steps.count("rt_button") == 2


def test_lixi_board_is_reopened_before_each_list():
    steps = next(f for f in B.load_flows() if f["id"] == "li_xi_hoi")["steps"]
    for kind in ("scan_tap", "tap_all"):
        before = steps[next(i for i, s in enumerate(steps) if s["do"] == kind) - 1]
        assert before["image"] == "guild_lixi" and before["unless"] == before["expect"] == "lixi_title"


class Phone:
    """Máy ảo giả: 'dead' là ADB không trả lời, 'hung' là bỏ qua cả lệnh tắt, 'cured' là mở lại thì hết."""

    def __init__(self, dead=False, hung=False, cured=True):
        self.dead, self.hung, self.cured, self.on, self.calls = dead, hung, cured, True, []

    def _check(self):
        if self.dead:
            raise DeviceError("device not found")

    def mumu_info(self): return {"is_process_started": self.on, "is_android_started": self.on, "pid": 7}

    def connect(self):
        self._check()
        return "x"

    def game_running(self):
        self._check()
        return True

    def shutdown_mumu(self):
        self.calls.append("tắt")
        self.on = self.hung

    def kill_mumu(self):
        self.calls.append("ép đóng")
        self.on = False

    def launch_mumu(self):
        self.calls.append("mở")
        self.on, self.dead = True, self.dead and not self.cured


class Runner(B.Bot):
    def __init__(self, dev, dies_at=()):
        self.lines, self.ran, self.dies = [], [], list(dies_at)
        super().__init__(dev, log=self.lines.append, templates=object())

    def sleep(self, s): pass
    def save_error(self, label): pass
    def go_home(self, timeout=90): self.dev._check()

    def _step(self, s):
        self.ran.append(s["name"])
        if s["name"] in self.dies:
            self.dies.remove(s["name"])
            self.dev.dead = True
            raise DeviceError("device not found")


@pytest.fixture
def fast(monkeypatch):
    clock = iter(range(0, 10**9, 10))
    monkeypatch.setattr(B.time, "monotonic", lambda: next(clock))


F = lambda fid, **extra: {"id": fid, "name": fid, "steps": [{"do": "sleep", "name": fid}], **extra}


@pytest.mark.parametrize("hung, calls", [(False, ["tắt", "mở"]), (True, ["tắt", "ép đóng", "mở"])])
def test_dead_emulator_is_restarted_once(fast, hung, calls):
    b = Runner(Phone(dead=True, hung=hung))
    b.ensure_ready()
    assert b.dev.calls == calls


def test_emulator_that_stays_dead_is_not_restarted_again(fast):
    b = Runner(Phone(dead=True, cured=False))
    for _ in range(2):
        with pytest.raises(DeviceError):
            b.ensure_ready()
    assert b.dev.calls == ["tắt", "mở"]


@pytest.mark.parametrize("spends", [False, True])
def test_run_goes_on_after_the_connection_is_lost(fast, tmp_path, spends):
    b = Runner(Phone(), ["a"])
    result = B.run_flows(b, [F("a", spends=spends), F("b")], B.State(tmp_path / "s.json"), allow_spend=True)
    assert result == {"a": "lỗi" if spends else "xong", "b": "xong"}
    assert b.ran == (["a", "b"] if spends else ["a", "a", "b"])


def test_run_stops_when_the_connection_cannot_be_restored(fast, tmp_path):
    b = Runner(Phone(cured=False), ["a"])
    with pytest.raises(B.StuckRun):
        B.run_flows(b, [F("a"), F("b")], B.State(tmp_path / "s.json"))
    assert b.ran == ["a"]


def test_slow_game_start_is_tried_once_more():
    from test_restart import Bot, Device
    b = Bot(Device(), [])
    b.dev.on, b.dev.stuck = False, True
    launch, starts = b.dev.launch_game, []
    b.dev.launch_game = lambda: (starts.append(1), setattr(b.dev, "on", True)) if not starts else (starts.append(1), launch())
    b.ensure_ready()
    assert len(starts) == 2 and b.dev.stops == 1 and b.errors == ["ket_man"]
