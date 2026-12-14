"""Xưởng Gia Công: nhận hàng đã xong rồi đặt đơn mới vào ô trống, đơn cam trước.

Nút Làm Mới trừ Kim Cương ngay, không hỏi lại. Vì vậy số đã tiêu được ghi ra đĩa trước khi bấm,
và số dư phải giảm đúng bằng giá; khác đi thì dừng.
"""
from . import wallet
from .bot import HOME, FlowError
from .reader import Reader

FID = "gia_cong"
PRICE = 50
ICONS = [520, 555, 760, 612]       # hàng nút tròn ở sảnh
MANOR = (1063, 687)               # nút Trang Viên ở sảnh
BUILDING = (1190, 98)              # nhà xưởng, nhìn từ chỗ nhân vật đứng khi vừa vào Trang Viên
BALANCE = [1164, 18, 1234, 38]
REFRESH = (1155, 660)
BLANK = (300, 695)                 # chỗ trống của màn này; (640, 665) là một đơn hàng
CARD_X, CARD_STEP, CARD_Y, CARDS = 510, 102.6, 635, 6
NAMES = {"orange": "cam", "purple": "tím", "blue": "xanh"}
NO_POPUP = {"popups": False}       # bảng của màn này tự xử lý, đừng để chạm nhầm vào đơn hàng


def card_at(i):
    return round(CARD_X + CARD_STEP * i), CARD_Y


def quality(screen, i):
    """Phẩm chất của đơn thứ i theo vạch màu dưới thẻ; None nếu chỗ đó không có đơn."""
    x, _ = card_at(i)
    b, g, r = screen[681:685, x - 38:x + 38].reshape(-1, 3).mean(axis=0)
    if r - b > 60:
        return "orange"
    if b - g > 60:
        return "purple" if r - g > 30 else "blue"
    return None


class Workshop:
    def __init__(self, bot, reader=None):
        self.bot = bot
        self.reader = reader or Reader()
        self.placed = {}

    def open(self):
        """Nút ở sảnh chỉ hiện khi có hàng để nhận. Chỉ còn ô trống thì phải vào qua Trang Viên."""
        bot = self.bot
        m = bot.wait_for("workshop_icon", {"timeout": 3, "threshold": 0.8, "region": ICONS})
        if m:
            bot.tap(*m.center)
        else:
            # Trang Viên tải chậm: chỉ bấm một lần, bấm lại sẽ trúng nút Trang Trí.
            bot._step({"do": "tap_xy", "at": list(MANOR), "require": HOME, "after": 3, "fixed": True})
            if not bot.wait_for("manor_page", {"timeout": 30, **NO_POPUP}):
                raise FlowError("không mở được Trang Viên")
            bot.sleep(2.5)
            bot.tap(*BUILDING)  # nhân vật tự đi tới rồi tự mở xưởng
        if not bot.wait_for("workshop_page", {"timeout": 30, **NO_POPUP}):
            raise FlowError("không mở được Xưởng Gia Công")
        bot.sleep(1.5)

    def page(self):
        """Ảnh của Xưởng khi không có bảng nào che."""
        if not self.bot.wait_for("workshop_page", {"timeout": 12, **NO_POPUP}):
            raise FlowError("không còn ở màn Xưởng Gia Công")
        return self.bot.shot()

    def empty(self):
        """Số ô trống; hai ảnh liên tiếp phải đếm ra như nhau."""
        previous = None
        for _ in range(10):
            count = len(self.bot.tpl.find_all(self.page(), "workshop_plus", 0.8))
            if count == previous:
                return count
            previous = count
            self.bot.sleep(0.5)
        raise FlowError("không đếm được ô trống")

    def balance(self):
        previous = None
        for _ in range(12):
            text = self.reader.text(self.page(), BALANCE)
            if text and text.isdigit() and text == previous:
                return int(text)
            previous = text
            self.bot.sleep(0.5)
        raise FlowError("không đọc được Kim Cương trong Xưởng Gia Công")

    def claim(self):
        button = self.bot.see(self.page(), "workshop_claim")
        if not button:
            return
        self.bot.tap(*button.center)
        if not self.bot.wait_for("popup_blank_reward", {"timeout": 10, **NO_POPUP}):
            raise FlowError("bấm Nhận hết mà không thấy bảng quà")
        for _ in range(4):
            self.bot.tap(*BLANK)
            self.bot.sleep(1.5)
            if not self.bot.see(self.bot.shot(), "popup_blank_reward"):
                break
        else:
            raise FlowError("không đóng được bảng quà")
        self.bot.log("  Đã nhận hàng gia công xong")

    def place(self, kinds, empty):
        """Đặt các đơn có phẩm chất trong 'kinds', lần lượt theo thứ tự đó. Trả về số ô còn trống."""
        for kind in kinds:
            while empty:
                screen = self.page()
                i = next((i for i in range(CARDS) if quality(screen, i) == kind), None)
                if i is None:
                    break
                self.bot.tap(*card_at(i))
                button = self.bot.wait_for("workshop_start", {"timeout": 8, **NO_POPUP})
                if not button:
                    raise FlowError("không mở được đơn hàng")
                self.bot.tap(*button.center)
                self.bot.sleep(1.5)
                for _ in range(5):  # hộp đơn đang đóng thì các ô còn bị phủ mờ, chưa đếm được
                    now = self.empty()
                    if now == empty - 1:
                        break
                    self.bot.sleep(1)
                else:
                    raise FlowError(f"đặt đơn {NAMES[kind]} mà số ô trống đổi từ {empty} thành {now}")
                empty = now
                self.placed[kind] = self.placed.get(kind, 0) + 1
                self.bot.log(f"  Đã đặt 1 đơn {NAMES[kind]}, còn {empty} ô trống")
        return empty

    def refresh(self, cap):
        """Làm mới một lần. Trả về False khi hết mức cho phép hoặc không đủ Kim Cương."""
        bot = self.bot
        spent = wallet.spent_today(FID)
        if spent + PRICE > cap:
            if cap:
                bot.log(f"  Hôm nay đã làm mới {spent}/{cap} Kim Cương, dừng làm mới.")
            return False
        before = self.balance()
        if before < PRICE:
            bot.log(f"  Còn {before} Kim Cương, không đủ để làm mới.")
            return False
        if not bot.see(self.page(), "workshop_price", {"threshold": 0.93, "region": [1170, 644, 1226, 676]}):
            raise FlowError(f"giá làm mới không phải {PRICE} Kim Cương, không bấm")
        bot.check_stop()
        wallet.add_today(FID, PRICE)  # ghi trước khi bấm: lỡ crash thì thà làm mới thiếu chứ không tiêu quá mức
        bot.tap(*REFRESH)
        bot.sleep(2)
        after = self.balance()
        if before - after != PRICE:
            raise FlowError(f"làm mới mà Kim Cương đổi từ {before} thành {after}, dừng để bạn xem")
        screen = self.page()
        if None in [quality(screen, i) for i in range(CARDS)]:  # bỏ sót đơn cam thì sẽ làm mới phí Kim Cương
            raise FlowError("làm mới xong mà có đơn không nhận ra phẩm chất, dừng để bạn xem")
        bot.log(f"  Làm mới đơn: đã tiêu {spent + PRICE}/{cap} Kim Cương hôm nay")
        return True

    def run(self, fill, cap):
        self.open()
        self.claim()
        empty = self.empty()
        if not empty:
            self.bot.log("  Các ô đều đang gia công.")
            return
        empty = self.place(["orange"], empty)
        while empty and self.refresh(cap):
            empty = self.place(["orange"], empty)
        if fill:
            empty = self.place(["purple", "blue"], empty)
        done = ", ".join(f"{n} {NAMES[k]}" for k, n in self.placed.items()) or "không có đơn phù hợp"
        self.bot.log(f"  Lần này đặt: {done}. Còn {empty} ô trống.")


def run(bot, step):
    Workshop(bot).run(step["fill"], step["cap"])
