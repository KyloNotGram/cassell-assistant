from pathlib import Path

import pytest

from drdaily import bot as B
from drdaily import plan, wallet, workshop as W
from drdaily.vision import Match, Templates, read_image

img = lambda n: read_image(Path(__file__).parent / "workshop" / f"{n}.png")
FLOW = next(f for f in B.load_flows() if f["id"] == "gia_cong")


class Game(B.Bot):
    """Xưởng giả: 'deals' là các lượt đơn hiện ra sau mỗi lần làm mới."""

    def __init__(self, empty, *deals, price=50):
        super().__init__(None, log=lambda *_: None, templates=Templates())
        self.empty_slots, self.deals, self.price = empty, [list(d) for d in deals], price
        self.money, self.box, self.refreshes, self.made = 1000, None, 0, []

    def sleep(self, s): pass


class Shop(W.Workshop):
    """Thay phần nhìn màn hình, giữ nguyên phần quyết định."""

    def open(self): pass
    def claim(self): pass
    def page(self): return self.bot
    def empty(self): return self.bot.empty_slots
    def balance(self): return self.bot.money


@pytest.fixture
def play(monkeypatch, tmp_path):
    monkeypatch.setattr(wallet, "PATH", tmp_path / "wallet.json")
    monkeypatch.setattr(W, "quality", lambda g, i: g.deals[0][i] if i < len(g.deals[0]) else None)

    def tap(g, x, y):
        if (x, y) == W.REFRESH:
            g.money -= g.price
            g.refreshes += 1
            g.deals.pop(0)
        elif g.box is None:
            g.box = next(i for i in range(W.CARDS) if W.card_at(i) == (x, y))
        else:
            g.made.append(g.deals[0].pop(g.box))
            g.box, g.empty_slots = None, g.empty_slots - 1

    here = Match(0, 0, 2, 2, 1.0)
    monkeypatch.setattr(Game, "tap", tap)
    monkeypatch.setattr(Game, "wait_for", lambda *a: here)
    monkeypatch.setattr(Game, "see", lambda *a: here)
    return lambda game, fill, cap: Shop(game, reader=object()).run(fill, cap)


BLUE = ["blue"] * 6
MIXED = ["blue", "purple", "blue", "orange", "blue", "blue"]


def test_quality_from_real_screens():
    kinds = lambda n: [W.quality(img(n), i) for i in range(W.CARDS)]
    assert kinds("ready") == ["blue"] * 5 + ["purple"]
    assert kinds("placed") == [None, "blue", "purple", "purple", "blue", "blue"]


def test_empty_slots_and_claim_button():
    t = Templates()
    count = lambda n: len(t.find_all(img(n), "workshop_plus", 0.8))
    assert (count("ready"), count("empty"), count("placed")) == (0, 5, 4)
    assert t.find(img("ready"), "workshop_claim") and not t.find(img("empty"), "workshop_claim")
    assert t.find(img("home"), "workshop_icon", 0.8, W.ICONS)
    assert t.find(img("manor"), "manor_page") and not t.find(img("ready"), "manor_page")


def test_orange_only_never_spends_when_off(play):
    g = Game(3, MIXED)
    play(g, False, 0)
    assert g.made == ["orange"] and g.refreshes == 0


def test_fill_takes_orange_then_purple_then_blue(play):
    g = Game(4, MIXED)
    play(g, True, 0)
    assert g.made == ["orange", "purple", "blue", "blue"]


def test_refresh_stops_when_full(play):
    g = Game(2, BLUE, MIXED, MIXED, BLUE)
    play(g, False, 500)
    assert g.made == ["orange", "orange"] and g.refreshes == 2


def test_daily_cap_holds_across_runs(play):
    g = Game(6, *[BLUE] * 9)
    play(g, False, 120)
    play(g, False, 120)
    assert g.refreshes == 2 and wallet.spent_today(W.FID) == 100


def test_stops_on_unexpected_price_or_unknown_order(play):
    with pytest.raises(B.FlowError):
        play(Game(1, BLUE, MIXED, price=100), False, 500)
    with pytest.raises(B.FlowError):
        play(Game(1, BLUE, ["blue"] * 5), False, 500)


def test_spends_only_when_refresh_is_on():
    assert B.resolve(FLOW)["spends"] is False
    on = {"lam_moi": "Tối đa 500 💎"}
    assert B.resolve(FLOW, on)["spends"] is True
    assert "500" in plan.cost_text(FLOW, on) and "không làm mới" in plan.cost_text(FLOW)
