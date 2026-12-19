"""Vực Sâu Odin: các bước trước khi bấm K.Chiến.

Đầu tuần game đưa về Tầng 1, phải kéo cơ quan, khiêu chiến nhanh rồi chọn chiến lợi phẩm.
Qua được một tầng cũng phải chọn chiến lợi phẩm, chạm ra ngoài không đóng được.
"""
import time

from .bot import BLANK, FlowError

READY = ["odin_fight", "odin_retry"]
READY_AT = [1020, 630, 1250, 700]  # nút "Khiêu chiến lại" rộng hơn K.Chiến, bắt đầu từ x=1033
START = ["odin_lever", "odin_quick", "odin_pick"]


def prepare(bot, timeout=120):
    """Đóng các bảng và làm các bước đầu tuần tới khi có nút K.Chiến. Chiến lợi phẩm do Chọn nhanh lấy theo ưu tiên đặt sẵn trong game."""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        screen = bot.shot()
        if bot.see(screen, READY, {"threshold": 0.8, "region": READY_AT}):
            return
        box = bot.see(screen, "odin_pick_box")
        button = None if box else bot.see(screen, START)
        if bot.see(screen, "popup_blank_reward"):
            bot.tap(*BLANK)
        elif box:
            bot.log("  Chọn nhanh chiến lợi phẩm theo ưu tiên đã đặt trong game")
            bot.tap(758, 437)  # "Xác nhận"
        elif button:
            bot.tap(*button.center)
        else:
            bot.dismiss_popup(screen)
        bot.sleep(2)
    raise FlowError("không quay lại được màn khiêu chiến của Vực Sâu Odin")
