"""Đấu Trường Bàn Tròn trong Lối Chơi Hạn Giờ: tick Ủy Thác cho mọi đội để Hội Trưởng/Hội Phó điều động."""
from .bot import HOME, FlowError

NO_POPUP = {"popups": False}  # hộp Ủy Thác cũng có nút X, đừng để bị đóng như popup
ROWS = [780, 200, 862, 530]   # cột chữ "Ủy Thác" cạnh các ô tick
BOX_DX = 64                   # từ giữa chữ tới giữa ô tick


def ticked(screen, at):
    """Ô đã tick có nền cam."""
    x, y = at
    b, _, r = screen[y - 12:y + 12, x - 13:x + 13].reshape(-1, 3).mean(axis=0)
    return r - b > 60


def teams(bot, screen):
    """Giữa ô tick của từng đội, từ trên xuống."""
    return [(m.center[0] + BOX_DX, m.center[1] - 1) for m in bot.tpl.find_all(screen, "rt_label", region=ROWS)]


def delegate(bot):
    """Tick các ô còn trống. Ô đã tick thì không chạm, vì chạm nữa là bỏ ủy thác."""
    found = teams(bot, bot.shot())
    if not found:
        raise FlowError("không thấy đội nào trong hộp Ủy Thác")
    for n, at in enumerate(found, 1):
        if ticked(bot.shot(), at):
            bot.log(f"  Đội {n}: đã ủy thác từ trước.")
            continue
        bot.tap(*at)
        bot.sleep(2)
        if not bot.wait_for("rt_box", {"timeout": 8, **NO_POPUP}) or not ticked(bot.shot(), at):
            raise FlowError(f"bấm Ủy Thác cho Đội {n} mà ô chưa được tick")
        bot.log(f"  Đội {n}: đã ủy thác.")


def run(bot, step):
    bot._step({"do": "tap_xy", "at": [1219, 490], "require": HOME, "after": 3, "fixed": True, "expect": "kv_list"})
    bot._step({"do": "tap", "image": "rt_card", "threshold": 0.8, "after": 4, "fixed": True, "expect": "rt_page"})
    for _ in range(3):  # bảng Tổng kết vòng trước hiện chậm và che mất cú bấm: đóng nó rồi bấm lại
        bot._step({"do": "tap", "image": "rt_button", "threshold": 0.8, "after": 2, "fixed": True})
        if bot.wait_for("rt_box", {"timeout": 8, **NO_POPUP}):
            break
    else:
        raise FlowError("không mở được hộp Ủy Thác")
    bot.sleep(1)
    delegate(bot)
