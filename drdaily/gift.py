"""Nhận quà: thư, Cây Thần Anh Đào, quà miễn phí trong Nạp và Phúc Lợi.

Nạp và Phúc Lợi có gói bán tiền thật: chỉ chạm trong PAY_ZONES, cộng đúng một cú vào nút miễn phí vừa nhận ra.
"""
from .bot import HOME, PAY_BLANK, PAY_ZONES, FlowError

NO_POPUP = {"popups": False}  # hộp nhận quà cũng có nút X, đừng để bị đóng như popup
# Mốc: (bông hoa, món quà để bấm). Hoa màu cam là mốc đang chờ nhận.
MILESTONES = {500: ((202, 347), (90, 386)), 1000: ((257, 202), (143, 240)),
              2000: ((400, 201), (508, 240)), 3000: ((697, 238), (809, 278))}


def is_ready(bot, screen, flower):
    x, y = flower
    return bot.see(screen, "tree_ready", {"region": [x - 30, y - 30, x + 30, y + 30]}) is not None


def tree(bot):
    """Nhận các mốc đang sáng. Không bao giờ bấm nút Tưới."""
    bot._step({"do": "tap_xy", "at": [961, 687], "require": HOME, "after": 3, "fixed": True, "expect": "guild_tree"})
    bot._step({"do": "tap", "image": "guild_tree", "after": 3, "fixed": True, "expect": "tree_page"})
    bot.sleep(1.5)
    count = 0
    for points, (flower, item) in MILESTONES.items():
        if not bot.wait_for("tree_page"):
            raise FlowError("không còn ở màn Cây Thần Anh Đào")
        if not is_ready(bot, bot.shot(), flower):
            continue
        bot.tap(*item)
        button = bot.wait_for("tree_claim", {"timeout": 8, **NO_POPUP})
        if not button:
            raise FlowError(f"không mở được hộp nhận mốc {points}")
        bot.tap(*button.center)
        bot.sleep(2.5)
        if not bot.wait_for("tree_page", {"timeout": 20}) or is_ready(bot, bot.shot(), flower):  # đóng bảng quà
            raise FlowError(f"bấm nhận mốc {points} mà chưa nhận được")
        count += 1
        bot.log(f"  Đã nhận mốc {points}")
    if not count:
        bot.log("  Chưa có mốc mới.")


def mail(bot):
    """Nhận quà trong thư. Nhận xong, đúng chỗ nút đó thành "Xóa nhanh": chỉ bấm một lần, không bấm lại."""
    bot._step({"do": "tap_xy", "at": [1106, 27], "require": HOME, "after": 2.5, "fixed": True})
    if not bot.wait_for("mail_open", {"timeout": 12, **NO_POPUP}):
        raise FlowError("không mở được Thư")
    button = bot.wait_for("mail_all", {"timeout": 3, "threshold": 0.93, **NO_POPUP})
    if not button:
        bot.log("  Không có quà trong thư.")
        return
    bot.tap(*button.center)
    if not bot.wait_for("popup_blank_reward", {"timeout": 15, **NO_POPUP}):
        raise FlowError("bấm Nhận Ngay mà không thấy bảng quà")
    bot.log("  Đã nhận quà trong thư")


def diary(bot):
    """Trang Viên -> Nhật Ký -> Nhận thưởng Trang Viên: quà khi bạn bè giúp đánh kẻ xâm nhập."""
    # Trang Viên tải chậm: chỉ bấm một lần, bấm lại sẽ trúng nút Trang Trí.
    bot._step({"do": "tap_xy", "at": [1063, 687], "require": HOME, "after": 3, "fixed": True})
    if not bot.wait_for("manor_page", {"timeout": 30, **NO_POPUP}):
        raise FlowError("không mở được Trang Viên")
    bot.sleep(2.5)
    bot.tap(1225, 679)
    if not bot.wait_for("nk_title", {"timeout": 12, **NO_POPUP}):
        raise FlowError("không mở được Nhật Ký Trang Viên")
    bot.sleep(1)
    bot.tap(330, 244)  # mở ra luôn ở thẻ Tin Tức
    if not bot.wait_for("nk_tab", {"timeout": 8, "region": [240, 215, 390, 275], **NO_POPUP}):
        raise FlowError("không mở được thẻ Nhận thưởng Trang Viên")
    button = bot.wait_for("nk_claim", {"timeout": 3, "region": [880, 510, 1060, 570], **NO_POPUP})  # hết quà thì nút xám
    if not button:
        bot.log("  Không có thưởng Trang Viên.")
        return
    bot.tap(*button.center)
    if not bot.wait_for("popup_blank_reward", {"timeout": 15, **NO_POPUP}):
        raise FlowError("bấm Nhận hết mà không thấy bảng quà")
    bot.log("  Đã nhận thưởng Trang Viên")


def element(bot):
    """Chi Viện -> KH Nguyên Tố -> Nhận thưởng treo máy. Không đụng tới nâng cấp nguyên tố."""
    bot._step({"do": "tap_xy", "at": [861, 687], "require": HOME, "after": 3, "fixed": True, "expect": "kh_entry"})
    bot._step({"do": "tap", "image": "kh_entry", "after": 3, "fixed": True, "expect": "kh_page"})
    for _ in range(2):  # cú đầu có thể bị mất vì lag
        if not bot.wait_for("kh_page", {"timeout": 12, **NO_POPUP}):
            raise FlowError("không còn ở màn KH Nguyên Tố")
        bot.tap(1066, 520)
        if bot.wait_for("popup_blank_reward", {"timeout": 6, **NO_POPUP}):
            bot.tap(160, 600)  # (640, 665) nằm trên nút Nguyên Tố Lửa
            bot.sleep(1.5)
            bot.log("  Đã nhận thưởng treo máy KH Nguyên Tố")
            return
    bot.log("  Chưa có thưởng treo máy để nhận.")


# ---- màn có gói bán tiền --------------------------------------------------
def enter_pay_page(bot, at, page):
    bot._step({"do": "tap_xy", "at": list(at), "require": HOME, "after": 3, "fixed": True})
    if not bot.wait_for(page, {"timeout": 20, **NO_POPUP}):
        raise FlowError(f"không mở được màn '{page}'")
    bot.fence = list(PAY_ZONES)
    bot.sleep(1.5)


def tap_once(bot, x, y):
    """Đúng một cú chạm ngoài PAY_ZONES, rồi khóa lại ngay. Không bao giờ bấm lại: chỗ đó có thể đã thành gói trả tiền."""
    bot.fence = [*PAY_ZONES, [x - 3, y - 3, x + 3, y + 3]]
    try:
        bot.tap(x, y)
    finally:
        bot.fence = list(PAY_ZONES)


def close_reward(bot, page):
    """Đóng bảng thưởng bằng cách chạm thanh tiêu đề. Trả về False nếu không thấy bảng nào."""
    seen = bot.wait_for("popup_blank_reward", {"timeout": 10, **NO_POPUP})
    for _ in range(5):
        if not seen:
            break
        bot.tap(*PAY_BLANK)
        bot.sleep(1.5)
        if not bot.see(bot.shot(), "popup_blank_reward"):
            break
    if not bot.wait_for(page, {"timeout": 15, **NO_POPUP}):
        raise FlowError(f"không quay lại được màn '{page}'")
    return bool(seen)


def free_button(bot, name, price):
    """Nút nhận của ô 'Quà Miễn Phí': tên ô và chữ trên nút đều phải khớp, đúng một chỗ, đứng yên trong hai ảnh liên tiếp."""
    previous, missing = None, 0
    for _ in range(10):
        screen = bot.shot()
        labels = bot.tpl.find_all(screen, name[0], 0.93, region=name[1])
        buttons = bot.tpl.find_all(screen, price[0], 0.93, region=price[1])
        at = buttons[0].center if len(labels) == len(buttons) == 1 else None
        if at and at == previous:
            return at
        missing = 0 if at else missing + 1
        if missing == 3:
            return None
        previous = at
        bot.sleep(0.5)
    raise FlowError("ô quà miễn phí không đứng yên, không bấm")


CARD = (("free_name", [520, 125, 715, 175]), ("free_price", [540, 240, 715, 288]))   # ô đầu tiên bên trái
ROW = (("deal_name", [700, 170, 870, 235]), ("deal_claim", [1120, 170, 1255, 235]))  # hàng đầu tiên
FREE = (("Quà Siêu Hời", (92, 170), CARD), ("Quà Tự Chọn", (92, 216), CARD), ("Ưu Đãi", (92, 264), ROW))


def free(bot):
    enter_pay_page(bot, (41, 440), "nap_page")
    for label, tab, (name, price) in FREE:
        bot.tap(*tab)
        bot.sleep(2.5)
        if not bot.wait_for("nap_page", {"timeout": 12, **NO_POPUP}):
            raise FlowError("không còn ở màn Nạp")
        at = free_button(bot, name, price)
        if not at:
            bot.log(f"  {label}: không có quà miễn phí (đã nhận).")
            continue
        tap_once(bot, *at)
        bot.sleep(1)
        if not close_reward(bot, "nap_page") and free_button(bot, name, price):
            raise FlowError(f"{label}: bấm nhận mà không được")
        bot.log(f"  {label}: đã nhận quà miễn phí")


VOID = (("hc_free_name", [235, 95, 500, 135]), ("hc_free_price", [500, 175, 655, 222]))  # ô đầu tiên bên trái
VOID_BOX = (("hc_box_name", [500, 232, 775, 275]), ("hc_box_free", [640, 475, 915, 528]))  # chữ "Miễn phí" liền nút Mua
STAGES = [0, 90, 200, 600]


def close_box(bot):
    """Đóng hộp xác nhận bằng nút X, nếu nó đang mở."""
    x = bot.see(bot.shot(), "popup_tap_x", {"region": [880, 160, 960, 210]})
    if x:
        tap_once(bot, *x.center)


def void(bot):
    """Chiêu Mộ -> Thuật Toán Thông Minh -> Shop -> Giai đoạn 1: chỉ nhận Quà Miễn Phí Hư Cảnh."""
    enter_pay_page(bot, (1165, 687), "recruit_title")  # màn Chiêu Mộ có nút roll bằng vé, khóa luôn từ đây
    tab = bot.wait_for("hc_tab", {"timeout": 5, "region": [0, 90, 190, 600], **NO_POPUP})
    if not tab:
        raise FlowError("không thấy tab Thuật Toán Thông Minh")
    bot.tap(*tab.center)
    shop = bot.wait_for("hc_shop", {"timeout": 12, "region": [1150, 130, 1240, 215], **NO_POPUP})
    if not shop:
        raise FlowError("không mở được Thuật Toán Thông Minh")
    tap_once(bot, *shop.center)
    if not bot.wait_for("shop_page", {"timeout": 12, **NO_POPUP}):
        raise FlowError("không mở được Shop Hư Cảnh")
    bot.sleep(1.5)
    stage = {"timeout": 5, "threshold": 0.95, "region": STAGES, **NO_POPUP}  # "Giai đoạn 3" cũng khớp tới 0.91
    if not bot.see(bot.shot(), "hc_stage_on", stage):  # shop tự mở giai đoạn mới nhất
        tab = bot.wait_for("hc_stage_off", stage)
        if not tab:
            raise FlowError("không thấy Quà Hư Cảnh-Giai đoạn 1")
        bot.tap(*tab.center)
        if not bot.wait_for("hc_stage_on", stage):
            raise FlowError("không mở được Giai đoạn 1")
        bot.sleep(1.5)
    at = free_button(bot, *VOID)
    if not at:
        bot.log("  Quà Hư Cảnh: không có quà miễn phí (đã nhận).")
        return
    tap_once(bot, *at)
    bot.sleep(1.5)
    buy = free_button(bot, *VOID_BOX)
    if not buy:
        close_box(bot)
        raise FlowError("hộp xác nhận không ghi Quà Miễn Phí Hư Cảnh với giá Miễn phí, không bấm Mua")
    tap_once(bot, *buy)
    bot.sleep(1)
    try:
        got = close_reward(bot, "shop_page")
    except FlowError:
        close_box(bot)  # cú bấm Mua bị lỡ: hộp còn mở thì các mục sau không về sảnh được
        raise
    if not got and free_button(bot, *VOID):
        raise FlowError("bấm nhận Quà Hư Cảnh mà không được")
    bot.log("  Quà Hư Cảnh: đã nhận quà miễn phí")


CARD_BUTTON, CARD_DOT = [1030, 630, 1190, 682], [1203, 620, 1236, 652]


def card_button(bot):
    """Nút Nhận Ngay, chỉ khi còn chấm đỏ ở góc. Hai nút mua thẻ nằm cao hơn vùng tìm."""
    screen = bot.shot()
    button = bot.see(screen, "card_claim", {"threshold": 0.93, "region": CARD_BUTTON})
    return button if button and bot.see(screen, "card_dot", {"threshold": 0.8, "region": CARD_DOT}) else None


def cards(bot):
    """Một nút nhận chung cho Thẻ Tuần, Thẻ Tháng và Thẻ Vĩnh Viễn đang có. Không bao giờ mua thẻ."""
    enter_pay_page(bot, (41, 440), "nap_page")
    tab = bot.wait_for("card_tab", {"timeout": 5, "region": [0, 90, 190, 600], **NO_POPUP})
    if not tab:
        raise FlowError("không thấy tab Thẻ Tháng")
    bot.tap(*tab.center)
    if not bot.wait_for("card_page", {"timeout": 12, **NO_POPUP}):
        raise FlowError("không mở được Thẻ Tháng")
    bot.sleep(2.5)
    button = card_button(bot)
    if not button:
        bot.log("  Thẻ tuần/tháng/vĩnh viễn: không có gì để nhận.")
        return
    tap_once(bot, *button.center)
    bot.sleep(1)
    if not close_reward(bot, "card_page") and card_button(bot):
        raise FlowError("bấm nhận thẻ mà không được")
    bot.log("  Thẻ tuần/tháng/vĩnh viễn: đã nhận")


def welfare(bot):
    """Sự kiện hết hạn thì tab biến mất và được bỏ qua."""
    enter_pay_page(bot, (41, 284), "gift_page")
    for label, tab, claim in (("Khế Ước Luân Hồi", "ev_contract", contract), ("Lời Thề Mát Lạnh", "ev_ice", ice)):
        # Sự kiện đứng đầu menu được game mở sẵn; tab đang chọn đổi màu nên không khớp hình mẫu của tab.
        if not bot.wait_for(f"{tab}_page", {"timeout": 2, **NO_POPUP}):
            m = bot.wait_for(tab, {"timeout": 2, "region": [0, 90, 190, 600], **NO_POPUP})
            if not m:
                bot.log(f"  {label}: không có sự kiện này.")
                continue
            bot.tap(*m.center)
            bot.sleep(2.5)
        if not bot.wait_for(f"{tab}_page", {"timeout": 12, **NO_POPUP}):
            raise FlowError(f"không mở được {label}")
        bot.log(f"  {label}: " + ("đã nhận" if claim(bot) else "chưa có gì để nhận"))


def contract(bot):
    """Ngày nhận được có chấm đỏ ở góc. Các thẻ và gói trả tiền nằm thấp hơn vùng tìm."""
    dots = bot.tpl.find_all(bot.shot(), "gift_dot", region=[480, 240, 1225, 385])
    if len(dots) != 1:
        return False
    x, y = dots[0].center
    tap_once(bot, x - 30, y + 28)
    bot.sleep(1)
    if not close_reward(bot, "gift_page"):
        raise FlowError("bấm nhận Khế Ước mà không thấy bảng thưởng")
    return True


def is_ticked(screen):
    """Ô đã tick có nền cam."""
    b, _, r = screen[580:594, 1090:1108].reshape(-1, 3).mean(axis=0)
    return r - b > 60


def ice(bot):
    """Đút hết kem đang có."""
    if not bot.wait_for("ice_mark", {"timeout": 3, **NO_POPUP}):
        return False
    if not is_ticked(bot.shot()):  # game nhớ ô này từ hôm trước, bấm nữa là bỏ tick
        tap_once(bot, 1099, 587)  # "Cho ăn hết kem một lần"
        bot.sleep(1)
    if not is_ticked(bot.shot()):
        raise FlowError("không tick được ô cho ăn hết kem")
    tap_once(bot, 907, 545)
    bot.sleep(3)
    close_reward(bot, "gift_page")
    return True


# ---- Đá Triết Gia -----------------------------------------------------------
ROLL_BUTTON, ROLL_FREE, ROLL_PRICE = [780, 615, 1005, 685], [780, 670, 900, 708], [945, 655, 990, 690]


def stone(bot):
    """Đổi năng lượng của Đá Thể Lực lấy Rương Tiếp Tế Thể Lực. Không đụng tới đá khác và nút Tăng Sao."""
    bot._step({"do": "tap_xy", "at": [1158, 27], "require": HOME, "after": 2.5, "fixed": True, "expect": "bag_page"})
    bot._step({"do": "tap", "image": "stone_tab", "after": 2, "fixed": True, "expect": "stone_page"})
    item = bot.wait_for("stone_item", {"timeout": 4, "threshold": 0.75, "region": [215, 80, 875, 690]})
    if not item:
        bot.log("  Không có Đá Thể Lực trong túi.")
        return
    bot.tap(*item.center)
    if not bot.wait_for("stone_name", {"timeout": 8, "region": [930, 125, 1110, 175]}):
        raise FlowError("không chọn được Đá Thể Lực")
    bot.sleep(1)
    screen = bot.shot()
    use = bot.see(screen, "stone_use", {"region": [1050, 640, 1256, 692]})
    if not use or not bot.see(screen, "stone_dot", {"threshold": 0.8, "region": [1234, 622, 1266, 654]}):
        bot.log("  Đá Thể Lực chưa đủ năng lượng.")
        return
    bot.tap(*use.center)
    if not bot.wait_for("stone_box", {"timeout": 8, **NO_POPUP}):
        raise FlowError("không mở được hộp dùng Đá Thể Lực")
    confirm = bot.wait_for("stone_confirm", {"timeout": 4, **NO_POPUP})  # game chọn sẵn số rương tối đa
    if not confirm:
        raise FlowError("không thấy nút Dùng trong hộp Đá Thể Lực")
    bot.tap(*confirm.center)
    if not bot.wait_for("popup_blank_reward", {"timeout": 10, **NO_POPUP}):
        raise FlowError("dùng Đá Thể Lực mà không thấy bảng quà")
    bot.log("  Đã dùng Đá Thể Lực, rương nằm trong túi đồ")


def free_roll(bot):
    """Nút Điểm Kim X1, chỉ khi có nhãn "Miễn phí" và giá đang là 0. Hết lượt thì nhãn mất, giá thành 1."""
    for _ in range(8):  # nhãn nhấp nháy sáng
        screen = bot.shot()
        button = bot.see(screen, "ph_page", {"region": ROLL_BUTTON})
        if button and bot.see(screen, "ph_free", {"region": ROLL_FREE}) and bot.see(
                screen, "ph_zero", {"threshold": 0.93, "region": ROLL_PRICE}):
            return button
        bot.sleep(0.6)
    return None


def roll(bot):
    """Sảnh Sự Kiện -> Đá Triết Gia: roll đúng một lần miễn phí, không bao giờ dùng vé hay Kim Cương."""
    bot._step({"do": "tap_xy", "at": [48, 100], "require": HOME, "after": 3, "fixed": True, "expect": "event_hall"})
    card = None
    for i in range(5):  # thẻ bị đẩy sang phải khi có nhiều sự kiện
        card = bot.wait_for("ph_card", {"timeout": 2, "region": [0, 115, 1280, 180]})
        if card or i == 4:
            break
        bot._step({"do": "swipe", "from": [1000, 400], "to": [500, 400], "require": "event_hall", "after": 1.5, "fixed": True})
    if not card:
        raise FlowError("không thấy Đá Triết Gia trong Sảnh Sự Kiện")
    bot.sleep(1)
    card = bot.wait_for("ph_card", {"timeout": 4, "region": [0, 115, 1280, 180]})  # thẻ có thể vừa trượt
    if not card:
        raise FlowError("thẻ Đá Triết Gia vừa biến mất")
    bot.tap(card.center[0], 400)
    if not bot.wait_for("ph_page", {"timeout": 15, "region": ROLL_BUTTON, **NO_POPUP}):
        raise FlowError("không mở được màn Đá Triết Gia")
    bot.fence = list(PAY_ZONES)  # màn này có nút nạp và nút roll bằng vé
    bot.sleep(1.5)
    button = free_roll(bot)
    if not button:
        if bot.see(bot.shot(), "ph_zero", {"threshold": 0.93, "region": ROLL_PRICE}):
            raise FlowError("giá roll là 0 mà không nhận ra nhãn Miễn phí, không bấm")
        bot.log("  Đá Triết Gia: hết lượt roll miễn phí hôm nay.")
        return
    tap_once(bot, *button.center)
    bot.sleep(2)
    if not close_reward(bot, "ph_page") and free_roll(bot):
        raise FlowError("bấm roll miễn phí mà không được")
    bot.log("  Đá Triết Gia: đã roll miễn phí 1 lần")


# ---- Đá Tập Luyện -----------------------------------------------------------
MATRIX_ROW = {"threshold": 0.8, "region": [1125, 205, 1200, 272]}  # dấu + ở hàng "Thời gian còn"; tên ma trận dài thì bảng rộng ra bên phải


def in_matrix(bot):
    """Ma Trận Cơ Bản không có bảng buff nên không có dấu +."""
    if not bot.wait_for("mt_space", {"timeout": 15, "threshold": 0.8}):
        raise FlowError("không còn ở màn Hiệp Hội Giả Kim")
    bot.sleep(1)
    return bot.wait_for("mt_plus", {"timeout": 3, **MATRIX_ROW})


def use_training_stone(bot, plus):
    """Dùng hết năng lượng để cộng giờ. Trả về False nếu không phải chủ ma trận hoặc không còn năng lượng."""
    for _ in range(3):  # dòng "Chỉ chủ Không Gian Ma Trận..." chỉ hiện chừng một giây, lỡ thì bấm lại
        bot.tap(*plus.center)
        if bot.wait_for(["mt_box", "mt_owner"], {"timeout": 4, **NO_POPUP}):
            break
    else:
        raise FlowError("không mở được hộp Đá Tập Luyện")
    if not bot.wait_for("mt_box", {"timeout": 2, **NO_POPUP}):
        bot.log("  Bạn chưa phải chủ ma trận nên chưa cộng giờ được, đợi tới lượt.")
        return False
    bot.sleep(1)
    if bot.wait_for("mt_zero", {"timeout": 1, "threshold": 0.93, "region": [455, 483, 520, 525], **NO_POPUP}):
        bot.log("  Đá Tập Luyện chưa có năng lượng.")
        bot.tap(943, 179)
        bot.sleep(1.5)
        return False
    button = bot.wait_for("mt_use", {"timeout": 4, "region": [765, 483, 910, 528], **NO_POPUP})  # game chọn sẵn mức tối đa
    if not button:
        raise FlowError("không thấy nút Dùng trong hộp Đá Tập Luyện")
    bot.tap(*button.center)
    bot.sleep(2)
    if bot.see(bot.shot(), "mt_box"):
        raise FlowError("bấm Dùng mà hộp Đá Tập Luyện vẫn còn")
    bot.log("  Đã dùng hết năng lượng Đá Tập Luyện")
    return True


def claim_matrix(bot):
    """Bấm Nhận Thưởng ở góc trái dưới, chỉ khi nút có dấu ! đỏ."""
    if not bot.wait_for("mt_claim", {"timeout": 2, "region": [195, 595, 245, 645], **NO_POPUP}):
        return
    bot.tap(135, 645)
    bot.sleep(2)
    close_reward(bot, "mt_space")
    bot.log("  Đã nhận thưởng ma trận")


def leave_matrix(bot):
    button = bot.wait_for("mt_exit", {"timeout": 8, "threshold": 0.8, "region": [1205, 85, 1275, 145]})
    if not button:
        raise FlowError("không thấy nút Thoát ma trận")
    bot.tap(*button.center)
    if not bot.wait_for("mt_exit_box", {"timeout": 8, **NO_POPUP}):
        raise FlowError("không thấy hộp xác nhận thoát ma trận")
    confirm = bot.wait_for("mt_confirm", {"timeout": 4, "region": [665, 388, 855, 443], **NO_POPUP})
    if not confirm:
        raise FlowError("không thấy nút Xác nhận thoát ma trận")
    bot.tap(*confirm.center)
    bot.sleep(2)
    if in_matrix(bot):
        raise FlowError("bấm thoát mà vẫn còn trong ma trận")


def quick_join(bot):
    space = bot.wait_for("mt_space", {"timeout": 8, "threshold": 0.8})
    if not space:
        raise FlowError("không thấy nút Không Gian Ma Trận")
    bot.tap(*space.center)
    button = bot.wait_for("mt_quick", {"timeout": 12})
    if not button:
        raise FlowError("không mở được danh sách ma trận")
    bot.tap(*button.center)
    bot.sleep(2)
    plus = in_matrix(bot)
    if not plus:
        raise FlowError("bấm Vào Nhanh mà chưa vào được ma trận")
    bot.log("  Đã vào nhanh một ma trận")
    return plus


def matrix(bot):
    """Hiệp Hội Giả Kim: cộng giờ buff bằng Đá Tập Luyện, thoát ma trận rồi Vào Nhanh.

    Chỉ chủ ma trận cộng giờ được. Thoát rồi vào lại là nhường quyền chủ cho người cùng ma trận tới lượt họ dùng đá.
    Không phải chủ hoặc hết năng lượng thì ở yên. Đang ở Ma Trận Cơ Bản (vd. lần trước bị ngắt sau khi thoát) thì vào nhanh trước.
    """
    bot._step({"do": "tap_xy", "at": [1151, 325], "require": HOME, "after": 3, "fixed": True, "expect": "mt_entry"})
    bot._step({"do": "tap", "image": "mt_entry", "after": 3, "fixed": True, "expect": "mt_space", "expect_threshold": 0.8})
    plus = in_matrix(bot)
    if not plus:
        claim_matrix(bot)
        use_training_stone(bot, quick_join(bot))
        claim_matrix(bot)
        return
    used = use_training_stone(bot, plus)
    claim_matrix(bot)  # sau khi cộng giờ, trước khi thoát
    if used:
        leave_matrix(bot)
        quick_join(bot)


def run(bot, step):
    {"tree": tree, "mail": mail, "free": free, "welfare": welfare, "cards": cards, "stone": stone, "roll": roll, "void": void, "matrix": matrix, "diary": diary, "element": element}[step["mode"]](bot)
