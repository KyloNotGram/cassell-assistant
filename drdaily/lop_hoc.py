"""Game Giải Trí "Lớp Học Tư Bản của Tô Ân Hi": vào lớp một lần rồi treo máy tới khi hết giờ, nhận thưởng nhiệm vụ tham gia.

Ứng dụng không mua bán gì: 30 ngày game, mỗi ngày 30 giây (khoảng 15 phút), vốn 10.000 để nguyên. Hết giờ game hiện
"Bảng thành tích", bấm "Thoát" là về màn mở lớp. Nhiệm vụ "1 lần tham gia" (200 Xu Giải Trí) chỉ cần vào lớp, các mốc tiền
mặt còn lại cần buôn bán thật nên bỏ qua.
Biết đã tham gia chưa nhờ bảng nhiệm vụ: nhận xong thì dòng "tham gia" biến mất, dòng đầu là nhiệm vụ tiền mặt.
"""
import time

from .bot import HOME, HOME_BUTTON, FlowError, closed_for_today
from .gian_diep import NO_POPUP, claim_button, locked

CLOSES = "22:59"
MATCH_MINUTES = 30                       # một lớp chừng 15 phút, quá lâu thế này là kẹt ở màn lạ
FIRST_ROW = {"region": [300, 215, 700, 262]}  # dòng nhiệm vụ đầu tiên của bảng


def in_match(bot, screen):
    return bool(bot.see(screen, "lh_day"))


def enter(bot):
    """Vào màn mở lớp. Trả về False khi game chưa mở trò này."""
    bot._step({"do": "tap_xy", "at": [1225, 520], "require": HOME, "after": 3, "fixed": True, "expect": "gd_card"})
    bot._step({"do": "tap", "image": "gd_card", "after": 3, "fixed": True, "expect": "lh_card"})
    if locked(bot, bot.shot(), "lh_card"):
        bot.log("  Lớp Học Tư Bản chưa mở trong game (thẻ ghi Sắp ra mắt), bỏ qua hôm nay.")
        return False
    bot._step({"do": "tap", "image": "lh_card", "after": 3, "fixed": True, "expect": "lh_open"})
    return True


def open_tasks(bot):
    bot.tap(1185, 168)  # nút Nhiệm Vụ
    if not bot.wait_for("lh_tasks", {"timeout": 10, **NO_POPUP}):
        raise FlowError("không mở được bảng Nhiệm vụ Lớp Học")
    bot.sleep(1)


def close_tasks(bot):
    if bot.see(bot.shot(), "lh_tasks"):
        bot.tap(978, 179)
        bot.sleep(1)


def joined(bot):
    """Đã vào lớp trong sự kiện này chưa. Mở bảng nhiệm vụ: nút Nhận đang sáng hoặc dòng tham gia đã mất là đã vào."""
    open_tasks(bot)
    screen = bot.shot()
    done = bool(bot.see(screen, "lh_cash", FIRST_ROW) or claim_button(screen))
    close_tasks(bot)
    return done


def play(bot):
    """Mở lớp, vào lớp học, rồi treo máy tới khi bảng thành tích hiện ra và thoát."""
    bot.tap(828, 533)  # Mở lớp
    start = bot.wait_for("lh_start", {"timeout": 10, **NO_POPUP})
    if not start:
        raise FlowError("không thấy nút Vào lớp học")
    bot.tap(*start.center)
    if not bot.wait_for("lh_day", {"timeout": 60, **NO_POPUP}):
        raise FlowError("bấm Vào lớp học mà lớp không bắt đầu")
    bot.log("  Đã vào lớp, treo máy tới khi hết giờ (khoảng 15 phút)")
    sit_out(bot)


def sit_out(bot):
    """Treo máy tới khi trận kết thúc, không chạm gì trong lúc đang học."""
    end, back = time.monotonic() + MATCH_MINUTES * 60, 0
    while time.monotonic() < end:
        screen = bot.shot()
        back = back + 1 if bot.see(screen, ["lh_open", HOME, HOME_BUTTON]) else 0
        if back >= 2:
            return
        leave = bot.see(screen, "lh_exit") if bot.see(screen, "lh_result") else None
        if leave:
            bot.tap(*leave.center)
            bot.sleep(2)
            continue
        bot.sleep(3)
    raise FlowError(f"sau {MATCH_MINUTES} phút vẫn chưa thấy lớp học kết thúc")


def claim(bot):
    open_tasks(bot)
    at = claim_button(bot.shot())
    if at:
        bot.tap(*at)
        if bot.wait_for("popup_blank_reward", {"timeout": 8, **NO_POPUP}):
            bot.tap(640, 665)
            bot.sleep(1.5)
        bot.log("  Đã nhận thưởng nhiệm vụ tham gia Lớp Học Tư Bản")
    else:
        bot.log("  Chưa có nhiệm vụ Lớp Học nào để nhận")
    close_tasks(bot)


def run(bot, step):
    if not enter(bot):
        return
    if not joined(bot):
        if closed_for_today(CLOSES):
            raise FlowError("đã quá giờ đóng cửa Lớp Học Tư Bản")
        play(bot)
    else:
        bot.log("  Đã vào lớp trong sự kiện này, chỉ nhận thưởng")
    claim(bot)
