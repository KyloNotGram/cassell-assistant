from pathlib import Path

import pytest

from drdaily import ban_tron as R
from drdaily import bot as B
from drdaily.vision import Templates, read_image

img = lambda n: read_image(Path(__file__).parent / "ban_tron" / f"{n}.png")


class Fake(B.Bot):
    def __init__(self, *screens):
        super().__init__(None, log=lambda *_: None, templates=Templates())
        self.screens, self.taps = list(screens), []

    def shot(self): return self.screens[0]
    def sleep(self, s): pass

    def tap(self, *at):
        self.taps.append(at)
        if len(self.screens) > 1:
            self.screens.pop(0)


def both():
    screen = img("box_one")
    screen[355:405, 860:910] = screen[248:298, 860:910]
    return screen


def test_ticks_every_empty_box():
    b = Fake(img("box"), img("box_one"), both())
    R.delegate(b)
    assert b.taps == [(885, 274), (885, 380)]


def test_never_unticks():
    b = Fake(img("box_one"), both())
    R.delegate(b)
    assert b.taps == [(885, 380)]
    b = Fake(both())
    R.delegate(b)
    assert b.taps == []


def test_fails_when_tick_does_not_stick_or_no_team():
    for screen in ("box", "map"):
        with pytest.raises(B.FlowError):
            R.delegate(Fake(img(screen)))
