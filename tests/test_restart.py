"""Kẹt ở màn lạ: tắt và mở lại game rồi đi tiếp."""
import pytest

from drdaily import bot as B


class Device:
    """Kẹt cho tới khi game được mở lại; 'cured' False là mở lại vẫn kẹt."""

    def __init__(self, cured=True):
        self.on, self.stuck, self.cured, self.stops = True, False, cured, 0

    def game_running(self): return self.on
    def mumu_info(self): return {"is_process_started": True, "is_android_started": True}
    def connect(self): return "x"

    def stop_game(self):
        self.on, self.stops = False, self.stops + 1

    def launch_game(self):
        self.on, self.stuck = True, self.stuck and not self.cured


class Bot(B.Bot):
    def __init__(self, dev, freeze_at):
        self.lines, self.ran, self.errors = [], [], []
        super().__init__(dev, log=self.lines.append, templates=object())
        self.freeze_at = list(freeze_at)  # tên các bước làm game kẹt, mỗi tên một lần

    def sleep(self, s): pass
    def _wait_landscape(self, t): pass
    def save_error(self, label): self.errors.append(label)

    def go_home(self, timeout=90):
        if self.dev.stuck:
            raise B.StuckError("Không về được sảnh")

    def _step(self, s):
        self.ran.append(s["name"])
        if s["name"] in self.freeze_at:
            self.freeze_at.remove(s["name"])
            self.dev.stuck = True
            if s.get("fails"):
                raise B.FlowError("không thấy nút")
            if s.get("home"):
                self.go_home()


def F(fid, *steps, **extra):
    return {"id": fid, "name": fid, "steps": [{"do": "sleep", "name": n, **extra.pop("step", {})} for n in steps or (fid,)], **extra}


def go(bot, flows, tmp_path):
    return B.run_flows(bot, flows, B.State(tmp_path / "s.json"), allow_spend=True)


def test_later_flows_survive_a_flow_that_leaves_the_game_stuck(tmp_path):
    bot = Bot(Device(), ["a"])
    flows = [F("a", step={"fails": True}), F("b", spends=True), F("c")]
    # b tốn Kim Cương nhưng chưa làm bước nào nên vẫn được chạy
    assert go(bot, flows, tmp_path) == {"a": "lỗi", "b": "xong", "c": "xong"}
    assert bot.dev.stops == 1 and bot.ran == ["a", "b", "c"] and bot.errors == ["a", "ket_man"]


def test_stuck_after_the_last_step_is_done_not_repeated(tmp_path):
    bot = Bot(Device(), ["a"])
    assert go(bot, [F("a", spends=True), F("b")], tmp_path) == {"a": "xong", "b": "xong"}
    assert bot.ran == ["a", "b"]


@pytest.mark.parametrize("spends", [False, True])
def test_stuck_halfway_repeats_only_flows_that_cost_nothing(tmp_path, spends):
    bot = Bot(Device(), ["a"])
    result = go(bot, [F("a", step={"home": True}, spends=spends), F("b")], tmp_path)
    assert result == {"a": "lỗi" if spends else "xong", "b": "xong"}
    assert bot.ran == (["a", "b"] if spends else ["a", "a", "b"])


def test_still_stuck_after_a_restart_ends_the_run(tmp_path):
    bot = Bot(Device(cured=False), ["a"])
    seen = {}
    with pytest.raises(B.StuckRun):
        B.run_flows(bot, [F("a", step={"fails": True}), F("b"), F("c")], B.State(tmp_path / "s.json"), on_status=seen.__setitem__)
    assert bot.dev.stops == 1 and bot.ran == ["a"] and seen == {"a": "lỗi", "b": "lỗi"}


def test_restarts_are_limited_in_one_run(tmp_path):
    names = [f"f{i}" for i in range(8)]
    bot = Bot(Device(), names)
    with pytest.raises(B.StuckRun):
        go(bot, [F(n, step={"fails": True}) for n in names], tmp_path)
    assert bot.dev.stops == B.MAX_RESTARTS


def test_a_run_that_starts_on_a_stuck_screen_restarts_the_game():
    bot = Bot(Device(), [])
    bot.dev.stuck = True
    bot.ensure_ready()
    assert bot.dev.stops == 1 and not bot.dev.stuck


def test_stop_button_wins_over_a_restart(tmp_path):
    import threading
    bot = Bot(Device(), ["a"])
    bot.stop = threading.Event()
    bot.save_error = lambda label: bot.stop.set()
    with pytest.raises(B.Stopped):
        go(bot, [F("a", step={"fails": True}), F("b")], tmp_path)
    assert bot.dev.stops == 0
