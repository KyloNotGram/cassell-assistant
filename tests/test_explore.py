from pathlib import Path

import pytest

from drdaily import bot as B
from drdaily import explore as X
from drdaily import plan
from drdaily.reader import Reader
from drdaily.vision import Match, Templates, read_image

img = lambda n: read_image(Path(__file__).parent / "explore" / f"{n}.png")
T = Templates()
CHEST, SKIP = (445, 416), (445, 380)


def test_flows_never_spend_diamonds_and_chests_are_opt_in():
    by = {f["id"]: f for f in B.load_flows()}
    assert plan.section_of(by["het_the_luc"]) == "nang_cao"
    assert plan.section_of(by["cao_toc"]) == plan.section_of(by["cot_truyen_kho"]) == "tham_hiem"
    for i in ("het_the_luc", "cao_toc", "cot_truyen_kho"):
        assert not by[i]["spends"]
    story = by["cot_truyen_kho"]
    assert B.resolve(story)["steps"][0]["chests"] is False
    assert B.resolve(story, {"ruong": "Có"})["steps"][0]["chests"] is True
    spend = by["het_the_luc"]["order"]
    assert all(spend < f["order"] for f in by.values() if f["id"].startswith("hu_canh") or plan.section_of(f) == "tham_hiem")
    assert all(spend > by[i]["order"] for i in ("can_quet_thuong", "can_quet_kho", "dien_tap"))  # việc cần Thể Lực làm trước


def test_reads_screens():
    assert X.ticked(img("box"), CHEST) is False and X.ticked(img("box"), SKIP) is True
    assert X.ticked(img("box_chest"), CHEST) is True
    assert X.ticked(img("box_flash"), CHEST) is None
    assert not X.ticked(img("team"), (712, 525)) and X.ticked(img("team_ticked"), (712, 565))
    hard, easy = img("map_hard"), img("map_easy")
    assert X.bright(hard, X.HARD) > X.bright(hard, X.EASY) + 40
    assert X.bright(easy, X.EASY) > X.bright(easy, X.HARD) + 40
    assert X.selected_chapter(easy) == (766, 287)
    assert Reader().text(img("stage"), X.STAMINA) == "818/360"
    assert T.find(img("story_win"), "ex_cancel", X.BANNER["threshold"], X.BANNER["region"])
    assert not T.find(img("lost"), "ex_cancel", X.BANNER["threshold"], X.BANNER["region"])


class Game(B.Bot):
    def __init__(self):
        super().__init__(None, log=lambda *_: None, templates=T)
        self.taps = []

    def sleep(self, s): pass
    def wait_for(self, *a): return Match(0, 0, 2, 2, 1.0)
    def dismiss_popup(self, screen): raise AssertionError("không được đóng popup ở đây")


def test_chest_box_is_unticked_before_confirm():
    g = Game()
    state = {"on": True, "flash": 0}

    def tap(x, y):
        g.taps.append((x, y))
        state["on"], state["flash"] = not state["on"], 2

    def shot():
        if state["flash"]:
            state["flash"] -= 1
            return img("box_flash")
        return img("box_chest" if state["on"] else "box")

    g.tap, g.shot = tap, shot
    X.set_tick(g, "st_box", CHEST, False)
    assert g.taps == [CHEST] and not state["on"]


@pytest.mark.parametrize("have,chests,starts,watched", [
    (100, False, True, True), (100, True, True, True), (3, False, True, False), (3, True, True, True), (3, True, False, False)])
def test_story_uses_chests_only_when_asked(monkeypatch, have, chests, starts, watched):
    g, ticks, seen = Game(), {}, []
    monkeypatch.setattr(X, "open_map", lambda *a, **k: None)
    monkeypatch.setattr(X, "stamina", lambda *a: have)
    monkeypatch.setattr(X, "set_tick", lambda bot, page, at, want: ticks.update({at: want}))
    monkeypatch.setattr(X, "watch", lambda *a: seen.append(a))
    g._step, g.tap = lambda s: None, lambda *a: None
    g.wait_for = lambda name, step=None: name != "ex_cancel" or starts
    X.run(g, {"mode": "story", "minutes": 10, "chests": chests})
    assert bool(seen) is watched
    assert ticks == ({} if have < X.COST and not chests else {SKIP: True, CHEST: chests})


def test_stubborn_chest_box_stops_the_flow():
    g = Game()
    g.shot, g.tap = (lambda: img("box_chest")), (lambda *a: None)
    with pytest.raises(B.FlowError):
        X.set_tick(g, "st_box", CHEST, False)


def sweep(monkeypatch, have, after=lambda have, cost: have - cost):
    g, now, pressed = Game(), [have], []
    monkeypatch.setattr(X, "open_top_stage", lambda bot: None)
    monkeypatch.setattr(X, "stamina", lambda *a: now[0])

    def step(s):
        if s["image"] != "btn_sweep":
            pressed.append(s["image"])
            now[0] = after(now[0], 50 if s["image"] == "sweep_x10" else 5)

    g._step, g.tap = step, lambda *a: None
    X.spend(g, reader=object())
    return pressed, now[0]


@pytest.mark.parametrize("have,ten,one,left", [(768, 15, 3, 3), (50, 1, 0, 0), (49, 0, 9, 4), (4, 0, 0, 4)])
def test_spends_all_but_never_asks_for_more(monkeypatch, have, ten, one, left):
    assert sweep(monkeypatch, have) == (["sweep_x10"] * ten + ["sweep_x1"] * one, left)


def test_unexpected_stamina_stops(monkeypatch):
    with pytest.raises(B.FlowError):
        sweep(monkeypatch, 100, after=lambda have, cost: have)  # không giảm: cú bấm không có tác dụng
    with pytest.raises(B.FlowError):
        sweep(monkeypatch, 100, after=lambda have, cost: have + 60)  # tăng: có gì đó đã nạp thêm


def play(monkeypatch, frames, minutes=0):
    """frames: tập các ảnh thấy được ở mỗi lần nhìn; mỗi lần cách nhau 5 giây. Ảnh cuối lặp lại mãi."""
    g, i = Game(), [-1]

    def shot():
        i[0] += 1
        return frames[min(i[0], len(frames) - 1)]

    def see(screen, name, step=None):
        names = name if isinstance(name, list) else [name]
        return Match(740, 48, 2, 2, 1.0) if screen & set(names) else None

    g.shot, g.see, g.tap = shot, see, lambda *a: g.taps.append(a)
    return X.watch(g, minutes, clock=lambda: i[0] * 5.0), g.taps


def test_watch_waits_through_wins_and_stops_on_loss(monkeypatch):
    fight, won, dark, lost = {"ex_cancel"}, {"ex_cancel", "gw_win", "popup_blank_battle_end"}, set(), {"popup_blank_battle_end"}
    assert play(monkeypatch, [fight, won, won, dark, fight, won, dark, fight, lost]) == (2, [])


def test_watch_cancels_when_time_is_up(monkeypatch):
    wins, taps = play(monkeypatch, [{"ex_cancel"}] * 130 + [set()] * 4 + [{"gw_win", "popup_blank_battle_end"}], minutes=10)
    assert wins == 1 and taps and set(taps) == {(741, 49)}


def test_watch_fails_on_unknown_screen(monkeypatch):
    with pytest.raises(B.FlowError):
        play(monkeypatch, [{"ex_cancel"}, set()])


@pytest.mark.parametrize("name,spot", [("lost_highway", (894, 590)), ("lost", B.BLANK)])
def test_lost_board_uses_return_button_when_there_is_one(name, spot):
    g = Game()
    g.tap = lambda *at: g.taps.append(at)
    assert B.Bot.dismiss_popup(g, img(name))
    assert len(g.taps) == 1
    assert abs(g.taps[0][0] - spot[0]) < 10 and abs(g.taps[0][1] - spot[1]) < 10
