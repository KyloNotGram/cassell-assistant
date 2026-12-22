"""Đối Kháng Hội trong Lối Chơi Hạn Giờ: đánh người mạnh nhất bên địch mà vẫn yếu hơn mình, không có thì đánh người yếu nhất."""
from datetime import datetime

from . import battles
from .bot import BLANK, VN, FlowError, checkpoint, report
from .reader import Reader

NO_POPUP = {"popups": False}
# Nhà của địch, từ người mạnh tới người yếu: game xếp người vào nhà theo lực chiến.
HOUSES = {"Nội Điện": (810, 450), "Đại Sảnh": (1090, 300), "Hành Lang": (1110, 600)}
BACK = (32, 33)
TEAM = (1236, 268)
OWN_POWER = [336, 64, 450, 98]   # phần số trong dòng "Tổng LC.22910 vạn"
LEFT = [474, 108, 488, 133]      # số 3 đầu trong "Lượt khiêu chiến còn:3/3"
CARDS = [270, 190, 1120, 705]    # vùng có nút K.Chiến
LIST_TOP = 157                   # mép trên danh sách, chữ nằm cao hơn thì bị cắt
MAX_TURNS = 10
FLOW = "doi_khang_hoi"
END = ["popup_blank_battle_end", "popup_blank_battle_end2", "sg_result"]  # bảng kết quả có vài cỡ biểu tượng


def turns(bot, reader):
    """Số lượt khiêu chiến còn lại, đọc ở màn danh sách địch."""
    for _ in range(6):
        if bot.wait_for("gw_list", {"timeout": 20}):
            left = reader.dark_number(bot.shot(), LEFT)
            if left is not None:
                return left
        bot.sleep(1)
    raise FlowError("không đọc được số lượt khiêu chiến")


def read_own(reader, screen):
    """Lực chiến của mình. Nền có vệt sáng sau số (vd. "24740") thì đọc lại sau khi trừ nền."""
    return reader.light_power(screen, OWN_POWER, left=338) or reader.light_power(screen, OWN_POWER, left=338, flat=True)


def own_power(bot, reader):
    """Mở Dàn Trận để đọc lực chiến của mình rồi quay lại. Không đọc được thì không đánh."""
    bot._step({"do": "tap_xy", "at": list(TEAM), "require": "gw_list", "after": 3, "fixed": True, "expect": "gw_team"})
    power = None
    for _ in range(8):
        screen = bot.shot()
        if bot.see(screen, "gw_team"):
            read = read_own(reader, screen)
            if read and read == power:  # hai ảnh liền nhau phải đọc ra cùng một số
                break
            power = read
        bot.sleep(0.7)
    else:
        raise FlowError("không đọc được lực chiến của mình, không đánh")
    bot._step({"do": "tap_xy", "at": list(BACK), "require": "gw_team", "after": 2, "expect": "gw_list"})
    return power


def cards(bot, reader, screen):
    """[(lực chiến hoặc None, nút)] của những người còn sống, theo thứ tự trong danh sách."""
    out = []
    for m in bot.tpl.find_all(screen, "gw_fight", region=CARDS):
        x, y = m.center
        if y - 51 >= LIST_TOP:
            out.append((reader.light_power(screen, [x - 42, y - 51, x + 56, y - 30], middle=x + 6), (x, y)))
    return sorted(out, key=lambda c: (c[1][1] // 30, c[1][0]))


def page(bot, reader):
    """Như cards(), chụp lại vài lần khi có số đọc chưa chắc (hiệu ứng lấp lánh che chữ)."""
    found = []
    for _ in range(6):
        screen = bot.shot()
        if bot.see(screen, "gw_list"):
            found = cards(bot, reader, screen)
            powers = [p for p, _ in found]
            if found and None not in powers and powers == sorted(powers, reverse=True):
                return found
        bot.sleep(0.8)
    powers = [p for p, _ in found if p]
    if powers != sorted(powers, reverse=True):  # danh sách luôn xếp giảm dần, sai thứ tự là đọc nhầm
        raise FlowError("đọc lực chiến của địch không khớp thứ tự danh sách, không đánh")
    return found


def scroll(bot, down=True):
    """Vuốt ở khe giữa hai cột thẻ để không chạm nhầm nút K.Chiến."""
    ys = (600, 350) if down else (350, 600)
    bot._step({"do": "swipe", "from": [446, ys[0]], "to": [446, ys[1]], "ms": 900, "require": "gw_list",
               "after": 1.5, "fixed": True})


def target(bot, reader, mine):
    """(lực chiến, nút) của người mạnh nhất mà yếu hơn mình trong nhà đang mở, hoặc None."""
    previous = None
    for _ in range(15):
        found = page(bot, reader)
        pick = next(((p, at) for p, at in found if p and p < mine), None)
        if pick:
            return pick
        powers = [p for p, _ in found]
        if not found or powers == previous:
            return None
        previous = powers
        scroll(bot)
    return None


def weakest(bot, reader):
    """(lực chiến hoặc None, nút) của người còn sống đứng cuối danh sách, tức là yếu nhất. Nhà đã hết người thì None."""
    previous = page(bot, reader)
    if not previous:
        return None
    for _ in range(15):
        scroll(bot)
        found = page(bot, reader)
        if not found:  # đã qua hết người còn sống, phía dưới chỉ còn K.O: cuộn ngược lại
            scroll(bot, down=False)
            found = page(bot, reader)
            if not found:
                raise FlowError("không tìm lại được người yếu nhất trong danh sách")
            return found[-1]
        if found == previous:
            return found[-1]
        previous = found
    return previous[-1]


def fight(bot, at):
    """Bấm K.Chiến là vào trận ngay. Bỏ qua trận rồi đóng bảng kết quả. Trả về True nếu thắng, None nếu không rõ."""
    bot.tap(*at)
    skip = bot.wait_for("battle_skip", {"timeout": 40, "threshold": 0.75, **NO_POPUP})
    if not skip:
        raise FlowError("bấm K.Chiến mà không vào trận")
    bot.tap(*skip.center)
    bot.sleep(2)
    for _ in range(60):
        screen = bot.shot()
        if bot.see(screen, END):
            won = bool(bot.see(screen, "gw_win", {"threshold": 0.75}))
            bot.tap(*BLANK)
            bot.sleep(2)
            if not bot.wait_for("gw_list", {"timeout": 30}):
                raise FlowError("không quay lại được danh sách địch")
            return won
        if bot.see(screen, "gw_list"):  # bảng kết quả tự đóng
            return None
        again = bot.see(screen, "battle_skip", {"threshold": 0.75})
        if again:  # cú bấm đầu bị mất vì lag
            bot.tap(*again.center)
        bot.sleep(2)
    raise FlowError("trận Đối Kháng Hội kéo dài quá lâu")


def open_house(bot, house):
    bot._step({"do": "tap_xy", "at": list(HOUSES[house]), "require": "gw_map", "after": 2.5, "fixed": True, "expect": "gw_list"})


def to_map(bot):
    bot._step({"do": "tap_xy", "at": list(BACK), "require": "gw_list", "after": 2.5, "fixed": True, "expect": "gw_map"})


def play(bot, reader, house, pick, mine, note=""):
    """Đánh một trận, ghi nhật ký rồi về bản đồ."""
    before = turns(bot, reader)
    who = f"{pick[0]} vạn" if pick[0] else "không đọc được lực chiến"
    bot.log(f"  Đánh {note}{who} ở {house} (mình {mine} vạn)")
    result = "không rõ kết quả"
    try:
        won = fight(bot, pick[1])
        if won is not None:
            result = "thắng" if won else "thua"
    finally:
        battles.add(FLOW, f"{datetime.now(VN):%H:%M}  {house}: {note}{who}, {result}")
    bot.log(f"  Kết quả: {result}")
    if turns(bot, reader) >= before:
        raise FlowError("đánh xong mà số lượt không giảm, dừng để bạn xem")
    to_map(bot)


def attack(bot, reader, mine):
    """Đánh một trận. False khi bên địch không còn ai. Bắt đầu và kết thúc ở bản đồ."""
    for house in HOUSES:
        open_house(bot, house)
        pick = target(bot, reader, mine)
        if pick:
            play(bot, reader, house, pick, mine)
            return True
        to_map(bot)
    for house in reversed(HOUSES):  # ai cũng mạnh hơn mình: vẫn xả lượt, đánh người yếu nhất
        open_house(bot, house)
        pick = weakest(bot, reader)
        if pick:
            play(bot, reader, house, pick, mine, "người yếu nhất, ")
            return True
        to_map(bot)
    return False


def run(bot, step, reader=None):
    reader = reader or Reader()
    bot._step({"do": "tap_xy", "at": [1219, 490], "require": "home_anchor", "after": 3, "fixed": True, "expect": "kv_list"})
    bot._step({"do": "tap", "image": "gw_card", "after": 3, "fixed": True, "expect": "gw_map"})
    open_house(bot, "Nội Điện")
    left = turns(bot, reader)
    mine = own_power(bot, reader) if left else 0
    to_map(bot)
    total = min(left, MAX_TURNS)
    for n in range(total):
        checkpoint(bot)
        report(bot, n, total)
        if not attack(bot, reader, mine):
            bot.log(f"  Bên địch không còn ai để đánh.")
            return
    bot.log("  Đã hết lượt Đối Kháng Hội.")
