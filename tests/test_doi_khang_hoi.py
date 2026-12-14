from datetime import datetime
from pathlib import Path

import pytest

from drdaily import bot as B
from drdaily import doi_khang_hoi as D
from drdaily import battles, plan
from drdaily.reader import Reader
from drdaily.vision import Templates, read_image

img = lambda n: read_image(Path(__file__).parent / "doi_khang_hoi" / f"{n}.png")
READER = Reader()


class Fake(B.Bot):
    def __init__(self, *screens):
        super().__init__(None, log=lambda *_: None, templates=Templates())
        self.screens, self.taps, self.swipes = list(screens), [], 0

    def shot(self): return self.screens[min(self.swipes, len(self.screens) - 1)]
    def sleep(self, s): pass
    def tap(self, *at): self.taps.append(at)

    def _step(self, s):
        if s["do"] == "swipe":
            self.swipes += 1 if s["from"][1] > s["to"][1] else -1


@pytest.fixture(autouse=True)
def own_file(tmp_path, monkeypatch):
    monkeypatch.setattr(battles, "PATH", tmp_path / "battles.json")


def powers(name):
    return [p for p, _ in D.cards(Fake(), READER, img(name))]


def test_reads_own_and_enemy_power():
    assert READER.light_power(img("doi"), D.OWN_POWER, left=338) == 22910
    assert powers("sanh") == [19407, 19196]  # người đã K.O không có nút
    assert powers("lang0") == [17766, 17533, 17070, 16426, 16299, 16023]
    assert powers("lang2")[3:] == [15567, 15052, 14433]  # "443" dính nhau
    assert D.turns(Fake(img("sanh")), READER) == 3 and D.turns(Fake(img("trong")), READER) == 2


def test_hidden_digit_is_never_read_as_a_weaker_player():
    screen = img("sanh")
    screen[317:336, 290:304] = screen[317:336, 280:281]  # che số 1 đầu: "9407"
    assert D.cards(Fake(), READER, screen)[0][0] is None


@pytest.mark.parametrize("mine,want", [(22910, 19407), (19407, 19196), (19300, 19196), (19196, None)])
def test_strongest_below_me(mine, want):
    pick = D.target(Fake(img("sanh")), READER, mine)
    assert (pick and pick[0]) == want


def test_scrolls_until_someone_is_weaker():
    b = Fake(img("lang0"), img("lang2"), img("lang3"))
    assert D.target(b, READER, 13640) == (13619, (676, 524)) and b.swipes == 2


def play(monkeypatch, houses, mine, left, result=True):
    st, fought = {"left": left, "house": None}, []
    for name, fn in dict(
            open_house=lambda b, h: st.update(house=h), to_map=lambda b: None, turns=lambda *a: st["left"],
            own_power=lambda *a: mine, target=lambda b, r, m: next(((p, p) for p in houses[st["house"]] if p < m), None),
            weakest=lambda b, r: next(((p, p) for p in reversed(houses[st["house"]])), None),
            fight=lambda b, at: (fought.append(at), st.update(left=st["left"] - 1), result)[2]).items():
        monkeypatch.setattr(D, name, fn)
    D.run(Fake(), {}, reader=object())
    return fought


def test_uses_every_turn_from_the_strongest_house(monkeypatch):
    houses = {"Nội Điện": [500, 400], "Đại Sảnh": [300], "Hành Lang": [100]}
    assert play(monkeypatch, houses, 450, 3) == [400] * 3
    assert play(monkeypatch, houses, 350, 2) == [300] * 2
    assert play(monkeypatch, houses, 50, 3) == [100] * 3  # ai cũng mạnh hơn: người yếu nhất
    assert play(monkeypatch, houses, 450, 0) == []
    houses = {"Nội Điện": [500, 400], "Đại Sảnh": [], "Hành Lang": []}
    assert play(monkeypatch, houses, 50, 1) == [400] and play(monkeypatch, dict.fromkeys(houses, []), 50, 2) == []


def test_open_tuesday_thursday_saturday():
    flow = next(f for f in B.load_flows() if f["id"] == "doi_khang_hoi")
    at = lambda d, h: datetime(2026, 12, d, h, 5, tzinfo=B.VN)
    assert [B.is_live(flow, at(d, 12)) for d in range(14, 21)] == [False, True, False, True, False, True, False]
    assert [B.is_live(flow, at(15, h)) for h in (9, 10, 22, 23)] == [False, True, True, False]
    assert plan.section_of(flow) == "theo_gio"


def test_weakest_is_last_alive_in_the_list():
    assert D.weakest(Fake(img("lang0"), img("lang2"), img("lang3"), img("lang3")), READER) == (13471, (1026, 524))
    b = Fake(img("sanh"), img("trong"))  # dưới hai người còn sống chỉ toàn K.O: cuộn ngược lại
    assert D.weakest(b, READER) == (19196, (676, 366)) and b.swipes == 0
    assert D.weakest(Fake(img("trong")), READER) is None


def test_every_fight_is_logged_under_the_feature(monkeypatch):
    assert "chưa có" in battles.text(battles.load(), D.FLOW)
    play(monkeypatch, {"Nội Điện": [500], "Đại Sảnh": [300], "Hành Lang": []}, 400, 1)
    play(monkeypatch, {"Nội Điện": [500], "Đại Sảnh": [], "Hành Lang": []}, 400, 1, result=False)
    head, won, lost = battles.text(battles.load(), D.FLOW).splitlines()
    assert "hôm nay" in head and won.endswith("Đại Sảnh: 300 vạn, thắng") and lost.endswith("người yếu nhất, 500 vạn, thua")


def test_interrupted_fight_is_still_logged(monkeypatch):
    monkeypatch.setattr(D, "turns", lambda *a: 2)
    monkeypatch.setattr(D, "fight", lambda *a: (_ for _ in ()).throw(B.FlowError("x")))
    with pytest.raises(B.FlowError):
        D.play(Fake(), READER, "Nội Điện", (500, (1, 1)), 400)
    assert "không rõ kết quả" in battles.text(battles.load(), D.FLOW)


def test_hidden_from_the_run_list_on_days_off():
    flow = next(f for f in B.load_flows() if f["id"] == "doi_khang_hoi")
    hidden = [B.is_hidden(flow, datetime(2026, 12, d, 12, tzinfo=B.VN)) for d in range(14, 21)]
    assert hidden == [True, False, True, False, True, False, True]  # thứ 2 tới chủ nhật
