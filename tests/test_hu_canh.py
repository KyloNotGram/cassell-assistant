from pathlib import Path

import pytest

from drdaily import bot as B
from drdaily import hu_canh as H
from drdaily import plan
from drdaily.reader import Reader
from drdaily.vision import Match, Templates, read_image

img = lambda n: read_image(Path(__file__).parent / "hu_canh" / f"{n}.png")
T, R = Templates(), Reader()
read = lambda n: {k: H.level(R, img(n), region) for k, (_, _, region) in H.ELEMENTS.items()}


def test_flows():
    by = {f["id"]: f for f in B.load_flows()}
    assert plan.section_of(by["hu_canh_vuot_ai"]) == "tham_hiem" and not by["hu_canh_vuot_ai"]["default"]
    assert by["hu_canh_treo_may"]["repeat"] and by["hu_canh_treo_may"]["order"] < by["hu_canh_nang_cap"]["order"]
    up = by["hu_canh_nang_cap"]
    assert B.resolve(up)["steps"][0]["element"] == "thap_nhat"
    assert set(up["options"][0]["values"].values()) == {"thap_nhat", "", *H.ELEMENTS}


def test_reads_levels_and_never_guesses():
    assert read("signal") == {"tinh_than": 20, "lua": 20, "gio": 19, "dat": 19, "nuoc": 19}
    assert read("signal_after") == {"tinh_than": 20, "lua": 20, "gio": 19, "dat": 20, "nuoc": 19}
    assert read("signal_spark")["gio"] is None  # tia sáng đè lên số 1
    assert read("signal_noisy")["dat"] is None  # tia sáng dính vào số 1: không được đọc thành 9


def test_lowest_first_then_fixed_order():
    same = dict.fromkeys(H.ELEMENTS, 20)
    order = []
    for _ in H.ELEMENTS:
        order.append(H.lowest(same))
        same[order[-1]] += 1
    assert order == ["tinh_than", "lua", "gio", "dat", "nuoc"]
    assert H.lowest({**dict.fromkeys(H.ELEMENTS, 20), "nuoc": 19}) == "nuoc"


def test_tells_screens_apart():
    assert T.find(img("lobby"), "mv_entry", region=[1000, 470, 1150, 540])
    assert T.find(img("boss_done"), "mv_done", region=H.DONE["region"])
    assert not T.find(img("boss_todo"), "mv_done", region=H.DONE["region"])
    assert T.find(img("crystal_ready"), "rw_dot", region=H.PLUS_DOT["region"])
    assert not T.find(img("crystal_short"), "rw_dot", region=H.PLUS_DOT["region"])
    assert T.find(img("earth_ready"), "mv_quick") and not T.find(img("wind_short"), "mv_quick")
    assert T.find(img("confirm"), "mv_quick_box") and T.find(img("confirm"), "mt_confirm")
    assert not T.find(img("confirm"), "mv_signal")  # bị phủ mờ thì chưa phải đã về màn chính


class Game(B.Bot):
    """Có đủ nguyên liệu cho 'funds' lần lên bậc."""

    def __init__(self, funds, sticks=False):
        super().__init__(None, log=lambda *_: None, templates=T)
        self.funds, self.sticks, self.page, self.open, self.done = funds, sticks, "signal", None, []
        self.found = {"tinh_than": 20, "lua": 20, "gio": 19, "dat": 20, "nuoc": 19}

    def sleep(self, s): pass
    def shot(self): return self.page
    def see(self, screen, name, step=None): return self.wait_for(name)

    def wait_for(self, name, step=None):
        shown = {"signal": ["mv_signal"], "box": ["mv_quick"] if self.funds else [], "ask": ["mv_quick_box", "mt_confirm"]}
        return Match(759, 414, 2, 2, 1.0) if name in shown[self.page] else None

    def tap(self, x, y):
        if self.page == "signal":
            self.open = next(k for k, (_, at, _) in H.ELEMENTS.items() if at == (x, y))
            self.page = "box"
        elif (x, y) == H.ASIDE:
            self.page = "signal"
        elif self.page == "box":
            self.page = "ask"
        else:
            self.funds -= 1
            self.done.append(self.open)
            self.found[self.open] += not self.sticks
            self.page = "box"


def test_upgrades_until_out_of_material(monkeypatch):
    monkeypatch.setattr(H, "is_empty", lambda screen, cell: True)
    monkeypatch.setattr(H, "levels", lambda bot, reader: dict(bot.found))
    g = Game(4)
    H.elements(g, "thap_nhat", None)
    assert g.done == ["gio", "nuoc", "tinh_than", "lua"] and g.page == "signal"
    g = Game(2)
    H.elements(g, "dat", None)
    assert g.done == ["dat", "dat"]


def test_stops_when_level_does_not_change(monkeypatch):
    monkeypatch.setattr(H, "levels", lambda bot, reader: dict(bot.found))
    g = Game(5, sticks=True)
    with pytest.raises(B.FlowError):
        H.elements(g, "thap_nhat", None)
    assert g.done == ["gio"]


def dots(screen):
    return [bool(T.find(screen, "rw_dot", 0.8, region=[x + 18, y - 64, x + 62, y - 20])) for x, y in H.CELLS]


def test_tells_empty_cells_from_filled():
    empty = lambda n: [H.is_empty(img(n), c) for c in H.CELLS]
    assert empty("merge_cells") == empty("wind_short") == empty("earth_ready") == [True] * 4
    assert empty("merged") == [False, False, False, True]


def test_full_cells_press_level_up(monkeypatch):
    monkeypatch.setattr(H, "levels", lambda bot, reader: dict(bot.found))
    monkeypatch.setattr(H, "merge", lambda bot: 1)
    monkeypatch.setattr(H, "is_empty", lambda screen, cell: len(g.done) > 0)
    g = Game(0)
    tap = g.tap
    g.tap = lambda x, y: (g.done.append(g.open), g.found.update({g.open: 20})) if (x, y) == (827, 523) else tap(x, y)
    H.elements(g, "gio", None)
    assert g.done == ["gio"] and g.page == "signal"


def test_merge_and_rank_screens():
    assert dots(img("merge_cells")) == [True] * 4
    assert not any(dots(img("merged"))) and not any(dots(img("wind_short")))
    assert T.find(img("merge_box"), "mg_box") and T.find(img("merge_box"), "mg_button")
    assert T.find(img("hub"), "rw_dot", 0.8, region=H.RANK_DOT["region"])
    assert T.find(img("rank"), "mv_rank_box") and T.find(img("rank"), "mv_rank_all")


class Cells(B.Bot):
    """Hộp thuộc tính: ghép được 'funds' ô thì hết nguyên liệu."""

    def __init__(self, funds, sticks=False):
        super().__init__(None, log=lambda *_: None, templates=T)
        self.funds, self.sticks, self.open, self.filled = funds, sticks, None, []

    def sleep(self, s): pass
    def shot(self): return None
    def see(self, screen, name, step=None): return self.wait_for(name, step)

    def wait_for(self, name, step=None):
        if name == "rw_dot":
            x, y = step["region"][0] - 18, step["region"][1] + 64
            shown = not self.open and self.funds and (x, y) not in self.filled
        else:
            shown = self.open and name in ("mg_box", "mg_button")
        return Match(635, 557, 2, 2, 1.0) if shown else None

    def tap(self, x, y):
        if self.open:
            if not self.sticks:
                self.filled.append(self.open)
                self.funds -= 1
            self.open = None
        else:
            self.open = (x, y)


def test_merges_only_affordable_cells():
    for funds in (0, 3):
        g = Cells(funds)
        assert H.merge(g) == funds and g.filled == list(H.CELLS[:funds])
    with pytest.raises(B.FlowError):
        H.merge(Cells(2, sticks=True))
