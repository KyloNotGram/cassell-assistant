from pathlib import Path

import pytest

from drdaily import bot as B
from drdaily import odin
from drdaily.device import Device
from drdaily.vision import Templates, read_image

img = lambda n: read_image(Path(__file__).parent / "odin" / f"{n}.png")


class Week(B.Bot):
    """Mỗi cú bấm chuyển sang màn kế tiếp của đầu tuần."""

    def __init__(self, names):
        super().__init__(None, log=lambda *_: None, templates=Templates())
        self.names, self.taps = names, []

    def shot(self): return img(self.names[len(self.taps)])
    def sleep(self, s): pass
    def tap(self, *at): self.taps.append(at)


def test_new_week_is_prepared_step_by_step():
    b = Week(["lever", "quick", "reward", "pick", "box", "ready"])
    odin.prepare(b)
    near = [(1007, 628), (1140, 663), B.BLANK, (893, 87), (758, 437)]
    assert len(b.taps) == 5 and all(abs(a[0] - c[0]) < 4 and abs(a[1] - c[1]) < 4 for a, c in zip(b.taps, near))


def test_other_days_need_no_tap():
    b = Week(["ready"])
    odin.prepare(b)
    assert b.taps == []


class Phone:
    """Nút hỗ trợ giả: kéo được khi bảng đóng, chạm mặt mèo thì bảng thu lại."""

    def __init__(self, box, stuck=False):
        self.box, self.stuck, self.taps = box, stuck, []

    def support_button(self): return self.box

    def tap(self, x, y):
        self.taps.append((x, y))
        x1, y1, x2, y2 = self.box
        if x2 - x1 > 200 and (x, y) == (60, (y1 + y2) // 2):
            self.box = (0, y1, 120, y1 + 120)

    def swipe(self, x1, y1, x2, y2, ms):
        if not self.stuck and self.box[2] - self.box[0] < 200:
            self.box = (0, y2 - 60, 120, y2 + 60)


def phone_bot(*args, **kw):
    b = B.Bot(Phone(*args, **kw), log=lambda *_: None, templates=Templates())
    b.sleep = lambda s: None
    return b


@pytest.mark.parametrize("box,at,taps", [
    ((0, 360, 120, 480), (41, 440), [(41, 440)]),
    ((0, 360, 413, 482), (41, 440), [(60, 421), (41, 440)]),
    ((1160, 362, 1280, 482), (1219, 440), [(1219, 440)]),
    ((0, 525, 120, 645), (92, 560), [(92, 560)])])
def test_support_button_is_moved_out_of_the_way(box, at, taps):
    b = phone_bot(box)
    b.tap(*at)
    assert b.dev.taps == taps
    x1, y1, x2, y2 = b.dev.box
    assert not (x1 <= at[0] <= x2 and y1 <= at[1] <= y2)


def test_no_tap_when_support_button_is_stuck():
    b = phone_bot((0, 360, 120, 480), stuck=True)
    with pytest.raises(B.FlowError, match="nút hỗ trợ"):
        b.tap(41, 440)
    assert b.dev.taps == []


def test_support_button_is_read_from_window_list():
    head = "  Window #{} Window{{a u0 {}}}:\n    mViewVisibility=0x0 x\n    Frames: parent=[0,0][1280,720] display=[0,0][1280,720] frame={} last=[0,0][1,1]\n"
    game = "com.vnlz.gp/com.epicgames.ue4.GameActivity"
    d = Device.__new__(Device)
    full = head.format(3, game, "[0,0][1280,720]") + head.format(1, "StatusBar", "[0,0][1280,36]")
    d.shell = lambda cmd: full
    assert d.support_button() is None
    d.shell = lambda cmd: full + head.format(2, game, "[0,360][120,480]")
    assert d.support_button() == (0, 360, 120, 480)
