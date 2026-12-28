"""Game Giải Trí "Ai Là Gián Điệp": tự ghép trận rồi treo máy, đủ số trận trong tuần thì nhận thưởng nhiệm vụ.

Trong trận ứng dụng không chạm gì: hết giờ game tự điền mô tả và bỏ qua lượt bỏ phiếu. Trận kết thúc bằng bảng phe thắng,
bảng này không tự đóng nên phải bấm "Thoát game". Coi là xong khi màn chờ hoặc sảnh hiện lại.
Ảnh các màn trong trận được lưu vào data/gian_diep để bổ sung mẫu sau.
"""
import time
from datetime import date, datetime, timedelta

import numpy as np

from . import DATA, store
from .bot import HOME, HOME_BUTTON, FlowError, checkpoint, closed_for_today, game_day, report
from .vision import write_image

PATH = DATA / "gian_diep.json"
SHOTS = DATA / "gian_diep"
MAX_SHOTS = 40
CLOSES = "22:59"
MATCH_MINUTES = 40                 # quá lâu thế này là kẹt ở màn lạ
LOBBY = ["gd_start", "gd_cancel"]
WORD_AT = {"region": [700, 0, 900, 60]}  # ô "Từ của bạn", có ở mọi màn trong trận
CLAIMS = [850, 205, 962, 528]      # cột nút của bảng nhiệm vụ
NO_POPUP = {"popups": False}


def week(now=None):
    """Thứ 7 và chủ nhật tính chung một tuần, lấy ngày thứ 2 làm tên."""
    day = date.fromisoformat(game_day(now))
    return (day - timedelta(days=day.weekday())).isoformat()


def played():
    data = store.load(PATH)
    return data.get("count", 0) if data.get("week") == week() else 0


def add_match():
    count = played() + 1
    store.save(PATH, {"week": week(), "count": count})
    return count


def claim_button(screen):
    """Tâm nút nhận đầu tiên trong bảng nhiệm vụ: nút nhận màu cam, "Chưa đạt" màu xám."""
    x1, y1, x2, y2 = CLAIMS
    part = screen[y1:y2, x1:x2].astype(int)
    orange = (part[..., 2] - part[..., 0] > 90).mean(axis=1) > 0.5
    rows = np.flatnonzero(orange)
    if len(rows) < 15:
        return None
    end = next((i for i in range(1, len(rows)) if rows[i] != rows[i - 1] + 1), len(rows))
    return ((x1 + x2) // 2, int(y1 + rows[:end].mean())) if end >= 15 else None


def in_match(bot, screen):
    return bool(bot.see(screen, "gd_exit") or bot.see(screen, "gd_word", WORD_AT))


class Album:
    """Lưu mỗi màn lạ trong trận một ảnh, có giới hạn."""

    def __init__(self):
        self.last = None

    def add(self, screen):
        small = screen[::8, ::8].astype(int)
        if self.last is not None and np.abs(small - self.last).mean() < 8:
            return
        self.last = small
        if len(list(SHOTS.glob("*.png"))) < MAX_SHOTS:
            write_image(SHOTS / f"{datetime.now():%Y%m%d_%H%M%S}.png", screen)


def locked(bot, screen, card):
    """Thẻ trò chơi 'card' còn ghi "Sắp ra mắt". Mỗi thẻ có nhãn riêng ở góc dưới trái, nên chỉ xét quanh đúng thẻ đó."""
    m = bot.see(screen, card)
    if not m:
        return False
    x, y = m.center
    return bool(bot.see(screen, "gd_soon", {"region": [max(0, x - 260), y + 120, x + 140, y + 210]}))


def enter(bot):
    """Mở màn chờ. Trả về False khi game chưa mở trò này."""
    bot._step({"do": "tap_xy", "at": [1225, 520], "require": HOME, "after": 3, "fixed": True, "expect": "gd_card"})
    bot._step({"do": "tap", "image": "gd_card", "after": 3, "fixed": True, "expect": "gd_spy"})
    if locked(bot, bot.shot(), "gd_spy"):  # thẻ còn ghi "Sắp ra mắt, mở sau N ngày": game chưa mở trò này
        bot.log("  Ai Là Gián Điệp chưa ra mắt trong game (thẻ ghi Sắp ra mắt), bỏ qua hôm nay.")
        return False
    bot._step({"do": "tap", "image": "gd_spy", "after": 3, "fixed": True, "expect": "gd_start"})
    return True


def find_match(bot, minutes):
    """Bấm ghép và chờ vào trận. Quá giờ thì hủy ghép, trả về False."""
    start = bot.wait_for("gd_start", {"timeout": 12})
    if not start:
        raise FlowError("không thấy nút Bắt đầu ghép")
    bot.tap(*start.center)
    if not bot.wait_for("gd_cancel", {"timeout": 8, **NO_POPUP}) and bot.see(bot.shot(), "gd_start"):
        raise FlowError("bấm Bắt đầu ghép mà không thấy ghép")
    bot.log(f"  Đang ghép trận, chờ tối đa {minutes} phút")
    end, away = time.monotonic() + minutes * 60, 0
    while True:
        screen = bot.shot()
        away = 0 if bot.see(screen, LOBBY) else away + 1
        if away >= 3:  # màn chờ biến mất hẳn chứ không phải chớp một ảnh
            return True
        button = bot.see(screen, "gd_cancel")
        if button and time.monotonic() > end:
            bot.tap(*button.center)
            if bot.wait_for("gd_start", {"timeout": 8, **NO_POPUP}):
                return False
            end = time.monotonic() + 30  # ghép được đúng lúc hủy thì vòng sau sẽ thấy màn chờ biến mất
        elif not button and away == 0 and bot.see(screen, "gd_start"):
            raise FlowError("game tự hủy ghép trận")
        bot.sleep(1)


def sit_out(bot):
    """Treo máy tới khi trận kết thúc."""
    bot.log("  Đã vào trận, treo máy tới khi xong")
    album, end = Album(), time.monotonic() + MATCH_MINUTES * 60
    blanks = [n for n in bot.tpl.names() if n.startswith("popup_blank_") and not n.startswith("popup_blank_partner")]
    back = 0
    while time.monotonic() < end:
        screen = bot.shot()
        back = back + 1 if bot.see(screen, ["gd_start", HOME, HOME_BUTTON]) else 0
        if back >= 2:
            return
        if not back:
            album.add(screen)
            leave = bot.see(screen, "gd_exit")
            if leave:
                bot.tap(*leave.center)
            elif bot.see(screen, blanks):
                bot.tap(640, 665)
        bot.sleep(2)
    raise FlowError(f"sau {MATCH_MINUTES} phút vẫn chưa thấy trận kết thúc")


def claim(bot):
    bot.tap(325, 664)  # Nhiệm vụ tuần này
    count, scrolled = 0, False
    for _ in range(12):
        if not bot.wait_for("gd_tasks", {"timeout": 10, **NO_POPUP}):
            raise FlowError("không mở được bảng Nhiệm vụ Gián Điệp")
        bot.sleep(1)
        at = claim_button(bot.shot())
        if not at and not scrolled:  # bảng có hơn 4 mốc, phần dưới phải cuộn mới thấy
            bot.dev.swipe(560, 480, 560, 230)
            scrolled = True
            continue
        if not at:
            break
        bot.tap(*at)
        count += 1
        if bot.wait_for("popup_blank_reward", {"timeout": 8, **NO_POPUP}):
            bot.tap(640, 665)
            bot.sleep(1.5)
    bot.log(f"  Đã nhận {count} mốc nhiệm vụ tuần" if count else "  Chưa có mốc nhiệm vụ nào để nhận")
    if bot.see(bot.shot(), "gd_tasks"):
        bot.tap(978, 179)
        bot.sleep(1)


def run(bot, step):
    goal, alone = step["count"], False
    if not enter(bot):
        return
    while played() < goal and not closed_for_today(CLOSES):
        checkpoint(bot)
        report(bot, played(), goal)
        if not find_match(bot, step["wait"]):
            alone = True
            break
        sit_out(bot)
        bot.log(f"  Xong trận {add_match()}/{goal} của tuần này")
        if not bot.see(bot.shot(), "gd_start"):
            bot.go_home()
            enter(bot)
    claim(bot)
    if alone:  # báo lỗi để lượt chạy sau thử lại
        raise FlowError(f"không ghép được trận sau {step['wait']} phút, có thể chưa có người chơi")
