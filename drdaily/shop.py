"""Mua hàng trong Shop. Mỗi lần mua đúng 1 món, và chỉ bấm Mua khi tên, số lượng, giá và loại tiền đều khớp.

Sau mỗi lần mua, số dư phải giảm đúng bằng giá; khác đi thì dừng ngay.
"""
from dataclasses import dataclass

import numpy as np

from .bot import HOME, FlowError
from .reader import Reader

TABS = {"kc": (98, 127), "tv": (98, 287)}  # Shop Kim Cương, Shop Trang Viên
BALANCE = {"kc": [1164, 18, 1234, 38], "hoa": [1030, 18, 1100, 38]}  # số dư trên thanh đầu màn Shop
LEFT = [404, 478, 470, 506]        # "Còn N" trong hộp mua
PRICE_AREA = [620, 474, 696, 508]  # số tiền trong hộp mua
LIST = [225, 90, 1255, 415]        # vùng tên món mà thanh giá bên dưới vẫn hiện trọn
PRICE_DY = 187                     # từ tên món xuống thanh giá
CLOSE = (928, 192)
MAX_REFRESH = 10


@dataclass(frozen=True)
class Item:
    name: str
    tab: str
    money: str
    price: int
    limit: int = 0  # số lượng game bán mỗi ngày; 0 là mỗi lần làm mới chỉ có 1


ITEMS = {
    "tinh_hach": Item("Tinh Hạch Hồn Khí", "kc", "kc", 300, 30),
    "doi_khang": Item("Chứng Nhận Đối Kháng", "kc", "kc", 50, 3),
    "thu": Item("Thư Duyên Phận", "tv", "hoa", 5000),
}
NO_POPUP = {"popups": False}  # hộp mua cũng có nút X, đừng để bị đóng như popup


class Buyer:
    def __init__(self, bot, key, reader=None):
        self.bot, self.key, self.item = bot, key, ITEMS[key]
        self.reader = reader or Reader()

    def open(self):
        self.bot._step({"do": "tap_xy", "at": [41, 505], "require": HOME, "after": 3, "expect": "shop_page"})
        self.bot._step({"do": "tap_xy", "at": list(TABS[self.item.tab]), "require": "shop_page", "after": 2,
                        "expect": f"shop_on_{self.item.tab}"})

    def balance(self):
        """Hai ảnh liên tiếp phải ra cùng một số."""
        previous = None
        for _ in range(12):
            screen = self.bot.shot()
            text = None
            if self.bot.see(screen, f"shop_on_{self.item.tab}"):
                text = self.reader.text(screen, BALANCE[self.item.money])
            if text and text.isdigit() and text == previous:
                return int(text)
            previous = text
            if text is None and self.bot.dismiss_popup(screen):
                continue
            self.bot.sleep(0.7)
        raise FlowError("không đọc được số dư trong Shop")

    def find(self):
        """Vị trí thanh giá của món, hoặc None nếu shop không có món này."""
        last = None
        for _ in range(12):
            screen = self.bot.shot()
            if not self.bot.see(screen, f"shop_on_{self.item.tab}"):
                raise FlowError("không còn ở màn Shop")
            m = next(iter(self.bot.tpl.find_all(screen, f"item_{self.key}", region=LIST, any_color=True)), None)
            if m:
                return screen, (m.center[0], m.center[1] + PRICE_DY)
            if self.item.tab == "tv":  # 10 món hiện hết trên một màn
                return screen, None
            view = screen[90:600, 225:1255].astype(np.int16)
            if last is not None and np.abs(view - last).mean() < 2:
                return screen, None
            last = view
            self.bot.dev.swipe(740, 560, 740, 400, 800)
            self.bot.sleep(1.5)
        return screen, None

    @staticmethod
    def on_sale(screen, at):
        """Thanh giá màu cam là còn bán, màu xám là đã hết."""
        b, _, r = screen[at[1] - 8:at[1] + 8, at[0] - 85:at[0] - 65].reshape(-1, 3).mean(axis=0)
        return r - b > 80

    def open_box(self, at):
        """Mở hộp mua và kiểm tra từng dòng. Trả về số 'Còn N', hoặc None nếu hôm nay món này bán bằng Kim Cương thay vì Hoa."""
        bot, item = self.bot, self.item
        for _ in range(3):
            bot.tap(*at)
            if bot.wait_for(f"box_{self.key}", {"timeout": 6, **NO_POPUP}):
                break
        else:
            raise FlowError(f"không mở được hộp mua {item.name}")
        bot.sleep(0.6)
        screen = bot.shot()
        if item.money != "kc" and bot.see(screen, f"box_{self.key}") and bot.see(screen, "cur_kc", {"threshold": 0.95}):
            return None
        for image, what, extra in (
                (f"box_{self.key}", "tên món", {}),
                ("buy_letter_qty1", "số lượng 1", {"threshold": 0.95}),
                (f"pay_{item.price}", f"giá {item.price}", {"threshold": 0.95, "region": PRICE_AREA}),
                (f"cur_{item.money}", "loại tiền", {"threshold": 0.95})):
            if not bot.see(screen, image, extra):
                raise FlowError(f"hộp mua {item.name} không khớp {what}, không mua")
        left = self.reader.dark_number(screen, LEFT)
        if left is None:
            raise FlowError(f"không đọc được số còn lại của {item.name}, không mua")
        return left

    def close_box(self):
        self.bot.tap(*CLOSE)
        self.bot.sleep(1.2)

    def run(self, want):
        bot, item = self.bot, self.item
        bot.progress.setdefault("bought", 0)
        bot.progress.setdefault("refreshed", 0)
        self.open()
        money = self.balance()
        while bot.progress["bought"] < want:
            if money < item.price:
                bot.log(f"  Còn {money}, không đủ {item.price} để mua thêm.")
                break
            screen, at = self.find()
            if at is None or not self.on_sale(screen, at):
                if item.limit or not self.refresh():
                    bot.log(f"  {item.name}: " + ("shop đã bán hết." if at else "không có trong shop."))
                    if at is None and item.limit:
                        raise FlowError(f"không tìm thấy {item.name} trong Shop")
                    break
                continue
            left = self.open_box(at)
            if left is None:
                bot.log(f"  {item.name} đang bán bằng Kim Cương, không mua.")
                self.close_box()
                if not self.refresh():
                    break
                continue
            if item.limit:
                # Tính cả phần bạn tự mua tay trong ngày.
                bot.progress["bought"] = max(bot.progress["bought"], item.limit - left)
                if bot.progress["bought"] >= want:
                    self.close_box()
                    break
            if left < 1:
                self.close_box()
                break
            bot.check_stop()
            bot.progress["bought"] += 1  # ghi trước khi bấm: lỡ crash thì thà mua thiếu chứ không mua thừa
            bot._step({"do": "tap", "image": "shop_buy", **NO_POPUP, "after": 2.5, "fixed": True})
            after = self.balance()
            if money - after != item.price:
                raise FlowError(f"mua {item.name} mà số dư đổi từ {money} thành {after}, dừng để bạn xem")
            money = after
            bot.log(f"  Đã mua {item.name}: {bot.progress['bought']}" + (f"/{want}" if want < 99 else "") + f", còn {money}")
        bot.log(f"  {item.name}: hôm nay đủ {bot.progress['bought']}." if item.limit else f"  {item.name}: lần này mua {bot.progress['bought']}.")

    def refresh(self):
        """Làm mới Shop Trang Viên, chỉ khi nút đang ghi 'Làm mới miễn phí'."""
        bot = self.bot
        if bot.progress["refreshed"] >= MAX_REFRESH:
            return False
        button = bot.wait_for("shop_refresh_free", {"timeout": 3, "threshold": 0.92})
        if not button:
            bot.log("  Hết lượt làm mới miễn phí.")
            return False
        bot.progress["refreshed"] += 1
        bot.tap(*button.center)
        bot.log(f"  Làm mới miễn phí lần {bot.progress['refreshed']}")
        bot.sleep(3)
        return True


def buy(bot, step):
    Buyer(bot, step["item"]).run(step["count"])
