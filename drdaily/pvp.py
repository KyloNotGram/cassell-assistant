"""Hoạt động PvP trong H.Luyện Đấu Trường."""
import time

from . import battles
from .bot import BLANK, HOME, FlowError, checkpoint, in_season_final, report
from .reader import Reader

NO_POPUP = {"popups": False}  # hộp đội hình cũng có nút X, đừng để bị đóng như popup
REST = ["tb_rest", "tb_likes"]  # tiêu đề "GĐ Đình Chiến" hay bị logo tròn nổi của game đè lên, nên xem cả dòng "Số lần Like khả dụng"
LIKES = {"Trên": (751, 332), "Giữa": (751, 617), "Trái": (397, 617), "Phải": (1137, 617)}


def enter(bot, card, page):
    """Mở H.Luyện Đấu Trường, kéo tới cuối rồi chọn thẻ theo tên."""
    bot._step({"do": "tap_xy", "at": [1225, 235], "require": HOME, "after": 3, "fixed": True, "expect": "arena_page"})
    for _ in range(3):
        bot._step({"do": "swipe", "from": [1100, 400], "to": [300, 400], "ms": 800, "require": "arena_page",
                   "after": 1.5, "fixed": True})
        if bot.wait_for(card, {"timeout": 3}):
            bot._step({"do": "tap", "image": card, "after": 3, "expect": page})
            return
    raise FlowError(f"không thấy thẻ '{card}' trong H.Luyện Đấu Trường")


# ---- Tranh Bá Đỉnh Cao ----------------------------------------------------
def can_like(screen, at):
    """Nút like còn xanh lá; đã like thì xám."""
    x, y = at
    _, g, r = screen[y - 8:y + 8, x - 40:x - 30].reshape(-1, 3).mean(axis=0)
    return g > 130 and g - r > 80


def like(bot, who):
    enter(bot, "arena_tranh_ba", "tb_page")
    if not bot.wait_for(REST, {"timeout": 5}):
        bot.log("  Không phải GĐ Đình Chiến, không có gì để like.")
        return
    count = 0
    for name in who:
        at = LIKES[name]
        if not bot.wait_for(REST):
            raise FlowError("không còn ở màn Tranh Bá Đỉnh Cao")
        if not can_like(bot.shot(), at):
            bot.log(f"  {name}: đã like rồi.")
            continue
        bot.tap(*at)
        bot.sleep(2)
        if not bot.wait_for(REST):  # đóng bảng quà nếu có
            raise FlowError("không còn ở màn Tranh Bá Đỉnh Cao")
        if can_like(bot.shot(), at):
            bot.log("  Bấm like mà nút không đổi: đã hết lượt like hôm nay.")
            break
        count += 1
        bot.log(f"  Đã like: {name}")
    bot.log(f"  Like {count} người.")


# ---- nhận thưởng ----------------------------------------------------------
def claim(bot, button, page):
    """Mở cửa sổ Thưởng, bấm mọi nút "Nhận" ở tab đang mở và ở các tab có chấm đỏ."""
    bot._step({"do": "tap_xy", "at": list(button), "require": page, "after": 2, "fixed": True})
    if not bot.wait_for("popup_tap_x2", {"timeout": 12, **NO_POPUP}):
        raise FlowError("không mở được cửa sổ Thưởng")
    count, tries = 0, {}
    for _ in range(80):
        screen = bot.shot()
        if bot.see(screen, "popup_blank_reward"):
            bot.tap(*BLANK)
            bot.sleep(1.5)
            continue
        button = bot.see(screen, "rw_claim", {"region": [1010, 130, 1105, 610]})
        if button:
            bot.tap(*button.center)
            count += 1
            bot.sleep(1.5)
            continue
        # Chấm đỏ nằm ở góc trên bên phải tên tab. Lần đầu mở tab, các lần sau cuộn danh sách của tab đó.
        dots = [m.center[1] for m in bot.tpl.find_all(screen, "rw_dot", region=[255, 100, 285, 330])]
        y = next((y for y in dots if tries.get(y // 20, 0) < 5), None)
        if y is None:
            break
        tries[y // 20] = tries.get(y // 20, 0) + 1
        if tries[y // 20] == 1:
            bot.tap(203, y + 14)
        else:
            bot.dev.swipe(720, 500, 720, 250, 700)
        bot.sleep(1.5)
    bot.log(f"  Đã nhận {count} phần thưởng")
    x = bot.wait_for("popup_tap_x2", {"timeout": 5, **NO_POPUP})
    if x:
        bot.tap(*x.center)
        bot.sleep(1.5)


# ---- Đối Kháng Vô Song ----------------------------------------------------
MAX_TICKET_FIGHTS = 9            # 14 lượt mỗi ngày, trong đó 5 lượt miễn phí
BUTTONS = [340, 525, 1200, 575]
BOX_BUTTON = [780, 570, 1010, 615]


def fighters(bot, reader, image):
    """[(lực chiến, nút)] của 3 đối thủ, hoặc None nếu nút không phải loại 'image'."""
    for _ in range(6):
        screen = bot.shot()
        if not bot.see(screen, "dk_refresh"):
            if not bot.wait_for("dk_refresh", {"timeout": 20}):
                raise FlowError("không thấy danh sách đối thủ")
            continue
        buttons = bot.tpl.find_all(screen, image, region=BUTTONS)
        if not buttons:
            return None
        powers = []
        for m, x in zip(sorted(buttons, key=lambda m: m.x), (464, 773, 1078)):  # x: giữa thẻ
            powers.append((reader.power(screen, [x - 95, 418, x + 95, 446]), m.center))
        if len(buttons) == 3 and all(p for p, _ in powers):
            return powers
        bot.sleep(1)
    raise FlowError("không đọc được lực chiến của cả 3 đối thủ, không đánh")


def tickets(bot, reader):
    for _ in range(6):
        if bot.wait_for("dk_refresh", {"timeout": 20}):
            text = reader.text(bot.shot(), [775, 18, 830, 42])
            if text and text.isdigit():
                return int(text)
        bot.sleep(1)
    raise FlowError("không đọc được số vé, không dùng vé")


SKIP_BOX = (668, 604)  # góc phải dưới của ô "Bỏ qua trận đấu": lì xì nổi của game hay che góc trái


def skips(screen):
    """Ô "Bỏ qua trận đấu" đã tick thì nền cam. Chỉ xem góc mà lì xì nổi không che."""
    b, _, r = screen[601:608, 664:672].reshape(-1, 3).mean(axis=0)
    return r - b > 100


def fight(bot, at, box_image):
    """Đánh một trận. Nút trong hộp phải đúng loại (miễn phí hoặc dùng vé) như đã định."""
    bot.tap(*at)
    start = bot.wait_for(box_image, {"timeout": 8, "region": BOX_BUTTON, **NO_POPUP})
    if not start:
        raise FlowError("không mở được hộp khiêu chiến")
    bot.sleep(0.5)
    if not skips(bot.shot()):
        bot.tap(*SKIP_BOX)
        bot.sleep(0.8)
    bot.tap(*start.center)
    bot.sleep(3)
    if not bot.wait_for("popup_blank_reward", {"timeout": 90, **NO_POPUP}):
        raise FlowError("đánh xong mà không thấy bảng thưởng")
    if not bot.wait_for("dk_refresh", {"timeout": 30}):  # đóng bảng thưởng và bảng kết quả
        raise FlowError("không quay lại được danh sách đối thủ")


def duel(bot, keep, final_keep, reader=None):
    """Đánh hết lượt miễn phí, rồi dùng vé tới khi còn 'keep' vé ('final_keep' trong những phút cuối mùa)."""
    reader = reader or Reader()
    enter(bot, "arena_doi_khang", "dk_page")
    bot._step({"do": "tap", "image": ["dk_enter", "dk_ticket_enter"], "after": 2, "expect": "dk_refresh"})
    fought = 0
    for _ in range(5):
        checkpoint(bot)
        report(bot, fought)
        found = fighters(bot, reader, "dk_free")
        if not found:
            break
        bot.log(f"  Miễn phí, đánh người yếu nhất: {min(found)[0]} vạn")
        fight(bot, min(found)[1], "dk_confirm")
        fought += 1
    bot.progress.setdefault("tickets", 0)
    while bot.progress["tickets"] < MAX_TICKET_FIGHTS:
        checkpoint(bot)
        report(bot, fought + bot.progress["tickets"])
        have = tickets(bot, reader)
        # Xét lại trước mỗi trận: qua giờ reset là mùa mới, lại phải để dành vé.
        target = final_keep if in_season_final() else keep
        if have <= target:
            bot.log(f"  Còn {have} vé, giữ lại {target} vé.")
            break
        found = fighters(bot, reader, "dk_ticket")
        if not found:
            bot.log("  Không còn lượt khiêu chiến.")
            break
        bot.log(f"  Dùng 1 trong {have} vé, đánh người yếu nhất: {min(found)[0]} vạn")
        bot.progress["tickets"] += 1
        fight(bot, min(found)[1], "dk_ticket_box")
        left = tickets(bot, reader)
        if left != have - 1:
            raise FlowError(f"đánh 1 trận mà số vé đổi từ {have} thành {left}, dừng để bạn xem")
    claim(bot, (348, 658), "dk_refresh")


# ---- Sóng Gió Học Viện ----------------------------------------------------
def match(bot):
    """Đánh một trận: ghép, bấm bỏ qua trận, đóng bảng kết quả, thắng thì lật thẻ giữa. Trả về True nếu thắng."""
    bot._step({"do": "tap", "image": "sg_start", "after": 3, "fixed": True})
    end = time.monotonic() + 360
    finished = won = False
    while time.monotonic() < end:
        screen = bot.shot()
        if bot.see(screen, "popup_blank_rank_up"):  # màn Tăng Bậc phủ lên, nút phía sau chưa bấm được
            bot.tap(*BLANK)
            bot.sleep(1.5)
        elif bot.see(screen, "sg_cards"):
            finished = won = True  # chỉ người thắng mới được lật thẻ
            flip_card(bot)
        elif bot.see(screen, "sg_result"):
            finished = True
            bot.tap(*BLANK)
        elif bot.see(screen, "sg_start"):
            if finished:
                return won
            bot.tap(1060, 655)  # cú bấm đầu bị mất vì lag
        elif skip := bot.see(screen, "battle_skip", {"threshold": 0.75}):
            bot.tap(*skip.center)
        elif finished:  # chỉ đóng popup lạ khi trận đã xong, để không hủy trận đang đánh
            bot.dismiss_popup(screen)
        bot.sleep(2)
    raise FlowError("trận Sóng Gió Học Viện kéo dài quá 6 phút")


def flip_card(bot):
    """Lật thẻ giữa rồi đóng bảng thẻ."""
    bot.tap(640, 380)
    bot.sleep(2.5)
    bot.tap(*BLANK)


def academy(bot, count):
    enter(bot, "arena_song_gio", "sg_hall")
    bot._step({"do": "tap_xy", "at": [1150, 432], "require": "sg_hall", "after": 3, "expect": ["sg_start", "sg_cards"]})
    if bot.see(bot.shot(), "sg_cards"):  # trận trước bị ngắt khi chưa lật thẻ
        flip_card(bot)
        bot.sleep(2)
    bot.progress.setdefault("matches", 0)
    while bot.progress["matches"] < count:
        checkpoint(bot)
        report(bot, bot.progress["matches"], count)
        won = match(bot)
        bot.progress["matches"] += 1
        battles.note(bot, f"Trận {bot.progress['matches']}: {'thắng' if won else 'thua'}")
        bot.log(f"  Xong trận {bot.progress['matches']}/{count}")
    claim(bot, (448, 658), "sg_start")


def run(bot, step):
    if step["mode"] == "like":
        like(bot, step["who"])
    elif step["mode"] == "academy":
        academy(bot, step["count"])
    else:
        duel(bot, step["keep"], step["final_keep"])
