"""python -m drdaily            mở giao diện
python -m drdaily nen        mở giao diện nhưng ẩn ở khay hệ thống
python -m drdaily run         chạy các daily đang bật rồi thoát
python -m drdaily thu        tự kiểm tra bản này có mở được không (dùng khi cập nhật)
python -m drdaily check       cho biết đang thấy hình mẫu nào trên màn hình (không chạm gì)
"""
import sys
import traceback

from . import DATA, update


def main(argv):
    for stream in (sys.stdout, sys.stderr):
        if stream is not None:
            stream.reconfigure(encoding="utf-8")
    command = argv[0] if argv else "gui"
    if command == "thu":
        return update.self_test()
    if command in ("gui", "nen"):
        try:
            import ctypes
            from . import tray
            if not tray.claim(wait=60 if update.AFTER in argv else 0):  # bản cũ còn đang tắt
                if command == "gui" and not tray.show_other():
                    ctypes.windll.user32.MessageBoxW(0, "Ứng dụng đang mở nhưng không trả lời. Hãy tắt nó trong Task Manager rồi mở lại.",
                                                     "Cassell Assistant", 0x30)
                return 0
            # Không có mã riêng thì thanh tác vụ gộp vào pythonw và hiện biểu tượng Python.
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("CassellAssistant")
            from .gui import App
            app = App()
            app.start_tray(hidden=command == "nen")
            update.clean()
            if update.AFTER in argv:
                app.log(f"Đã cập nhật lên bản {update.VERSION}.")
                app.tray.notify(f"Đã cập nhật lên bản {update.VERSION}.")
            app.mainloop()
        except Exception:
            # Chạy bằng pythonw nên không có cửa sổ nào hiện lỗi.
            DATA.mkdir(parents=True, exist_ok=True)
            (DATA / "crash.log").write_text(traceback.format_exc(), encoding="utf-8")
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, "Ứng dụng gặp lỗi. Chi tiết trong data\\crash.log", "Cassell Assistant", 0x10)
            return 1
        return 0
    from . import config
    from .bot import Bot, load_flows, run_flows
    from .device import Device
    cfg = config.load()
    bot = Bot(Device(cfg["instance"]), **config.pace(cfg))
    if command == "check":
        print("Kết nối:", bot.dev.connect(), "| game đang mở:", bot.dev.game_running())
        screen = bot.shot()
        for name in bot.tpl.names():
            m = bot.see(screen, name)
            if m:
                print(f"  thấy {name} tại {m.center} ({m.score:.2f})")
        return 0
    if command == "run":
        bot.ensure_ready()
        flows = [f for f in load_flows() if config.is_enabled(cfg, f)]
        bot.auto_lixi = any(f["id"] == "li_xi_hoi" and config.is_enabled(cfg, f) for f in load_flows())
        result = run_flows(bot, flows, allow_spend=cfg["allow_spend"], options=cfg["options"])
        return 1 if "lỗi" in result.values() else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
