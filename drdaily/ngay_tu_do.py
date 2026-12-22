"""Ngày Tự Do trong Lối Chơi Hạn Giờ: vào quảng trường đã chọn, đứng ở cờ để nhận cống hiến, hết Thể Lực thì quay lại."""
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
POINTS = [1048, 95, 1094, 116]    # số sau chữ "Điểm:", chữ sáng trên nền tối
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


class Rally:
    """Đi theo điểm tập kết Hội. Nhớ tên điểm để biết khi Hội dời đi nơi khác."""

    def __init__(self):
        self.label, self.arrived, self.tries, self.last = None, False, 0, -1000

    def look(self, bot, screen, at, now):
        """Nút cần bấm, True khi đang lo phần tập kết (chưa cần bấm), hoặc None khi không có điểm để theo."""
        here = bot.see(screen, "kv_here", {"region": RALLY})
        button = bot.see(screen, "kv_rally", {"region": RALLY}) if not here else None
        if not here and not (button and bot.see(screen, "kv_flag", {"region": RALLY})):
            return None  # Hội chưa đặt điểm
        x1, y1, x2, y2 = LABEL
        label = screen[y1:y2, x1:x2].min(axis=2) > 170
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


def where(bot, screen):
    """"hồi phục" (hết Thể Lực, chưa bấm được gì), "cờ", "đường" (trong quảng trường nhưng chưa tới cờ), "bảng" (Chi tiết cứ điểm), "bản đồ" hoặc None."""
    if bot.see(screen, "td_flags"):
        return "bảng"
    if bot.see(screen, "td_rest", {"region": [440, 230, 800, 280]}):
        return "hồi phục"
    if bot.see(screen, "td_map", {"region": MAP_NEAR}):
        return "cờ"
    if bot.see(screen, "td_map", {"region": MAP_FAR}):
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


def run(bot, step, flow_open=None):
    """Ở lại tới giờ đóng cửa. 'close' là giờ kết thúc, vd. "20:20"."""
    over = flow_open or (lambda: closed_for_today(step["close"], datetime.now(VN)))
    enter(bot)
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
    while not over():
        checkpoint(bot)
        screen = bot.shot()
        now = time.monotonic()
        score = points(reader, screen) if step["goal"] else None
        if score is not None:
            if last is not None and score >= step["goal"] and 0 <= score - last <= JUMP:
                bot.log(f"  Đã được {score} điểm, đủ mức {step['goal']} nên rời Ngày Tự Do. Thưởng gửi qua thư.")
                return True
            last = score
        at = where(bot, screen)
        if at is None:  # đang hồi phục, chuyển cảnh, hoặc chữ chạy che mất nhãn
            lost = lost or now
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
