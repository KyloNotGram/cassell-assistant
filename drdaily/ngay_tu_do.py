"""Ngày Tự Do trong Lối Chơi Hạn Giờ: vào quảng trường đã chọn, đứng ở cờ để nhận cống hiến, hết Thể Lực thì quay lại.

Vòng liên server 20:45 (chỉ Top 2 Hội) cùng luật, cùng bản đồ, chỉ khác màu giao diện; bước có "start" là vòng này."""
import time
from datetime import datetime

import cv2
import numpy as np

from .bot import VN, FlowError, checkpoint, closed_for_today
from .reader import Reader, enlarge

NO_POPUP = {"popups": False}  # trong quảng trường không có popup của sảnh, đừng để bị chạm nhầm
# Không theo tập kết thì chỉ vào đúng quảng trường người dùng chọn. Nút "Tập Kết" đưa sang quảng trường Hội đặt điểm.
PLACES = {"Bắc": (765, 165), "Tây": (320, 470), "Đông": (1055, 450), "Trung Tâm": (640, 440)}
FLAGS = {"Cờ Trái": (373, 568), "Cờ Chủ": (638, 568), "Cờ Phải": (904, 568)}
GO = [280, 540, 1000, 596]
MAP_FAR = [20, 186, 105, 214]     # nhãn "Bản đồ" khi chưa tới cờ
MAP_NEAR = [280, 186, 366, 214]   # tới cờ thì bảng số người đẩy nhãn này sang phải
ENEMIES = [1195, 205, 1262, 525]  # cột nút khiêu chiến, lực chiến giảm dần từ trên xuống
RALLY = [980, 590, 1280, 700]
LABEL = (1045, 600, 1268, 646)    # tên điểm tập kết, vd. "Q.Trường Ngoại Vi-Cờ Chủ"
RALLY_TRIES = 3  # bấm Tập Kết chừng này lần vẫn chưa tới thì tạm vào quảng trường đã chọn
RALLY_REST = 60  # rồi sau chừng này giây mới thử Tập Kết lại
WALK = 15        # giây chờ nhân vật đi tới cờ trước khi bấm lại
POINTS = [1046, 95, 1094, 116]    # số sau chữ "Điểm:", chữ sáng trên nền tối
TITLE = [940, 0, 1280, 42]  # chữ "Ngày Tự Do Liên Server" góc phải trên
HEADER = (640, 40)  # thanh tiêu đề của bản đồ, không có nút nào
JUMP = 80        # hai lần đọc liền nhau lệch hơn mức này thì coi là đọc sai
FIGHT_GAP = 16   # sau mỗi lần khiêu chiến phải chờ 15 giây


def points(reader, screen):
    """Cống hiến của mình trong trận, None khi đọc không chắc (vd. thông báo chạy ngang che mất)."""
    x1, y1, x2, y2 = POINTS
    gray = screen[y1:y2, x1:x2].min(axis=2)
    if gray.max() < 170:  # đang bị bảng khác phủ mờ
        return None
    big = enlarge(gray)
    _, labels, stats, _ = cv2.connectedComponentsWithStats((big >= 120).astype(np.uint8))
    blobs = sorted((*map(int, s[:4]), i) for i, s in enumerate(stats) if i and s[4] >= 40)
    if not blobs:
        return None
    tall = max(b[3] for b in blobs)
    floor = blobs[0][1] + blobs[0][3]
    # Chỉ được có chữ số: cùng cao, cùng đáy, không chạm mép vùng đọc.
    if not 44 <= tall <= 64 or any(b[3] < 0.85 * tall or abs(b[1] + b[3] - floor) > 5 for b in blobs):
        return None
    if blobs[0][0] == 0 or any(b[1] == 0 or b[1] + b[3] >= big.shape[0] for b in blobs):
        return None
    text = [reader._digits(np.where(labels == i, big, 0)[y:y + h, x:x + w], h) for x, y, w, h, i in blobs]
    return int("".join(text)) if None not in text else None


def weakest(bot, screen):
    """Nút khiêu chiến thấp nhất đang hiện, tức người yếu nhất trong danh sách đang thấy."""
    x1, y1, x2, y2 = ENEMIES
    for top in range(y2 - 70, y1 - 1, -40):
        m = bot.see(screen, "kv_fight", {"region": [x1, top, x2, top + 70]})
        if m:
            return m.center
    return None


def flagged(bot, screen):
    """Hội đã đặt điểm tập kết: có lá cờ cạnh tên điểm. Vòng liên server thì cờ đè lên cảnh nền, nên nhận bằng khung vàng."""
    if bot.see(screen, "kv_flag", {"region": RALLY}):
        return True
    x1, y1, x2, y2 = LABEL
    blue, green, red = np.median(screen[y1:y2, x1:x2].reshape(-1, 3), axis=0)
    return bool(min(green, red) > 200 and blue < 130)


def label_ink(screen):
    """Nét chữ của tên điểm tập kết: chữ sáng nền tối, hoặc chữ đen nền vàng ở vòng liên server."""
    x1, y1, x2, y2 = LABEL
    gray = screen[y1:y2, x1:x2].max(axis=2).astype(np.int16)
    return np.abs(gray - np.median(gray)) > 90


class Rally:
    """Đi theo điểm tập kết Hội. Nhớ tên điểm để biết khi Hội dời đi nơi khác."""

    def __init__(self):
        self.label, self.arrived, self.tries, self.last = None, False, 0, -1000

    def look(self, bot, screen, at, now):
        """Nút cần bấm, True khi đang lo phần tập kết (chưa cần bấm), hoặc None khi không có điểm để theo."""
        here = bot.see(screen, "kv_here", {"region": RALLY})
        button = bot.see(screen, "kv_rally", {"region": RALLY}) if not here else None
        if not here and not (button and flagged(bot, screen)):
            return None  # Hội chưa đặt điểm
        label = label_ink(screen)
        if self.label is None or (label != self.label).mean() > 0.04:
            self.label, self.arrived, self.tries, self.last = label, False, 0, -1000
            bot.log("  Đi theo điểm tập kết Hội")
        if at != "cờ":
            self.arrived = False
        elif here or self.tries and now - self.last >= WALK:
            self.arrived, self.tries = True, 0  # tới nơi; lỡ hết Thể Lực bị đưa về thì sẽ bấm lại từ đầu
        if self.arrived:
            return True
        if now - self.last < WALK:
            return True
        if here:
            return None  # đang ở đúng quảng trường, đi bộ tới cờ như thường
        if self.tries >= RALLY_TRIES:
            if now - self.last < RALLY_REST:
                return None
            self.tries = 0
        self.tries, self.last = self.tries + 1, now
        return button.center


def map_label(bot, screen, region):
    """Nhãn "Bản đồ" đang bấm được. Nền sau nhãn sáng tối tùy chỗ đứng, nên chỉ so nét chữ và độ sáng của chữ."""
    m = bot.see(screen, "td_map", {"region": region, "any_color": True})
    if not m:
        return False
    text = np.percentile(screen[m.y:m.y + m.h, m.x:m.x + m.w], 97)
    return bool(text >= 0.65 * np.percentile(bot.tpl.get("td_map"), 97))  # tối hơn là đang bị phủ mờ


def where(bot, screen):
    """"hồi phục" (hết Thể Lực, chưa bấm được gì), "cờ", "đường" (trong quảng trường nhưng chưa tới cờ), "bảng" (Chi tiết cứ điểm), "bản đồ" hoặc None."""
    if bot.see(screen, "td_flags"):
        return "bảng"
    if bot.see(screen, "td_rest", {"region": [440, 230, 800, 280]}):
        return "hồi phục"
    if map_label(bot, screen, MAP_NEAR):
        return "cờ"
    if map_label(bot, screen, MAP_FAR):
        return "đường"
    if bot.see(screen, "td_page", {"region": [60, 10, 190, 46]}):
        return "bản đồ"
    return None


def enter(bot):
    bot._step({"do": "tap_xy", "at": [1219, 490], "require": "home_anchor", "after": 3, "fixed": True, "expect": "kv_list"})
    bot._step({"do": "tap", "image": "td_card", "after": 3, "fixed": True, **NO_POPUP})
    for _ in range(8):
        if bot.wait_for("td_page", {"timeout": 6, **NO_POPUP}):
            return
        screen = bot.shot()
        if bot.tpl.is_dimmed(screen, "td_page"):  # màn chào "Ngày Tự Do mở" phủ lên bản đồ
            bot.log("  Đóng màn chào Ngày Tự Do")
            bot.tap(*HEADER)
        else:
            card = bot.see(screen, "td_card")
            if card:  # cú bấm đầu bị mất vì lag
                bot.tap(*card.center)
    raise FlowError("không mở được bản đồ Ngày Tự Do")


def cross_open(bot, step):
    """Bản đồ đã là của vòng liên server chưa. Chờ tới giờ khai trận "start" mà chưa đổi thì Hội không được dự."""
    while True:
        checkpoint(bot)
        if bot.see(bot.shot(), "td_ls_title", {"region": TITLE}):
            return True
        if closed_for_today(step["start"], datetime.now(VN)):
            return False
        bot.sleep(5)


def run(bot, step, flow_open=None):
    """Ở lại tới giờ đóng cửa. 'close' là giờ kết thúc, vd. "20:20"."""
    over = flow_open or (lambda: closed_for_today(step["close"], datetime.now(VN)))
    enter(bot)
    if "start" in step and not cross_open(bot, step):
        bot.log("  Không có vòng liên server: chỉ Top 2 Hội tuần này được tham gia, bỏ qua.")
        return
    if not stay(bot, step, over):
        bot.log("  Hết giờ Ngày Tự Do, thưởng cống hiến gửi qua thư.")


def stay(bot, step, over):
    """Trả về True khi rời đi vì đã đủ "goal" điểm (0 là ở tới hết giờ)."""
    reader, last = Reader(), None
    place, flag, fight = step["place"], step["flag"], step["fight"]
    never = -1000
    rally = Rally() if step["rally"] else None
    entered = walked = fought = never
    lost, tries, seen_flag = None, 0, False
    fresh = "start" not in step  # vòng liên server lúc đầu còn hiện điểm của vòng 19:55, phải thấy điểm thấp rồi mới tin
    while not over():
        checkpoint(bot)
        screen = bot.shot()
        now = time.monotonic()
        score = points(reader, screen) if step["goal"] else None
        if score is not None:
            if last is not None and score < step["goal"] and abs(score - last) <= JUMP:
                fresh = True
            if fresh and last is not None and score >= step["goal"] and 0 <= score - last <= JUMP:
                bot.log(f"  Đã được {score} điểm, đủ mức {step['goal']} nên rời Ngày Tự Do. Thưởng gửi qua thư.")
                return True
            last = score
        at = where(bot, screen)
        if at is None:  # đang hồi phục, chuyển cảnh, hoặc chữ chạy che mất nhãn
            # Danh hiệu của người đứng cạnh có thể che nhãn "Bản đồ" rất lâu; còn thấy điểm thì vẫn ở trong quảng trường.
            lost = None if points(reader, screen) is not None else lost or now
            if lost is None:
                bot.sleep(1)
                continue
            if now - lost > 60:
                if over():
                    break
                raise FlowError("không còn ở trong Ngày Tự Do")
            bot.sleep(1)
            continue
        lost = None
        if at == "hồi phục":
            walked = never
            bot.sleep(1)
            continue
        led = rally.look(bot, screen, at, now) if rally and at != "bảng" else None
        if isinstance(led, tuple):
            bot.tap(*led)
            bot.sleep(2)
            continue
        if not rally and at != "bảng" and bot.see(screen, "td_outer", {"region": [60, 6, 190, 48]}):
            bot.log("  Đang ở Quảng Trường Ngoại Vi, quay ra bản đồ")
            bot.tap(32, 33)
            bot.sleep(3)
            continue
        if led and at != "cờ":  # đang trên đường tới điểm tập kết
            bot.sleep(1.5)
            continue
        if at == "bản đồ":
            if now - entered >= 8:
                tries += 1
                if tries == 1 or tries % 10 == 0:
                    bot.log(f"  Vào Quảng Trường {place}" if tries == 1 else
                            f"  Chưa vào được Quảng Trường {place}: có thể Hội chưa mở đường, thử lại")
                entered, walked = now, never
                bot.tap(*PLACES[place])
        elif at == "bảng":
            tries = 0
            if bot.see(screen, "td_go", {"region": GO}):
                bot.tap(*FLAGS[flag])
                walked = now
        elif at == "đường":
            tries = 0
            if now - walked >= WALK:
                bot.tap(60, 160)
        else:
            if not seen_flag:
                bot.log(f"  Đã tới {flag}")
                seen_flag = True
            walked = never  # hết Thể Lực bị đưa về điểm xuất phát thì đi lại ngay
            enemy = weakest(bot, screen) if fight and now - fought >= FIGHT_GAP else None
            if enemy:
                bot.tap(*enemy)
                fought = now
        bot.sleep(1.5)
    return False
