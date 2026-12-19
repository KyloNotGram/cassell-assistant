"""Hư Cảnh Mê Vực (Mùa giải): BOSS hằng ngày, rương treo máy, thưởng xếp hạng, vượt ải và nâng cấp Tín Hiệu Tư Duy."""
import cv2
import numpy as np

from . import battles
from .bot import BLANK, HOME, FlowError
from .explore import set_tick, watch
from .reader import Reader, enlarge

KEEP = {"popups": False}  # các hộp ở đây làm mờ màn phía sau, đừng để bị đóng như popup
ASIDE = (1200, 640)       # chỗ trống của Tín Hiệu Tư Duy, chạm để đóng hộp
HEADER = (600, 30)        # thanh tiêu đề của bản đồ ải: (640, 665) ở đó là rương treo máy
LOCKED = {"region": [815, 595, 1000, 650]}  # thanh "Đếm ngược mở khóa bản đồ Chương N"
DONE = {"region": [1170, 655, 1280, 700]}
PLUS_DOT = {"region": [860, 480, 912, 532]}
RANK_DOT = {"region": [500, 634, 544, 677], "threshold": 0.8}  # dấu ! ở nút Thưởng của Hư Cảnh
CELLS = ((652, 270), (1004, 270), (652, 422), (1004, 422))     # bốn ô nguyên liệu quanh một thuộc tính

# Bậc bằng nhau thì nâng theo thứ tự này: (tên, chỗ bấm, vùng số bậc trên màn Tín Hiệu Tư Duy).
ELEMENTS = {
    "tinh_than": ("Tinh Thần", (275, 560), (224, 520, 254, 542)),
    "lua": ("Lửa", (1027, 412), (977, 372, 1007, 394)),
    "gio": ("Gió", (1082, 212), (1032, 171, 1062, 193)),
    "dat": ("Đất", (535, 600), (487, 558, 517, 580)),
    "nuoc": ("Nước", (820, 545), (769, 505, 799, 527)),
}


def open_hub(bot):
    """Từ sảnh vào Hư Cảnh. Trả về False khi sảnh không có ô Mùa giải."""
    if not bot.wait_for("mv_entry", {"timeout": 8, "region": [1000, 470, 1150, 540]}):
        bot.log("  Sảnh không có ô Mùa giải, có thể mùa đã kết thúc.")
        return False
    bot._step({"do": "tap_xy", "at": [1075, 510], "require": HOME, "after": 4, "fixed": True, "expect": "mv_hub"})
    return True


def open_page(bot, at, page):
    bot._step({"do": "tap_xy", "at": list(at), "require": "mv_hub", "after": 4, "fixed": True, "expect": page})
    bot.sleep(1.5)


def enter(bot, at, page):
    """Từ sảnh vào thẳng một màn của Hư Cảnh. Trả về False khi sảnh không có ô Mùa giải."""
    if not open_hub(bot):
        return False
    open_page(bot, at, page)
    return True


# ---- Tái Tạo Dị Chất ----------------------------------------------------------
def boss(bot):
    """Đánh BOSS một trận để lấy thưởng ngày. Đã nhận rồi thì không đánh nữa."""
    if not enter(bot, (400, 486), "mv_boss"):
        return
    if bot.wait_for("mv_done", {"timeout": 2, **DONE}):
        bot.log("  Thưởng BOSS hôm nay đã nhận.")
        return
    bot._step({"do": "tap_xy", "at": [1185, 644], "require": "mv_boss", "after": 4, "fixed": True, "expect": "hw_team"})
    bot.tap(650, 455)
    bot.sleep(3)
    bot._skip_battle({"image": "popup_blank_battle_end", "timeout": 240})
    bot.sleep(1.5)
    bot.tap(*BLANK)
    bot.sleep(3)
    if not bot.wait_for("mv_boss", {"timeout": 25}) or not bot.wait_for("mv_done", {"timeout": 8, **DONE}):
        raise FlowError("đánh BOSS xong mà game chưa báo đã nhận thưởng")
    battles.note(bot, "Đã đánh BOSS")
    bot.log("  Đã đánh BOSS và nhận thưởng ngày.")


# ---- Thử Thách Phân Tách ------------------------------------------------------
def rank(bot):
    """Nút Thưởng ở màn Hư Cảnh: thưởng xếp hạng lực chiến mỗi ngày. Chỉ mở khi có dấu ! đỏ."""
    if not bot.wait_for("rw_dot", {"timeout": 3, **RANK_DOT, **KEEP}):
        bot.log("  Thưởng xếp hạng: chưa có gì để nhận.")
        return
    bot._step({"do": "tap_xy", "at": [487, 675], "require": "mv_hub", "after": 2, "fixed": True})
    if not bot.wait_for("mv_rank_box", {"timeout": 12, **KEEP}):
        raise FlowError("không mở được Thưởng Lực Chiến")
    button = bot.wait_for("mv_rank_all", {"timeout": 4, **KEEP})
    if not button:
        raise FlowError("hộp Thưởng Lực Chiến không có nút Nhận hết")
    bot.tap(*button.center)
    if not bot.wait_for("popup_blank_reward", {"timeout": 10, **KEEP}):
        raise FlowError("bấm Nhận hết mà không thấy bảng quà")
    bot.log("  Đã nhận thưởng xếp hạng lực chiến Hư Cảnh")
    for _ in range(6):  # bảng quà, rồi hộp Thưởng Lực Chiến nếu chưa tự đóng
        bot.sleep(1.5)
        if bot.wait_for("mv_hub", {"timeout": 2, **KEEP}):
            return
        bot.tap(*HEADER)
    raise FlowError("không quay lại được màn Hư Cảnh")


def idle(bot):
    """Nhận cả hai chỗ: thưởng xếp hạng ở nút Thưởng, rồi rương treo máy ở bản đồ ải."""
    if not open_hub(bot):
        return
    rank(bot)
    open_page(bot, (870, 338), "mv_stage")
    bot.tap(640, 630)
    if not bot.wait_for("mv_idle", {"timeout": 12, **KEEP}):
        raise FlowError("không mở được rương treo máy")
    bot.sleep(1)
    bot.tap(638, 548)
    if not bot.wait_for("popup_blank_reward", {"timeout": 8, **KEEP}):
        bot.log("  Chưa có thưởng treo máy để nhận.")  # vừa nhận xong, chưa đủ 10 phút
    else:
        bot.sleep(1.5)
        bot.tap(*HEADER)
        bot.sleep(1.5)
        bot.log("  Đã nhận thưởng treo máy Hư Cảnh")
    if bot.wait_for("mv_idle", {"timeout": 3, **KEEP}):
        bot.tap(878, 145)
        bot.sleep(1.5)


def stages(bot, minutes):
    """Tự đánh tiếp từ ải đang dở tới khi thua hoặc hết giờ."""
    if not enter(bot, (870, 338), "mv_stage"):
        return
    button = bot.wait_for("mv_next", {"timeout": 6, "region": [980, 640, 1280, 705]})
    if not button:
        bot.log("  Không có ải tiếp theo: đã qua hết ải đang mở.")
        return
    if bot.see(bot.shot(), "mv_locked", LOCKED):  # đã đánh hết chương, chương sau đang đếm ngược mới mở
        bot.log("  Chương tiếp theo chưa mở khóa: đã qua hết ải đang mở.")
        return
    bot.tap(*button.center)
    bot.sleep(4)
    if not bot.wait_for("hw_team", {"timeout": 20, **KEEP}):
        if bot.see(bot.shot(), "mv_locked", LOCKED):
            bot.log("  Chương tiếp theo chưa mở khóa: đã qua hết ải đang mở.")
            return
        raise FlowError("không mở được màn chuẩn bị của ải tiếp theo")
    for at in ((712, 525), (712, 565)):  # Tự động khiêu chiến; Thử lại 10 lần sau khi thất bại
        set_tick(bot, "hw_team", at, True)
    bot.tap(650, 455)
    watch(bot, minutes)


# ---- Tín Hiệu Tư Duy ------------------------------------------------------------
def level(reader, screen, region):
    """Bậc của một thuộc tính (chữ trắng trên nền màu), không chắc thì None."""
    x1, y1, x2, y2 = region
    gray = screen[y1:y2, x1:x2].min(axis=2).astype(float)
    low, high = np.percentile(gray, 20), gray.max()
    if high - low < 60:
        return None
    big = enlarge(np.clip((gray - low) / (high - low) * 255, 0, 255).astype(np.uint8))
    _, labels, stats, _ = cv2.connectedComponentsWithStats((big >= 128).astype(np.uint8))
    digits = []
    for x, y, w, h, _, i in sorted((*map(int, s), i) for i, s in enumerate(stats) if i):
        if h < 50:  # đốm sáng của nền; chữ số cao khoảng 68
            continue
        digits.append(reader._digits(np.where(labels == i, big, 0)[y:y + h, x:x + w], h) if h < 76 else None)
    return int("".join(digits)) if digits and None not in digits else None


def levels(bot, reader):
    """{thuộc tính: bậc}. Nền có tia sáng chạy qua số, nên mỗi số phải ra giống nhau hai lần."""
    sure, last = {}, {}
    for _ in range(25):
        screen = bot.shot()
        if bot.see(screen, "mv_signal"):
            for key, (_, _, region) in ELEMENTS.items():
                now = level(reader, screen, region)
                if now is not None and key not in sure:
                    if last.get(key) == now:
                        sure[key] = now
                    last[key] = now
            if len(sure) == len(ELEMENTS):
                return sure
        bot.sleep(0.4)
    raise FlowError("không đọc được bậc của các thuộc tính")


def lowest(found):
    """Bậc thấp nhất; bằng nhau thì theo thứ tự của ELEMENTS."""
    return min(ELEMENTS, key=lambda k: found[k])


def close_box(bot):
    """Về lại màn Tín Hiệu Tư Duy, đóng từng lớp hộp một."""
    for _ in range(6):
        if bot.wait_for("mv_signal", {"timeout": 2, **KEEP}):
            return
        bot.tap(*ASIDE)
        bot.sleep(2)
    raise FlowError("không đóng được hộp nâng cấp")


def crystal(bot):
    """Nâng Pha Lê Trục Quang, chỉ bấm khi nút có dấu ! đỏ (đủ nguyên liệu)."""
    bot.tap(620, 200)
    if not bot.wait_for("mv_plus", {"timeout": 12, **KEEP}):
        raise FlowError("không mở được Pha Lê Trục Quang")
    count = 0
    while count < 50 and bot.wait_for("rw_dot", {"timeout": 3, **PLUS_DOT, **KEEP}):
        if not bot.see(bot.shot(), "mv_plus"):
            raise FlowError("không còn thấy nút Tăng Cấp")
        bot.tap(812, 521)
        count += 1
        bot.sleep(3)  # chờ dòng chữ cộng thuộc tính tan hết
    bot.log(f"  Pha Lê Trục Quang: lên {count} bậc." if count else "  Pha Lê Trục Quang: chưa đủ nguyên liệu.")
    close_box(bot)


def is_empty(screen, cell):
    """Ô chưa lắp có dấu + (trắng, hoặc vàng chanh khi ghép được) nằm giữa ô."""
    x, y = cell
    green = screen[y - 18:y + 19, x - 18:x + 19, 1].astype(int)
    across, down = green[13:24].mean(axis=1).max(), green[:, 13:24].mean(axis=0).max()
    return bool(min(across, down) > 180)


def merge(bot):
    """Ghép từng ô còn đủ nguyên liệu (có dấu ! đỏ) của thuộc tính đang mở. Trả về số ô đã ghép."""
    count = 0
    for x, y in CELLS:
        dot = {"region": [x + 18, y - 64, x + 62, y - 20], "threshold": 0.8, **KEEP}
        if not bot.wait_for("rw_dot", {"timeout": 2, **dot}):
            continue
        bot.tap(x, y)
        if not bot.wait_for("mg_box", {"timeout": 8, **KEEP}):
            raise FlowError("không mở được hộp Lắp nguyên liệu")
        button = bot.wait_for("mg_button", {"timeout": 4, **KEEP})
        if not button:
            raise FlowError("hộp Lắp nguyên liệu không có nút Ghép")
        bot.tap(*button.center)
        bot.sleep(3)
        if bot.see(bot.shot(), "mg_box") or bot.wait_for("rw_dot", {"timeout": 0, **dot}):
            raise FlowError("bấm Ghép mà ô nguyên liệu chưa được lắp")
        count += 1
    return count


def elements(bot, choice, reader):
    """Nâng thuộc tính tới khi không đủ Dấu Vết Khúc Xạ; phần dư thì ghép từng ô, để dành cho bậc sau. choice: "thap_nhat" hoặc một khóa của ELEMENTS."""
    for _ in range(20):
        found = levels(bot, reader)
        key = lowest(found) if choice == "thap_nhat" else choice
        name, at, region = ELEMENTS[key]
        bot.tap(*at)
        bot.sleep(2.5)
        # Thiếu nguyên liệu thì nút này thành "Tăng Bậc".
        button = bot.wait_for("mv_quick", {"timeout": 4, "region": [730, 490, 920, 555], **KEEP})
        if not button:
            if bot.see(bot.shot(), "mv_signal"):
                raise FlowError(f"không mở được thuộc tính {name}")
            count = merge(bot)
            if not any(is_empty(bot.shot(), cell) for cell in CELLS):  # đủ bốn ô: bấm Tăng Bậc
                bot.tap(827, 523)
                bot.sleep(4)
                close_box(bot)
                now = levels(bot, reader)[key]
                if now <= found[key]:
                    raise FlowError(f"đã lắp đủ bốn ô mà {name} vẫn ở bậc {now}")
                bot.log(f"  {name}: bậc {found[key]} → {now}")
                continue
            bot.log(f"  {name} bậc {found[key]}: chưa đủ để lên bậc, " + (f"đã ghép trước {count} ô." if count else "chưa đủ ghép thêm ô nào."))
            close_box(bot)
            return
        bot.tap(*button.center)
        if not bot.wait_for("mv_quick_box", {"timeout": 8, **KEEP}):
            raise FlowError("không thấy hộp xác nhận Tăng bậc nhanh")
        confirm = bot.wait_for("mt_confirm", {"timeout": 4, **KEEP})
        if not confirm:
            raise FlowError("hộp Tăng bậc nhanh không có nút Xác nhận")
        bot.tap(*confirm.center)
        bot.sleep(4)
        close_box(bot)
        now = levels(bot, reader)[key]
        if now <= found[key]:
            raise FlowError(f"đã xác nhận mà {name} vẫn ở bậc {now}")
        bot.log(f"  {name}: bậc {found[key]} → {now}")


def upgrade(bot, choice):
    if not enter(bot, (1082, 184), "mv_signal"):
        return
    crystal(bot)
    if choice:
        elements(bot, choice, Reader())


def run(bot, step):
    if step["mode"] == "boss":
        boss(bot)
    elif step["mode"] == "idle":
        idle(bot)
    elif step["mode"] == "stages":
        stages(bot, step["minutes"])
    else:
        upgrade(bot, step["element"])
