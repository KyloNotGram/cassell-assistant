from pathlib import Path

import pytest

from drdaily import bot as B
from drdaily import plan, pvp
from drdaily.reader import Reader
from drdaily.vision import Templates, read_image

img = lambda n: read_image(Path(__file__).parent / "pvp" / f"{n}.png")


class Fake(B.Bot):
    def __init__(self, screen):
        super().__init__(None, log=lambda *_: None, templates=Templates())
        self.screen, self.taps = screen, []

    def shot(self): return self.screen
    def sleep(self, s): pass
    def tap(self, *at): self.taps.append(at)


@pytest.mark.parametrize("name,image,power", [("dk2", "dk_free", 65786), ("g2", "dk_free", 34967), ("q2", "dk_ticket", 51461)])
def test_picks_weakest(name, image, power):
    got, at = min(pvp.fighters(Fake(img(name)), Reader(), image))
    assert got == power and abs(at[0] - 780) < 30


def test_free_and_ticket_buttons_are_told_apart():
    assert pvp.fighters(Fake(img("q2")), Reader(), "dk_free") is None
    assert pvp.fighters(Fake(img("dk2")), Reader(), "dk_ticket") is None
    t, box = Templates(), pvp.BOX_BUTTON
    assert not t.find(img("q3"), "dk_confirm", region=box) and not t.find(img("dk3"), "dk_ticket_box", region=box)


def test_reads_every_power_even_touching_digits():
    read = lambda n: [Reader().power(img(n), [x - 95, 418, x + 95, 446]) for x in (464, 773, 1078)]
    assert read("dk2") == [71907, 65786, 89538] and read("g2") == [40541, 34967, 36212]


def test_unreadable_power_means_no_fight():
    screen = img("dk2")
    screen[418:446, 1120:1135] = screen[418:446, 1180:1181]  # che một chữ số
    with pytest.raises(B.FlowError, match="lực chiến"):
        pvp.fighters(Fake(screen), Reader(), "dk_free")


def test_season_final_is_last_ten_minutes_of_every_second_sunday():
    from datetime import datetime
    at = lambda m, d, h, mi: datetime(2026, m, d, h, mi, tzinfo=B.VN)
    flow = {"season": True}
    cases = {at(12, 12, 21, 55): (True, False), at(12, 13, 9, 50): (False, False), at(12, 13, 21, 49): (False, False),
             at(12, 13, 21, 50): (True, True), at(12, 13, 21, 59): (True, True), at(12, 13, 22, 0): (True, False),
             at(12, 14, 4, 0): (True, False), at(12, 14, 6, 0): (True, False), at(12, 20, 21, 55): (True, False),
             at(12, 27, 12, 0): (False, False), at(12, 27, 21, 55): (True, True)}
    assert {t: (B.is_open(flow, t), B.in_season_final(t)) for t in cases} == cases


def test_number_option_is_kept_in_range():
    flow = next(f for f in B.load_flows() if f["id"] == "song_gio")
    count = lambda v: B.resolve(flow, {"tran": v})["steps"][0]["count"]
    assert [count(v) for v in (None, "6", "99", "1", "500", "abc", "")] == [10, 6, 99, 6, 99, 10, 10]


@pytest.mark.parametrize("final,free,have,ticket_fights", [
    (False, 5, 12, 3), (False, 0, 9, 0), (False, 2, 8, 0), (True, 5, 9, 9), (True, 0, 12, 9)])
def test_ticket_rules(monkeypatch, final, free, have, ticket_fights):
    b, st = Fake(None), {"free": free, "have": have, "used": 0, "claimed": 0}
    b._step = lambda s: None

    def fight(bot, at, box):
        if box == "dk_confirm":
            st["free"] -= 1
        else:
            st["have"] -= 1
            st["used"] += 1

    def fighters(bot, reader, image):
        return [(5, (1, 1))] if (image == "dk_free") == (st["free"] > 0) else None

    for name, fn in dict(enter=lambda *a: None, in_season_final=lambda: final, fight=fight, fighters=fighters,
                         tickets=lambda *a: st["have"], claim=lambda *a: st.update(claimed=1)).items():
        monkeypatch.setattr(pvp, name, fn)
    pvp.duel(b, 9, 0, reader=object())
    assert st["free"] == 0 and st["used"] == ticket_fights and st["claimed"]


class Rewards(Fake):
    """Cửa sổ Thưởng giả: mỗi lần bấm thì che nút Nhận vừa bấm."""

    def tap(self, x, y):
        super().tap(x, y)
        if x > 1000 and y > 100:
            self.screen[y - 16:y + 16, x - 45:x + 45] = 180
        elif x == 203:  # mở tab Thưởng Cấp Bậc
            self.screen = img("q1")


def test_claims_every_reward_then_tab_with_dot(monkeypatch):
    b = Rewards(img("n4"))
    b._step = lambda s: None
    pvp.claim(b, (448, 658), "sg_start")
    assert [t for t in b.taps if t[0] == 203] == [(203, 183)]
    assert len([t for t in b.taps if 1050 < t[0] < 1062]) == 4 + 3
    assert b.taps[-1] == (1143, 63)


def test_liked_button_is_gray():
    assert [pvp.can_like(img("tb1"), at) for at in pvp.LIKES.values()] == [True] * 4
    assert [pvp.can_like(img("l1"), at) for at in pvp.LIKES.values()] == [False, True, True, True]


def test_like_skips_liked_and_stops_when_nothing_changes(monkeypatch):
    monkeypatch.setattr(pvp, "enter", lambda *a: None)
    b = Fake(img("l1"))
    pvp.like(b, ["Trên", "Giữa", "Trái"])
    assert b.taps == [(751, 617)]


@pytest.mark.parametrize("who", [["Trên", "Giữa", "Trái"], ["Phải"], ["Giữa", "Trái", "Phải"], []])
def test_likes_only_chosen_people(monkeypatch, who):
    monkeypatch.setattr(pvp, "enter", lambda *a: None)
    b = Fake(img("tb1"))
    b.tap = lambda x, y: (b.taps.append((x, y)), b.screen.__setitem__((slice(y - 12, y + 12), slice(x - 44, x + 44)), 190))
    pvp.like(b, who)
    assert b.taps == [pvp.LIKES[w] for w in who]


def test_like_choice_is_saved_as_list_with_at_most_three():
    flow = next(f for f in B.load_flows() if f["id"] == "tranh_ba")
    who = lambda v: B.resolve(flow, {"ai": v})["steps"][0]["who"]
    assert who(None) == ["Trên", "Giữa", "Trái"] and who(["Phải", "Trên"]) == ["Trên", "Phải"] and who([]) == []
    assert len(who(["Trên", "Giữa", "Trái", "Phải"])) == 3 and who(["Lạ"]) == []
    assert set(flow["options"][0]["choices"]) == set(pvp.LIKES)


def test_flows_in_pvp_section():
    flows = {f["id"]: f for f in B.load_flows()}
    assert all(plan.section_of(flows[i]) == "pvp" for i in ("tranh_ba", "doi_khang"))


def test_academy_screens_are_told_apart():
    t = Templates()
    seen = {n: [k for k in ("sg_cards", "sg_result", "sg_start") if t.find(img(n), k)] for n in ("r1", "r4", "sg2")}
    assert seen == {"r1": ["sg_cards"], "r4": ["sg_result"], "sg2": ["sg_start"]}


def test_academy_fights_exact_count_then_claims(monkeypatch):
    b, done = Fake(img("sg2")), []
    b._step = lambda s: None
    monkeypatch.setattr(pvp, "enter", lambda *a: None)
    monkeypatch.setattr(pvp, "match", lambda bot: done.append("trận"))
    monkeypatch.setattr(pvp, "claim", lambda *a: done.append("thưởng"))
    pvp.academy(b, 10)
    assert done == ["trận"] * 10 + ["thưởng"]


def test_closed_on_friday_by_game_day():
    from datetime import datetime
    flow = {"closed": [4]}
    at = lambda d, h: datetime(2026, 12, d, h, tzinfo=B.VN)  # 11/12/2026 là thứ 6
    assert [B.is_closed(flow, t) for t in (at(11, 4), at(11, 5), at(12, 4), at(12, 5))] == [False, True, True, False]
    assert not B.is_closed({}, at(11, 12))


def test_academy_battle_is_skipped(monkeypatch):
    t = Templates()
    screens = [img("sg_battle"), img("r4"), img("sg2")]
    b = Fake(screens[0])
    taps = []
    b.shot, b.tap = (lambda: screens[min(len(taps), 2)]), (lambda *a: taps.append(a))
    b.see, b.sleep, b._step = (lambda s, n, step=None: t.find(s, n, (step or {}).get("threshold", 0.86))), (lambda s: None), (lambda s: None)
    pvp.match(b)
    assert taps == [(1234, 48), pvp.BLANK]


def test_skip_box_is_read_even_under_floating_envelope():
    assert pvp.skips(img("dk3")) and pvp.skips(img("q3")) and pvp.skips(img("dk_lixi"))
    assert not pvp.skips(img("dk_untick"))


def test_reads_three_digits_touching_each_other():
    read = [Reader().power(img("dk_dinh3"), [x - 95, 418, x + 95, 446]) for x in (464, 773, 1078)]
    assert read == [44530, 14455, 50363]
