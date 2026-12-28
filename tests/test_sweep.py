"""Càn quét cho nhiệm vụ ngày: chỉ báo xong khi Thể Lực thật sự giảm, thiếu thì dùng rương nếu được bật."""
from pathlib import Path

import pytest

from drdaily import bot as B
from drdaily import explore as X
from drdaily import pvp
from drdaily.reader import Reader
from drdaily.vision import Match, Templates, read_image

HERE = Path(__file__).parent
T = Templates()
img = lambda n: read_image(HERE / f"{n}.png")
FLOWS = {f["id"]: f for f in B.load_flows()}


def step(fid, **chosen):
    return next(s for s in B.resolve(FLOWS[fid], chosen)["steps"] if s["do"] == "sweep")


def test_flows_never_buy_and_chests_are_opt_in():
    for fid, total in (("can_quet_thuong", 200), ("can_quet_kho", 5), ("dien_tap", 10)):
        assert not FLOWS[fid]["spends"]
        assert step(fid)["chests"] is False and step(fid, ruong="Có")["chests"] is True
        assert step(fid)["total"] == total
    assert step("dien_tap", luot="3 lượt")["total"] == 30


def test_reads_real_screens():
    assert Reader().text(img("explore/drill_page"), X.STAMINA_HIGH) == "52/360"
    for name, where in (("chest_box", X.CHEST_BOX), ("chest_count", X.CHEST_COUNT)):
        assert T.find(img(f"explore/{name}"), "tl_name", region=where["region"])
        x, _ = T.find(img(f"explore/{name}"), "tl_use", region=X.CHEST_USE["region"]).center
        assert x > 722  # nút Mua ở bên trái
    assert not T.find(img("explore/chest_count"), "tl_name", region=X.CHEST_BOX["region"])
    assert T.find(img("explore/drill_result"), "sw_result")
    assert not T.find(img("explore/drill_result"), "tl_name", region=X.CHEST_BOX["region"])


class Game(B.Bot):
    """Game giả: còn 'have' Thể Lực và 'owned' rương; nút lớn thiếu một phần thì tự càn ít lần hơn."""

    def __init__(self, monkeypatch, have, owned=0, broken=False):
        self.logs = []
        super().__init__(None, log=self.logs.append, templates=T)
        self.have, self.owned, self.broken, self.used, self.pressed, self.now = have, owned, broken, 0, [], None
        monkeypatch.setattr(X, "stamina", lambda *a: self.have)

    def sleep(self, s): pass
    def shot(self): return None
    def see(self, screen, name, step=None): return name == self.now

    def _step(self, s):
        if s["image"] == "btn_sweep":
            return
        self.pressed.append(s["image"])
        cost = 5 if s["image"].startswith("sweep") else 10
        times = {"sweep_x10": 10, "drill_sweep3": 3}.get(s["image"], 1)
        done = min(times, self.have // cost)
        self.now = "sw_result" if done else "tl_name"
        if not self.broken:
            self.have -= done * cost

    def wait_for(self, name, step=None):
        if name == "tl_use" and step["region"] == X.CHEST_USE["region"] and not self.owned:
            return None
        return Match(790, 450, 10, 10, 1.0)

    def tap(self, x, y):
        if (x, y) == (795, 455):  # Dùng: lần đầu mở hộp số lượng, lần sau mới tiêu rương
            self.used += 0.5
            if self.used == int(self.used):
                self.have, self.owned = self.have + 50, self.owned - 1


@pytest.mark.parametrize("fid,luot,have,owned,left,chests", [
    ("can_quet_thuong", None, 300, 0, 100, 0),
    ("can_quet_thuong", None, 120, 9, 20, 2),
    ("can_quet_thuong", None, 0, 9, 0, 4),
    ("can_quet_thuong", None, 23, 9, 23, 4),
    ("can_quet_kho", None, 2, 1, 47, 1),
    ("dien_tap", "3 lượt", 22, 1, 42, 1),
    ("dien_tap", "1 lượt", 12, 1, 2, 0),
])
def test_sweeps_exactly_enough(monkeypatch, fid, luot, have, owned, left, chests):
    g = Game(monkeypatch, have, owned)
    X.sweep(g, step(fid, ruong="Có", luot=luot), reader=object())
    assert (g.have, g.used) == (left, chests)


def test_out_of_stamina_is_an_error_not_a_success(monkeypatch):
    g = Game(monkeypatch, 3, owned=9)
    with pytest.raises(B.FlowError, match="hết Thể Lực"):
        X.sweep(g, step("can_quet_kho"), reader=object())
    assert g.used == 0 and g.pressed == []
    with pytest.raises(B.FlowError, match="hết rương"):
        X.sweep(Game(monkeypatch, 3), step("can_quet_kho", ruong="Có"), reader=object())


def test_a_tap_that_did_nothing_is_an_error(monkeypatch):
    with pytest.raises(B.FlowError, match="dừng cho chắc"):
        X.sweep(Game(monkeypatch, 100, broken=True), step("dien_tap"), reader=object())


def test_floating_logo_over_the_title_does_not_hide_the_rest_phase():
    screen = img("pvp/tb_logo")
    assert not T.find(screen, "tb_rest")
    assert any(T.find(screen, n) for n in pvp.REST)


def test_server_dialogs():
    g = B.Bot(None, log=lambda *_: None, templates=T)
    taps = []
    g.tap, g.sleep = (lambda x, y: taps.append((x, y))), (lambda s: None)
    assert g.dismiss_popup(img("popup/hoi_ket_noi")) and taps == [B.NET_ASK_OK]
    with pytest.raises(B.StuckError):  # mở lại game ngay, không bấm quanh hộp này
        g.dismiss_popup(img("popup/cap_nhat"))


def test_matrix_with_a_long_name_is_still_recognised():
    from drdaily.gift import MATRIX_ROW
    find = lambda n: T.find(img(f"gift/{n}"), "mt_plus", MATRIX_ROW["threshold"], MATRIX_ROW["region"])
    assert find("mt_long_name") and find("mt_in") and not find("mt_basic")
