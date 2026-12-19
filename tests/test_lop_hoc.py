from datetime import datetime
from pathlib import Path

import numpy as np
import pytest

from drdaily import bot as B
from drdaily import lop_hoc as L
from drdaily.vision import Templates, read_image

img = lambda n: read_image(Path(__file__).parent / "lop_hoc" / f"{n}.png")
BLANK = np.zeros((720, 1280, 3), np.uint8)


class Fake(B.Bot):
    """Mỗi lần chụp là một ảnh kế tiếp, ảnh cuối lặp lại."""

    def __init__(self, *screens):
        super().__init__(None, log=lambda *_: None, templates=Templates())
        self.screens, self.taps = list(screens), []

    def shot(self): return self.screens.pop(0) if len(self.screens) > 1 else self.screens[0]
    def sleep(self, s): pass
    def tap(self, *at): self.taps.append(at)


def test_templates_tell_the_screens_apart():
    b = Fake(BLANK)
    assert b.see(img("playing"), "lh_day") and not b.see(img("result"), "lh_day")
    assert b.see(img("hub"), "lh_open") and b.see(img("prepare"), "lh_start")
    assert b.see(img("result"), "lh_result") and b.see(img("result"), "lh_exit")
    assert b.see(img("tasks_done"), "lh_tasks") and b.see(img("games"), "lh_card")
    assert not b.see(img("playing"), "lh_result") and not b.see(img("hub"), "lh_day")
    assert L.in_match(b, img("playing")) and not L.in_match(b, img("hub"))


def test_sitting_out_only_taps_the_exit_button():
    b = Fake(img("playing"), img("playing"), img("result"), img("hub"), img("hub"))
    L.sit_out(b)
    assert len(b.taps) == 1 and 470 < b.taps[0][0] < 650 and 480 < b.taps[0][1] < 515


def test_already_joined_when_the_first_task_is_cash():
    assert L.joined(Fake(img("tasks_done")))


def test_not_joined_when_the_first_task_is_still_to_do():
    # bảng chưa có dòng tiền mặt ở đầu và không có nút Nhận: ảnh màn mở lớp không phải bảng nhiệm vụ
    b = Fake(img("tasks_done"), BLANK)
    b.screens = [img("tasks_done"), BLANK, BLANK]
    assert not L.joined(b)


def test_weekend_only_and_off_by_default():
    flow = next(f for f in B.load_flows() if f["id"] == "lop_hoc")
    day = lambda d: datetime(2026, 12, d, 12, tzinfo=B.VN)
    assert [B.is_hidden(flow, day(d)) for d in range(14, 21)] == [True] * 5 + [False] * 2
    assert not flow["default"] and B.resolve(flow)["steps"] == [{"do": "classroom"}]


def test_go_home_backs_out_of_the_classroom_hub():
    b = Fake(img("hub"), img("hub"), BLANK)
    with pytest.raises(B.FlowError):
        b.go_home(timeout=4)
    assert b.taps[0] == (32, 33)
