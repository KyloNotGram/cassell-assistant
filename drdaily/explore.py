"""Thám Hiểm (cốt truyện khó, Cao Tốc Tuần Hoàn) và dùng hết Thể Lực ở ải thường cao nhất."""
import time

import cv2
import numpy as np

from . import battles
from .bot import HOME, FlowError, Stopped, checkpoint, report
from .reader import Reader

KEEP = {"popups": False}  # các hộp ở đây đều có nút X, đừng để bị đóng như popup
BANNER = {"threshold": 0.8, "region": [600, 10, 820, 200]}  # nút "Hủy" của thanh "Đang tự động khiêu chiến"
STAMINA = [1160, 23, 1236, 43]
STAMINA_HIGH = [1160, 18, 1236, 38]  # màn Diễn Tập đặt thanh tài nguyên cao hơn 4 điểm ảnh
COST = 5
WIN = "gw_win"
# Trận đã kết thúc và game đang chờ: bảng kết quả, màn chuẩn bị, hoặc một hộp có nút X (vd. hết Thể Lực).
ENDED = ["popup_blank_battle_end", "popup_blank_battle_end2", "hw_team", "hw_page", "st_auto", "st_place", "popup_tap_x"]
HARD, EASY = (1200, 208), (1140, 222)  # nền của hai nút Khó và Dễ: nút đang chọn thì sáng


# ---- ô tick ---------------------------------------------------------------
def ticked(screen, at):
    """True/False; None khi ô đang chớp sáng nên chưa biết."""
    x, y = at
    color = screen[y - 12:y + 12, x - 12:x + 12].reshape(-1, 3).mean(axis=0)
    if color.min() > 235:
        return None
    return bool(color[2] - color[0] > 60)


def set_tick(bot, page, at, want):
    """Đưa ô tick về đúng trạng thái, phải thấy đúng hai lần liền mới tin."""
    sure = taps = 0
    for _ in range(20):
        screen = bot.shot()
        if not bot.see(screen, page):
            raise FlowError(f"không còn thấy '{page}' khi đổi ô tick")
        now = ticked(screen, at)
        if now is want:
            sure += 1
            if sure == 2:
                return
        else:
            sure = 0
            if now is not None:
                if taps == 3:
                    break
                bot.tap(*at)
                taps += 1
                bot.sleep(1)
        bot.sleep(0.5)
    raise FlowError("không đổi được ô tick")


# ---- theo dõi tự động khiêu chiến ------------------------------------------
def watch(bot, minutes, clock=time.monotonic):
    """Chờ game tự đánh tới khi nó dừng. Hết giờ thì bấm Hủy, game đánh nốt trận đang dở."""
    if not bot.wait_for("ex_cancel", {"timeout": 25, **BANNER, **KEEP}):
        raise FlowError("đã bấm mà game không bắt đầu tự động khiêu chiến")
    start = seen = clock()
    wins, was_win, told = 0, False, False
    after = getattr(getattr(bot, "stop", None), "after", None)
    report(bot, 0)
    while True:
        screen, now = bot.shot(), clock()
        win = bool(bot.see(screen, WIN))
        if win and not was_win:
            wins += 1
            report(bot, wins)
        was_win = win
        cancel = bot.see(screen, "ex_cancel", BANNER)
        if cancel:
            seen = now
            asked = after is not None and after.is_set()
            if asked or minutes and now - start > minutes * 60:
                if not told:
                    bot.log("  Dừng sau trận này." if asked else f"  Hết {minutes} phút, dừng sau trận này.")
                    told = True
                bot.tap(*cancel.center)
        elif now - seen > 8 and bot.see(screen, ENDED):
            bot.log(f"  Đã dừng{'' if told else ' vì thua hoặc không đánh tiếp được'}. Thắng khoảng {wins} trận.")
            battles.note(bot, f"Thắng {wins} trận")
            checkpoint(bot)  # người dùng bảo dừng thì mục này chưa xong, lần sau đánh tiếp
            return wins
        elif now - seen > 300:
            raise FlowError("tự động khiêu chiến đã dừng ở màn hình lạ")
        bot.sleep(1)


# ---- Cao Tốc Tuần Hoàn ------------------------------------------------------
def highway(bot, minutes):
    bot._step({"do": "tap_xy", "at": [1025, 425], "require": HOME, "after": 4, "fixed": True,
               "expect": "nibel_cao_toc", "expect_threshold": 0.7})
    bot._step({"do": "tap", "image": "nibel_cao_toc", "threshold": 0.7, "after": 4, "expect": "hw_page"})
    bot._step({"do": "tap_xy", "at": [640, 575], "require": "hw_page", "after": 5, "fixed": True, "expect": "hw_team"})
    for at in ((712, 525), (712, 565)):  # Tự động khiêu chiến; Thử lại 10 lần sau khi thất bại
        set_tick(bot, "hw_team", at, True)
    bot.tap(640, 435)
    watch(bot, minutes)


# ---- cốt truyện -------------------------------------------------------------
def bright(screen, at):
    x, y = at
    return float(screen[y - 4:y + 4, x - 4:x + 4].max(axis=2).mean())


def open_map(bot, hard):
    """Mở bản đồ Cốt Truyện Chính ở đúng độ khó."""
    bot._step({"do": "tap_xy", "at": [1008, 226], "require": HOME, "after": 4, "fixed": True, "expect": "st_place"})
    want, other = (HARD, EASY) if hard else (EASY, HARD)
    for _ in range(3):
        if not bot.wait_for("st_place"):
            break
        screen = bot.shot()
        if bright(screen, want) > bright(screen, other) + 40:
            return
        bot.tap(*((1230, 190) if hard else (1110, 245)))
        bot.sleep(3)
    raise FlowError(f"không chuyển được sang độ khó {'Khó' if hard else 'Dễ'}")


def stamina(bot, reader, page):
    """Thể Lực ở màn ải. Hai ảnh liền phải ra cùng số; không chắc thì báo lỗi chứ không đoán."""
    previous = None
    for _ in range(12):
        screen = bot.shot()
        if bot.see(screen, page):
            text = reader.text(screen, STAMINA) or reader.text(screen, STAMINA_HIGH) or ""
            now = text.split("/")[0] if text.count("/") == 1 else ""
            if now.isdecimal() and now == previous:
                return int(now)
            previous = now
        else:
            previous = None
            bot.dismiss_popup(screen)
        bot.sleep(0.5)
    raise FlowError("không đọc được Thể Lực")


def story(bot, minutes, chests=False, reader=None):
    """Đánh tiếp cốt truyện khó. chests: cho game tự dùng Rương Tiếp Tế Thể Lực đang có khi thiếu Thể Lực."""
    open_map(bot, hard=True)
    if not bot.wait_for("st_map", {"timeout": 5, "region": [1070, 620, 1270, 700]}):
        bot.log("  Không có nút Thám Hiểm: đã qua hết ải khó.")
        return
    bot._step({"do": "tap_xy", "at": [1166, 660], "require": "st_map", "after": 4, "fixed": True, "expect": "st_auto"})
    if not bot.wait_for("st_hard"):
        raise FlowError("đây không phải ải khó")
    have = stamina(bot, reader or Reader(), "st_auto")
    if have < COST and not chests:
        bot.log(f"  Còn {have} Thể Lực, không đủ đánh một trận.")
        return
    bot._step({"do": "tap_xy", "at": [850, 668], "require": "st_auto", "after": 2, "fixed": True})
    if not bot.wait_for("st_box", KEEP):
        raise FlowError("không mở được hộp Tự động khiêu chiến")
    set_tick(bot, "st_box", (445, 380), True)   # bỏ qua cốt truyện
    set_tick(bot, "st_box", (445, 416), chests)  # game tự dùng rương khi thiếu Thể Lực
    if chests:
        bot.log("  Sẽ dùng rương Thể Lực khi thiếu.")
    bot.tap(640, 493)
    if have < COST and not bot.wait_for("ex_cancel", {"timeout": 25, **BANNER, **KEEP}):
        bot.log(f"  Còn {have} Thể Lực mà game không bắt đầu đánh, có thể đã hết rương.")
        return
    watch(bot, minutes)


# ---- dùng hết Thể Lực ---------------------------------------------------------
def selected_chapter(screen):
    """Giữa thẻ chương đang có khung cam trên bản đồ, hoặc None."""
    area = screen[70:620, 0:950].astype(int)
    b, g, r = area[..., 0], area[..., 1], area[..., 2]
    mask = ((r > 200) & (g > 80) & (g < 170) & (b < 90)).astype(np.uint8)
    _, _, stats, _ = cv2.connectedComponentsWithStats(cv2.dilate(mask, np.ones((3, 3), np.uint8)))
    found = [(x + w // 2, y + 70 + h // 2) for x, y, w, h, _ in stats[1:].tolist() if 170 <= w <= 205 and 46 <= h <= 70]
    return found[0] if len(found) == 1 else None


def open_top_stage(bot):
    """Mở ải thường cao nhất đã qua (có nút Càn Quét)."""
    open_map(bot, hard=False)
    if bot.wait_for("st_map", {"timeout": 3, "region": [1070, 620, 1270, 700]}):
        bot._step({"do": "tap_xy", "at": [1166, 660], "require": "st_map", "after": 4, "fixed": True, "expect": "st_normal"})
        if not bot.wait_for("btn_sweep", {"timeout": 3}):  # ải đang dở chưa càn quét được: lùi về ải ngay trước
            bot._step({"do": "tap_xy", "at": [190, 247], "require": "st_normal", "after": 3, "fixed": True})
    else:  # đã qua hết: mở chương cuối, game tự chọn ải cuối
        at = selected_chapter(bot.shot())
        if at is None:
            raise FlowError("không thấy chương đang chọn trên bản đồ")
        bot.tap(*at)
        bot.sleep(4)
    if not bot.wait_for("st_normal") or not bot.wait_for("btn_sweep"):
        raise FlowError("không mở được ải thường có Càn Quét")


def spend(bot, reader=None):
    """Càn quét tới khi còn dưới 5 Thể Lực. Chỉ bấm khi đọc thấy đủ, nên game không có dịp hỏi dùng rương."""
    reader = reader or Reader()
    open_top_stage(bot)
    have = first = stamina(bot, reader, "btn_sweep")
    while have >= COST:
        button, cost = ("sweep_x10", 10 * COST) if have >= 10 * COST else ("sweep_x1", COST)
        bot._step({"do": "tap", "image": "btn_sweep", "after": 1.5, "fixed": True})
        bot._step({"do": "tap", "image": button, "after": 1.5, "fixed": True, **KEEP})
        if not bot.wait_for("sw_result", {"timeout": 20, **KEEP}):
            raise FlowError("bấm càn quét mà không thấy kết quả")
        bot.tap(779, 558)  # Xác nhận
        bot.sleep(1)
        now = stamina(bot, reader, "btn_sweep")
        if not have - cost <= now <= have - cost + 2:  # +2: Thể Lực tự hồi trong lúc chờ
            raise FlowError(f"Thể Lực đổi từ {have} thành {now}, khác dự tính; dừng cho chắc")
        have = now
    bot.log(f"  Thể Lực {first} → {have}.")


# ---- càn quét cho nhiệm vụ ngày ------------------------------------------------
CHEST = 50  # Thể Lực trong một Rương Tiếp Tế Thể Lực
# Hộp hiện ra khi thiếu Thể Lực có hai nút: "Mua" bên trái tốn Kim Cương, không bao giờ chạm; "Dùng" bên phải.
CHEST_BOX = {"region": [505, 255, 760, 295]}    # tên rương ở hộp thứ nhất
CHEST_COUNT = {"region": [505, 210, 765, 250]}  # tên rương ở hộp chọn số lượng, game đặt sẵn là 1
CHEST_USE = {"region": [722, 435, 882, 495]}    # nút "Dùng" của cả hai hộp


def open_chest(bot, reader, page, have):
    """Đang ở hộp thiếu Thể Lực: dùng đúng 1 rương rồi trả về Thể Lực mới."""
    for where in (CHEST_BOX, CHEST_COUNT):
        name = bot.wait_for("tl_name", {"timeout": 6, **where, **KEEP})
        use = name and bot.wait_for("tl_use", {"timeout": 3, **CHEST_USE, **KEEP})
        if not use:
            raise FlowError("không dùng được rương Thể Lực, có thể đã hết rương")
        bot.tap(*use.center)
        bot.sleep(1.5)
    now = stamina(bot, reader, page)
    if not have + CHEST <= now <= have + CHEST + 2:
        raise FlowError(f"dùng 1 rương mà Thể Lực đổi từ {have} thành {now}, dừng cho chắc")
    bot.log(f"  Dùng 1 rương Thể Lực: {have} → {now}.")
    return now


def sweep(bot, step, reader=None):
    """Càn quét tới khi tiêu đủ 'total' Thể Lực. Chỉ tính những gì Thể Lực thật sự giảm.

    'buttons': [[ảnh nút, Thể Lực của nút], ...] từ nút lớn tới nút nhỏ. Còn không đủ cho nút lớn thì game tự càn ít lần hơn.
    'open': nút mở hộp càn quét, nếu nút càn quét nằm trong một hộp.
    """
    reader = reader or Reader()
    page, total, look = step["page"], step["total"], {"region": step.get("region")}
    unit = min(cost for _, cost in step["buttons"])
    spent, chests = bot.progress.get("spent", 0), 0
    have = stamina(bot, reader, page)
    while spent < total:
        if have < unit and not step["chests"]:
            raise FlowError(f"hết Thể Lực (còn {have}), mới càn quét được {spent}/{total} Thể Lực; "
                            "bật 'Tự dùng rương Thể Lực' nếu muốn làm đủ")
        button = next(name for name, cost in step["buttons"] if cost <= max(unit, total - spent))
        if step.get("open"):
            bot._step({"do": "tap", "image": step["open"], "after": 1.5, "fixed": True})
        bot._step({"do": "tap", "image": button, "after": 1.5, "fixed": True, **look, **KEEP})
        end = time.monotonic() + 20
        while True:
            screen = bot.shot()
            done, short = bot.see(screen, "sw_result"), bot.see(screen, "tl_name", CHEST_BOX)
            if done or short:
                break
            if time.monotonic() > end:
                raise FlowError("bấm càn quét mà không thấy kết quả")
            bot.sleep(0.5)
        if short:
            if have >= unit:
                raise FlowError(f"còn {have} Thể Lực mà game báo thiếu, dừng cho chắc")
            if chests * CHEST >= total:
                raise FlowError("đã dùng đủ số rương dự tính mà vẫn thiếu Thể Lực, dừng cho chắc")
            have = open_chest(bot, reader, page, have)
            chests += 1
            if step.get("open"):  # hộp càn quét có thể vẫn mở phía sau
                bot.wait_for(step["open"])
            continue
        bot.tap(779, 558)  # Xác nhận
        bot.sleep(1)
        now = stamina(bot, reader, page)
        if now > have - unit + 2:  # +2: Thể Lực tự hồi trong lúc chờ
            raise FlowError(f"càn quét xong mà Thể Lực đổi từ {have} thành {now}, dừng cho chắc")
        spent += -(-(have - now) // unit) * unit
        bot.progress["spent"] = spent
        have = now
    bot.log(f"  Đã càn quét {spent} Thể Lực" + (f", dùng {chests} rương." if chests else "."))


def run(bot, step):
    if step["mode"] == "highway":
        highway(bot, step["minutes"])
    elif step["mode"] == "story":
        story(bot, step["minutes"], step.get("chests", False))
    else:
        spend(bot)
