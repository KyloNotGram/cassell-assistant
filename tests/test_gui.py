"""Mở cửa sổ thật (ẩn), đi qua mọi tab và một lượt chạy giả: bắt lỗi giao diện mà các kiểm thử khác không thấy."""
import time

import pytest

from drdaily import config, gui, history, plan, theme


REPORT = gui.App.report_callback_exception


@pytest.fixture
def app(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "PATH", tmp_path / "config.json")
    config.PATH.write_text('{"enabled": {}}', encoding="utf-8")  # cài đặt bản cũ: các mục daily đang bật
    for name in ("PATH", "STATE", "RUN"):
        monkeypatch.setattr(history, name, tmp_path / f"{name}.json")
    monkeypatch.setattr(gui.schedule, "SEEN", tmp_path / "seen.json")
    monkeypatch.setattr(gui.player, "FOLDER", tmp_path / "player")
    monkeypatch.setattr(gui.App, "_peek_player", lambda self: None)
    monkeypatch.setattr(gui.State, "today", lambda self: {})
    for name in ("_check_timed", "_check_season"):
        monkeypatch.setattr(gui.App, name, lambda *a: None)
    for drawn in (theme.icon, theme.dot, theme.avatar, theme.banner):
        drawn.cache_clear()  # ảnh thuộc về cửa sổ của kiểm thử trước
    errors = []
    monkeypatch.setattr(gui.App, "report_callback_exception", lambda self, *a: errors.append(a), raising=False)
    a = gui.App()
    a.withdraw()
    yield a
    a.destroy()
    assert not errors


def until(app, test):
    end = time.time() + 15
    while not test():
        assert time.time() < end
        app.update()
        time.sleep(0.005)


def test_every_page_opens(app):
    for key in app.pages:
        app.show(key)
    for flow in app.flows:
        app.open_flow(flow)
    assert len(app.cards) == len(app.flows)
    app.search.insert(0, "the luc")
    app._search()
    assert app.results
    app._end_search()
    app.update()


def test_eva_takes_over_then_norma_returns(app, monkeypatch):
    def work(self, flows, cfg, force, skip, half):
        """Mục đánh trận tự báo tiến độ rồi chờ bị dừng; mục thường xong ngay."""
        done = True
        for f in (f for f in flows if f["id"] not in skip):
            self.events.put(("status", f["id"], "đang chạy"))
            if plan.is_combat(f) and not half:
                self.events.put(("report", 1, 5))
                self.control.wait(10)
                self.events.put(("status", f["id"], "đã dừng"))
                done = False
                break
            self.events.put(("status", f["id"], "xong"))
        self.events.put(("idle", done, {} if done else {"flow": f["id"], "repeat": 1}))

    monkeypatch.setattr(gui.App, "_work", work)
    app.run({"tiep_te", "cao_toc", "het_the_luc"}, anyway=True)
    until(app, lambda: app.fighting and app.battle)
    assert app.who_name.cget("text") == "EVA" and app.controls()["main"][1] == "Dừng"
    app.toggle_view()
    assert app.who_name.cget("text") == "Norma" and app.controls()["second"][1] == "Xem EVA"
    app.stop()
    until(app, lambda: not app.busy)
    assert app.controls()["main"][1] == "Chạy tiếp (1 mục)" and app.half == {"flow": "cao_toc", "repeat": 1}
    app.run(resume=True)
    until(app, lambda: not app.busy)
    assert not app.paused and app.controls()["main"][1] == "Chạy tất cả"
    assert history.load_run()["status"] == {"tiep_te": "xong", "cao_toc": "xong", "het_the_luc": "xong"}


def test_other_battles_stay_with_norma(app, monkeypatch):
    def work(self, flows, *a):
        self.events.put(("status", flows[0]["id"], "đang chạy"))
        self.control.wait(10)
        self.events.put(("idle", False, {}))

    monkeypatch.setattr(gui.App, "_work", work)
    app.run({"odin"}, anyway=True)
    until(app, lambda: app.running == "odin")
    assert not app.fighting and app.who_name.cget("text") == "Norma"
    assert app.controls()["second"][1] == "Dừng sau trận này"
    app.stop()
    until(app, lambda: not app.busy)


@pytest.mark.parametrize("while_busy", (False, True))
def test_give_up_drops_the_unfinished_run(app, monkeypatch, while_busy):
    def work(self, *a):
        self.control.wait(10)
        self.events.put(("idle", False, {}))

    monkeypatch.setattr(gui.App, "_work", work)
    app.run({"thu"}, anyway=True)
    if while_busy:
        app.give_up()
    else:
        app.stop()
    until(app, lambda: not app.busy)
    if not while_busy:
        assert app.paused and app.controls()["second"][1] == "Dừng hẳn"
        app.give_up()
    assert not app.paused and app.controls()["main"][1] == "Chạy tất cả"
    app.run({"thu"}, anyway=True)  # lượt sau vẫn dừng và chạy tiếp được như thường
    app.stop()
    until(app, lambda: not app.busy)
    assert app.paused


def test_touch_pauses_and_closing_the_popup_keeps_it_paused(app, monkeypatch):
    runs = []

    def work(self, *a):
        runs.append(1)
        if len(runs) == 1:
            self._on_touch()
            self.events.put(("idle", False, {}))
        else:
            self.events.put(("idle", True, {}))

    monkeypatch.setattr(gui.App, "_work", work)
    app.run({"thu"}, anyway=True)
    until(app, lambda: not app.busy and app.popup)
    assert app.paused and app.resume_btn.cget("state") == "normal"
    app._close_popup()
    assert app.paused and app.resting and app.controls()["main"][1] == "Chạy tiếp (1 mục)"
    monkeypatch.setattr(gui.schedule, "due", lambda *a: [])
    monkeypatch.setattr(gui.schedule, "times", lambda *a: [(0, "20:00")])
    monkeypatch.setattr(app, "run_all", lambda auto=None: runs.append(auto))
    app.due = ["ngay"]
    app._check_schedule(gui.datetime.now())
    assert runs == [1] and app.due == ["ngay"]  # lịch đợi, không chen vào lúc đang tạm dừng
    app.due = []
    app.run(resume=True)
    until(app, lambda: not app.busy)
    assert runs == [1, 1] and not app.paused and not app.resting


def test_log_page_returns_to_where_it_was_opened(app):
    for page in ("shop", "tong_quan"):
        app.show(page)
        app.show("nhat_ky")
        app.show("nhat_ky")
        app._leave_log()
        assert app.current == page
    app.pages["tong_quan"]._toggle_again()
    assert app.force.get()


def test_one_drawing_error_does_not_freeze_the_app(app, monkeypatch, tmp_path):
    monkeypatch.setattr(gui, "DATA", tmp_path)
    monkeypatch.setattr(gui.App, "report_callback_exception", REPORT)
    app.events.put(("status", "khong_co_muc_nay", "xong"))  # run_info chưa có nên dòng này gây lỗi
    app.log("sau lỗi")
    until(app, lambda: "sau lỗi" in app.logbox.get("1.0", "end"))
    assert (tmp_path / "crash.log").exists()


def test_bad_theme_falls_back(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "PATH", tmp_path / "c.json")
    config.save({"theme": "Hồng"})
    assert config.load()["theme"] == "Tự động"


def test_explore_shortcut_runs_whole_tab_even_unticked_or_done(app, monkeypatch):
    ran = []

    def work(self, flows, cfg, force, *a):
        assert force
        ran.extend(f["id"] for f in flows)
        self.events.put(("idle", True, {}))

    monkeypatch.setattr(gui.App, "_work", work)
    button = app.pages["tong_quan"].shortcuts[2]
    assert button.cget("text").strip() == "Tự động thám hiểm"
    button.invoke()
    until(app, lambda: not app.busy)
    assert ran == ["cao_toc", "cot_truyen_kho", "hu_canh_vuot_ai"]


def test_drop_button_on_each_row(app, monkeypatch):
    """Bỏ qua mục còn đợi, rồi bỏ qua mục đang chạy; lượt sau trở lại bình thường."""
    ran = []

    def work(self, flows, *a):
        finished = True
        for f in flows:
            if f["id"] in self.control.dropped:
                self.events.put(("status", f["id"], "bỏ qua"))
                continue
            ran.append(f["id"])
            self.events.put(("status", f["id"], "đang chạy"))
            self.control.wait(10)
            self.events.put(("status", f["id"], "đã dừng"))
            finished = self.control.take_skip()
        self.events.put(("idle", finished, {}))

    monkeypatch.setattr(gui.App, "_work", work)
    page = app.pages["tong_quan"]
    ids = {"tiep_te", "xuong_hoi", "boc_que"}
    page.rows["xuong_hoi"]["drop"].invoke()
    assert page.rows["xuong_hoi"]["state"].cget("text") == "Sẽ bỏ qua"
    page.rows["boc_que"]["drop"].invoke()
    page.rows["boc_que"]["drop"].invoke()  # bấm lại thì vẫn chạy
    app.run(ids)
    until(app, lambda: app.running == "tiep_te")
    page.rows["tiep_te"]["drop"].invoke()
    until(app, lambda: app.running == "boc_que")
    page.rows["boc_que"]["drop"].invoke()
    until(app, lambda: not app.busy)
    assert ran == ["tiep_te", "boc_que"] and not app.paused and not app.control.dropped


def test_player_is_shown_unless_hidden(app):
    from pathlib import Path
    from drdaily.vision import read_image
    assert app.who_name.cget("text") == "Norma"
    assert gui.player.update(read_image(Path(__file__).parent / "player" / "nha.png"))
    app._show_player()
    app.refresh()
    assert app.who_name.cget("text") == "" and app.who_name.cget("image")
    app.privacy["hide_player"].toggle()
    assert app.who_name.cget("text") == "Norma" and not app.who_name.cget("image") and app.cfg["hide_player"]
    assert app.who_about.cget("text") == f"MuMu: {app.cfg['instance']}"
    app.privacy["hide_player"].toggle()
    assert app.who_name.cget("text") == ""
    app.update()


def test_address_is_masked_in_the_log(app):
    app.log("Đã kết nối 127.0.0.1:16384")
    app._pump()
    assert "127.0.0.1:16384" in app.logbox.get("1.0", "end")
    app.privacy["hide_ip"].toggle()
    app.log("Không kết nối được ADB tới 127.0.0.1:16384.")
    app._pump()
    text = app.logbox.get("1.0", "end")
    assert "127.0" not in text and "16384" not in text and text.count(gui.HIDDEN) == 2
    saved = next(gui.journal.FOLDER.glob("*.log")).read_text(encoding="utf-8")
    assert "Đã kết nối •••" in saved and "Không kết nối được" in saved and "127.0" not in saved


def test_saved_config_comes_back(app, monkeypatch, tmp_path):
    flow = next(f for f in app.flows if f["id"] == "song_gio")
    app.open_flow(flow)
    app._toggle(flow, True)
    app._choose(flow, "tran", "10")
    app.config_name.insert(0, 'Acc: chính?')
    app._config_save()
    assert config.saved_names() == ["Acc chính"]

    app._toggle(flow, False)
    app._choose(flow, "tran", "5")
    app.spend.toggle()
    app.cfg["instance"] = "3"
    app._config_use()
    assert app.cfg["enabled"]["song_gio"] and app.cfg["options"]["song_gio"]["tran"] == "10"
    assert not app.cfg["allow_spend"] and not app.spend.get()
    assert app.cfg["instance"] == "3" and config.load() == app.cfg  # số máy ảo là của máy này
    app.open_flow(flow)

    app.config_menu.set(config.BACKUP)  # lấy lại bản trước khi đổi
    app._config_use()
    assert not app.cfg["enabled"]["song_gio"] and app.cfg["allow_spend"] and app.spend.get()

    out = tmp_path / "xuat.json"
    monkeypatch.setattr(gui.filedialog, "asksaveasfilename", lambda **k: str(out))
    monkeypatch.setattr(gui.filedialog, "askopenfilename", lambda **k: str(out))
    app._config_export()
    assert "instance" not in out.read_text(encoding="utf-8")
    before = dict(app.cfg)
    out.write_text("{}", encoding="utf-8")
    app._config_import()
    assert app.cfg == before and "không phải" in app.config_info.cget("text")
    monkeypatch.setattr(gui.messagebox, "askyesno", lambda *a, **k: True)
    app.config_menu.set("Acc chính")
    app._config_delete()
    assert config.saved_names() == [config.BACKUP]
    app.update()


def test_community_link_contact_and_faq(app, monkeypatch):
    def walk(w):
        yield w
        for child in w.winfo_children():
            yield from walk(child)

    def button(page, text):
        return next(w for w in walk(app.pages[page]) if isinstance(w, gui.ctk.CTkButton) and w.cget("text").strip() == text)

    opened = []
    monkeypatch.setattr(gui.webbrowser, "open", opened.append)
    copied = []
    monkeypatch.setattr(app, "clipboard_clear", lambda: None)  # không đụng vào clipboard thật
    monkeypatch.setattr(app, "clipboard_append", copied.append)
    app.show("cong_dong")
    button("cong_dong", "Mở tier list").invoke()
    assert opened == [gui.hoi_dap.TIER_LIST]
    app.show("huong_dan")
    button("huong_dan", "Sao chép").invoke()
    assert copied == ["kylonotgram"]
    assert len(app.faq) == sum(len(q) for _, q in gui.hoi_dap.FAQ)
    for toggle, text in app.faq:
        toggle()
        assert text.winfo_manager()
        toggle()
        assert not text.winfo_manager()
    app.update()


def test_drop_button_stays_beside_the_pill(app):
    page = app.pages["tong_quan"]
    parts = page.rows["uy_thac"]
    for status in ("", "lỗi", "xong"):
        app.status["uy_thac"] = status
        app.refresh()
        assert parts["drop"].grid_info()["column"] == 4
    app.status["uy_thac"] = "lỗi"
    app.refresh()
    parts["drop"].invoke()
    assert "uy_thac" in app.control.dropped


@pytest.mark.parametrize("off", (True, False))
def test_day_off_hides_the_event_from_the_run_list(app, monkeypatch, off):
    monkeypatch.setattr(gui, "is_hidden", lambda f: off and f["id"] == "kiem_vuc")
    app.cfg["enabled"]["kiem_vuc"] = True
    app.refresh()
    assert ("kiem_vuc" in app.pages["tong_quan"].shape) != off
    app.show("theo_gio")
    assert "kiem_vuc" in app.cards  # thẻ cài đặt vẫn còn


class FakeDevice:
    instance = "0"

    def __init__(self, pid):
        self.pid, self.down = pid, False

    def mumu_info(self):
        return {"pid": self.pid, "is_process_started": not self.down}

    def shutdown_mumu(self):
        self.down = True


def test_only_the_device_we_opened_is_closed(app):
    for launched, pid, closed in ((None, 5, False), (("0", 5), 6, False), (("0", 5), 5, True)):
        app.launched, dev = launched, FakeDevice(pid)
        app._close_device(dev)
        assert dev.down == closed


def test_shutdown_waits_for_other_windows_and_can_be_cancelled(app, monkeypatch):
    calls, open_windows = [], ["chrome.exe"]
    monkeypatch.setattr(gui.power, "others", lambda ignore=(): list(open_windows))
    monkeypatch.setattr(gui.power, "shutdown", lambda: calls.append(1))
    app._plan_shutdown()
    assert not app.power_popup
    open_windows.clear()
    app._plan_shutdown()
    popup = app.power_popup
    app._cancel_shutdown()
    app._count_down(popup)
    assert not calls
    for reopened, expected in ((["notepad.exe"], []), ([], [1])):
        open_windows.clear()
        app._plan_shutdown()
        open_windows.extend(reopened)
        app.power_left = 1
        app._count_down(app.power_popup)
        assert calls == expected and not app.power_popup


def test_a_stuck_game_pauses_the_run_and_never_shuts_the_computer_down(app, monkeypatch):
    class Bot:
        launched, progress = None, {}
        def __init__(self, *a, **k): pass
        def ensure_ready(self): raise gui_bot.StuckRun("vẫn kẹt")

    from drdaily import bot as gui_bot
    planned = []
    monkeypatch.setattr(gui, "Bot", Bot)
    monkeypatch.setattr(gui, "Device", lambda *a: None)
    monkeypatch.setattr(app, "_plan_shutdown", lambda: planned.append(1))
    app.cfg["shutdown_pc"] = True
    app.run({"thu"}, anyway=True)
    until(app, lambda: not app.busy)
    assert app.paused and not planned and app.controls()["main"][1].startswith("Chạy tiếp")


def test_recovered_file_is_reported_in_the_log(app):
    config.save(app.cfg)
    config.PATH.write_text("{", encoding="utf-8")
    config.load()
    app._every_second()
    app._pump()
    assert "config.json bị hỏng, đã khôi phục" in app.logbox.get("1.0", "end")
