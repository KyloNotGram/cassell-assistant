"""Lì xì nổi ở giữa cạnh dưới màn hình: chạm là nhận ngay, nhận xong thì cái kế tiếp hiện ra cùng chỗ."""
import cv2
import numpy as np

from .bot import BLANK, HOME, game_day

ROW = (500, 558, 780, 610)  # hàng biểu tượng nổi; mỗi lúc số biểu tượng một khác nên vị trí xê dịch ngang
MIN_SCORE = 0.8             # có lì xì: 0,85 trở lên; không có: dưới 0,5
MAX_TAPS = 30               # chặn lặp vô tận
MAX_MISSES = 2              # bấm mà không mở được ngần này lần trong ngày thì coi như hết lượt


def find(bot, screen):
    """Tâm của lì xì nổi, hoặc None. Biểu tượng trong suốt nên chỉ so phần màu đỏ, không so cả ảnh."""
    x1, y1, x2, y2 = ROW
    part = screen[y1:y2, x1:x2].astype(np.int16)
    red = np.clip(part[..., 2] - np.maximum(part[..., 0], part[..., 1]), 0, 255).astype(np.float32)
    shape = bot.tpl.get("lixi_float")[..., 0].astype(np.float32)
    if red.max() < 30:
        return None
    _, score, _, (x, y) = cv2.minMaxLoc(cv2.matchTemplate(red, shape, cv2.TM_CCOEFF_NORMED))
    return (x1 + x + shape.shape[1] // 2, y1 + y + shape.shape[0] // 2) if score >= MIN_SCORE else None


def _opened(bot):
    for _ in range(6):
        bot.sleep(0.5)
        if bot.tpl.is_dimmed(bot.shot(), "home_icons"):
            return True
    return False


def grab(bot):
    """Nhận hết lì xì nổi nếu đang ở sảnh. Trả về số cái đã nhận."""
    day, misses = getattr(bot, "lixi_misses", (None, 0))
    if day != game_day():
        misses = 0
    count = 0
    while count < MAX_TAPS and misses < MAX_MISSES:
        screen = bot.shot()
        at = find(bot, screen) if bot.see(screen, HOME) else None
        if not at:
            break
        bot.tap(*at)
        if not _opened(bot):
            misses += 1
            continue
        count, misses = count + 1, 0
        bot.sleep(1)
        bot.tap(*BLANK)
        if not bot.wait_for(HOME, {"timeout": 10}):
            break
    bot.lixi_misses = (game_day(), misses)
    if count:
        bot.log(f"Đã nhận {count} lì xì nổi ở sảnh")
    return count
