from pathlib import Path

from drdaily import bot as B
from drdaily import li_xi
from drdaily.vision import Templates, read_image

img = lambda n: read_image(Path(__file__).parent / "lixi" / f"{n}.png")


class Lobby(B.Bot):
    """Sảnh giả: còn 'left' lì xì, chạm thì mở bảng, chạm chỗ trống thì đóng."""

    def __init__(self, left, works=True):
        super().__init__(None, log=lambda *_: None, templates=Templates())
        self.left, self.works, self.open, self.taps = left, works, False, []

    def shot(self): return img("box" if self.open else "two" if self.left else "none")
    def sleep(self, s): pass

    def tap(self, *at):
        self.taps.append(at)
        if at == B.BLANK:
            self.open = False
        elif self.works:
            self.open, self.left = True, self.left - 1


def test_finds_envelope_wherever_the_row_puts_it():
    b = Lobby(0)
    assert li_xi.find(b, img("two")) == (610, 584) and li_xi.find(b, img("three")) == (638, 584)
    assert li_xi.find(b, img("none")) is None


def test_takes_every_envelope_then_stops():
    b = Lobby(3)
    assert li_xi.grab(b) == 3 and not b.open and len(b.taps) == 6


def test_gives_up_for_the_day_when_nothing_opens():
    b = Lobby(1, works=False)
    assert li_xi.grab(b) == 0 and len(b.taps) == li_xi.MAX_MISSES
    li_xi.grab(b)
    assert len(b.taps) == li_xi.MAX_MISSES


def test_only_when_turned_on(monkeypatch):
    calls = []
    monkeypatch.setattr(li_xi, "grab", lambda bot: calls.append(1))
    b = Lobby(1)
    B.run_flows(b, [])
    assert calls == []
    b.auto_lixi = True
    B.run_flows(b, [])
    assert calls == [1]
