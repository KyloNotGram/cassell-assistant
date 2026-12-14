"""Thí Luyện Kiếm Vực trong Lối Chơi Hạn Giờ: vào kiếm đã chọn, theo điểm tập kết Hội, tự động đánh boss."""
import time
from datetime import datetime

from .bot import VN, FlowError, checkpoint, closed_for_today

NO_POPUP = {"popups": False}  # trong bản đồ không có popup của sảnh, đừng để bị chạm nhầm
SWORDS = {"Lười Biếng": (250, 455), "Tham Ăn": (515, 540), "Dục Vọng": (512, 250), "Phẫn Nộ": (740, 170),
          "Kiêu Ngạo": (850, 410), "Đố Kỵ": (1070, 225), "Tham Lam": (1048, 470)}
AUTO = [1150, 190, 1262, 228]     # hàng boss luôn đứng đầu danh sách địch
ENEMIES = (1195, 1262, 525)       # x trái, x phải, đáy của cột nút khiêu chiến
RALLY = [980, 590, 1280, 700]
FORWARD, RIGHT = (640, 150), (938, 374)
SWITCH_YES, SWITCH_NO = (758, 406), (518, 406)
WAIT_RALLY = 30   # giây chờ Hội đặt điểm tập kết trước khi tự đi tới boss
RETRY = 8         # giây giữa hai lần bấm cùng một lệnh đi


def auto_button(bot, screen):
    """(nút, đang bật?) của nút tự động đánh boss, hoặc None khi chưa đứng cạnh boss. Đang bật thì nút màu cam."""
    m = bot.see(screen, "kv_auto", {"region": AUTO})
    if not m:
        return None
    patch = screen[m.y:m.y + m.h, m.x:m.x + m.w].astype(int)
    return m, (patch[..., 2] - patch[..., 0]).mean() > 20


def arrow_ready(screen, at):
    """Mũi tên đi sang ô bên cạnh màu cam khi bấm được, màu xám khi đang hồi."""
    x, y = at
    patch = screen[y - 12:y + 12, x - 30:x + 30].astype(int)
    return (patch[..., 2] - patch[..., 0]).mean() > 40


def top_enemy(bot, screen, boss):
    """Nút khiêu chiến của người chơi đầu danh sách, hoặc None khi nút đang đếm ngược."""
    x1, x2, bottom = ENEMIES
    # Có boss thì hàng đầu là boss, người chơi đầu tiên ở hàng thứ hai.
    top = 285 if boss else 205
    return bot.see(screen, "kv_fight", {"region": [x1, top, x2, min(bottom, top + 70)]})


def next_tap(bot, screen, waited, follow=True, fight=False):
    """(việc, vị trí chạm) nên làm ở màn này, hoặc None nếu chỉ cần chờ."""
    rally = bot.see(screen, "kv_rally", {"region": RALLY})
    # Không có lá cờ thì Hội chưa đặt điểm: không bấm Tập Kết.
    if follow and rally and bot.see(screen, "kv_flag", {"region": RALLY}):
        return "đi tới điểm tập kết Hội", rally.center
    auto = auto_button(bot, screen)
    if auto and not auto[1]:
        return "bật tự động đánh boss", auto[0].center
    # Boss đã chết mà đang đứng ở điểm tập kết (nút đổi thành "Đang ở") thì vẫn khiêu chiến để kiếm điểm.
    here = bot.see(screen, "kv_here", {"region": RALLY})
    enemy = top_enemy(bot, screen, auto) if fight and (auto or here) else None
    if enemy:
        return "khiêu chiến người trên cùng", enemy.center
    if auto:
        return None
    if waited >= (WAIT_RALLY if follow else 0):  # Hội chưa đặt điểm: hoặc không theo Hội: tự đi tới boss gần nhất
        if bot.see(screen, "kv_move", {"region": [550, 170, 730, 210], "threshold": 0.7}):
            return "tự đi lên", FORWARD
        if arrow_ready(screen, RIGHT):
            return "tự đi sang phải", RIGHT
    return None


def enter(bot, sword):
    bot._step({"do": "tap_xy", "at": [1219, 490], "require": "home_anchor", "after": 3, "fixed": True, "expect": "kv_list"})
    bot._step({"do": "tap", "image": "kv_card", "after": 3, "fixed": True, "expect": "kv_map", **NO_POPUP})
    bot._step({"do": "tap_xy", "at": list(SWORDS[sword]), "require": "kv_map", "after": 2, "fixed": True,
               "expect": "kv_go", **NO_POPUP})
    bot._step({"do": "tap", "image": "kv_go", "after": 4, "fixed": True, "expect": "kv_area", **NO_POPUP})


def run(bot, step, flow_open=None):
    """Ở lại đánh tới giờ đóng cửa. 'close' là giờ kết thúc, vd. "20:15"."""
    over = flow_open or (lambda: closed_for_today(step["close"], datetime.now(VN)))
    enter(bot, step["sword"])
    bot.log(f"  Đã vào {step['sword']}")
    start, tapped, lost = time.monotonic(), {}, None
    while not over():
        checkpoint(bot)  # ở đây đánh liên tục, không có lúc hết trận
        screen = bot.shot()
        now = time.monotonic()
        if bot.see(screen, "kv_switch"):  # Hội dời điểm tập kết sang kiếm khác
            follow = step["rally"]
            if follow:
                bot.log("  Theo Hội sang kiếm khác")
            bot.tap(*(SWITCH_YES if follow else SWITCH_NO))
            lost = None
            bot.sleep(4)
            continue
        if not bot.see(screen, "kv_area"):
            # Boss bị hạ, đang chuyển bản đồ hoặc bảng kết quả che màn.
            lost = lost or now
            if now - lost > 60:
                if over():
                    break
                raise FlowError("không còn ở trong Thí Luyện Kiếm Vực")
            bot.sleep(2)
            continue
        lost = None
        todo = next_tap(bot, screen, now - start, step["rally"], step["fight"])
        if todo and now - tapped.get(todo[0], -RETRY) >= RETRY:
            what, at = todo
            if what not in tapped:
                bot.log(f"  {what[0].upper()}{what[1:]}")
            tapped[what] = now
            bot.tap(*at)
        bot.sleep(2)
    bot.log("  Hết giờ Thí Luyện Kiếm Vực, thưởng điểm gửi qua thư.")
