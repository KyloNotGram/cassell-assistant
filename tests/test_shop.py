"""Shop giả dựng từ ảnh thật: kiểm tra chỉ mua đúng món, đúng số lượng, đúng giá."""
from pathlib import Path

import numpy as np
import pytest

from drdaily import bot as B
from drdaily import plan
from drdaily.reader import Reader
from drdaily.shop import BALANCE, ITEMS, LEFT, Buyer
from drdaily.vision import Templates, read_image

SHOTS = Path(__file__).parent / "shop"


def full(name):
    img = np.zeros((720, 1280, 3), np.uint8)
    part = read_image(SHOTS / f"{name}.png")
    y, x = (170, 320) if name.startswith("box") else (0, 0)
    img[y:y + part.shape[0], x:x + part.shape[1]] = part
    return img


def test_reads_left_count():
    assert [Reader().dark_number(full(n), LEFT) for n in ("box", "box2", "box3")] == [3, 30, 1]


def test_sold_out_bar_is_gray():
    assert Buyer.on_sale(full("p0"), (739, 505)) and Buyer.on_sale(full("p3"), (945, 309))
    assert not Buyer.on_sale(full("end"), (1151, 309)) and not Buyer.on_sale(full("end"), (325, 569))


class Shop(Buyer):
    """Thay phần chạm màn hình bằng một shop giả, giữ nguyên phần tính toán."""

    def __init__(self, key, money, left, stock=1, refreshes=0, charge=None):
        self.key, self.item = key, ITEMS[key]
        self.money, self.left, self.stock, self.free = money, left, stock, refreshes
        self.charge = self.item.price if charge is None else charge
        self.taps = 0
        self.bot = self
        self.progress, self.log = {}, lambda *_: None

    def open(self): pass
    def balance(self): return self.money
    def find(self): return None, (1, 1)
    def on_sale(self, screen, at): return (self.left if self.item.limit else self.stock) > 0
    def open_box(self, at): return self.left if self.item.limit else self.stock
    def close_box(self): pass
    def check_stop(self): pass

    def _step(self, step):
        assert step["image"] == "shop_buy"
        self.taps += 1
        self.money -= self.charge
        self.left -= 1
        self.stock -= 1

    def refresh(self):
        if not self.free:
            return False
        self.free -= 1
        self.stock = 1
        return True


@pytest.mark.parametrize("left,want,buys", [(30, 4, 4), (28, 4, 2), (26, 4, 0), (20, 4, 0), (30, 10, 10)])
def test_buys_only_what_is_missing_today(left, want, buys):
    s = Shop("tinh_hach", 9999, left)
    s.run(want)
    assert s.taps == buys


def test_stops_when_money_runs_out():
    s = Shop("tinh_hach", 700, 30)
    s.run(4)
    assert s.taps == 2 and s.money == 100


def test_letters_use_free_refresh_until_flowers_run_out():
    s = Shop("thu", 13816, 1, refreshes=10)
    s.run(99)
    assert s.taps == 2 and s.free == 9
    s = Shop("thu", 99999, 1, refreshes=3)
    s.run(99)
    assert s.taps == 4


def test_stops_at_once_when_charge_is_wrong():
    s = Shop("doi_khang", 1000, 3, charge=150)
    with pytest.raises(B.FlowError):
        s.run(3)
    assert s.taps == 1


class ScreenBot:
    def __init__(self, img):
        self.img, self.tpl, self.taps = img, Templates(), []

    def tap(self, *at): self.taps.append(at)
    def shot(self): return self.img
    def sleep(self, s): pass
    def wait_for(self, name, step=None): return self.see(self.img, name, step)
    see = B.Bot.see


BOXES = {"doi_khang": "box", "tinh_hach": "box2", "thu": "box3"}


@pytest.mark.parametrize("key", BOXES)
@pytest.mark.parametrize("shown", BOXES)
def test_box_must_match_the_item(key, shown):
    b = Buyer(ScreenBot(full(BOXES[shown])), key)
    if key == shown:
        assert b.open_box((1, 1)) == {"doi_khang": 3, "tinh_hach": 30, "thu": 1}[key]
    else:
        with pytest.raises(B.FlowError):
            b.open_box((1, 1))


def test_box_refuses_other_price_and_money():
    img, other = full("box"), full("box2")
    img[474:512, 640:696] = other[474:512, 640:696]  # tên đúng nhưng giá 300
    with pytest.raises(B.FlowError, match="giá"):
        Buyer(ScreenBot(img), "doi_khang").open_box((1, 1))
    img, other = full("box3"), full("box")
    img[470:514, 696:738] = other[470:514, 696:738]  # giá 5000 nhưng bằng Kim Cương
    assert Buyer(ScreenBot(img), "thu").open_box((1, 1)) is None  # None: không mua


def test_shop_flows_show_cost_for_chosen_count():
    flows = {f["id"]: f for f in B.load_flows()}
    assert "1200" in plan.cost_text(flows["shop_tinh_hach"])
    assert "3000" in plan.cost_text(flows["shop_tinh_hach"], {"so": "10"})
    assert max(flows["shop_doi_khang"]["options"][0]["values"].values()) == 3
    assert all(plan.section_of(flows[i]) == "shop" for i in ("shop_tinh_hach", "shop_doi_khang", "shop_thu"))


def test_reads_balance_with_a_five_that_looks_like_eight():
    img = np.zeros((720, 1280, 3), np.uint8)
    img[12:46, 1120:1260] = read_image(SHOTS / "kc_25699.png")
    assert Reader().text(img, BALANCE["kc"]) == "25699"


def test_letter_sold_for_diamonds_is_not_bought():
    assert Buyer(ScreenBot(full("box4")), "thu").open_box((1, 1)) is None
    s = Shop("thu", 8240, 1, refreshes=2)
    s.open_box = lambda at: None if s.free == 2 else s.stock  # lần đầu bán bằng Kim Cương, làm mới xong thì bằng Hoa
    s.run(99)
    assert s.taps == 1 and s.free == 1
