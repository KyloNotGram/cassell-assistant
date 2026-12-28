"""Giao diện."""
import copy
import os
import queue
import re
import threading
import time
import traceback
import unicodedata
import webbrowser
from collections import deque
from datetime import datetime, timedelta
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk

from . import DATA, FROZEN, VERSION, autostart, battles, config, history, hoi_dap, journal, plan, player, power, schedule, store, theme as T, tray, update, wallet
from .bot import (HOME, SEASON_FROM, WAITING, Bot, State, Stopped, game_day, in_season_final, is_hidden, is_live, is_open, load_flows,
                  option_value, run_flows)
from .control import Control
from .device import Device
from .overview import COMBAT_ICON, Overview, flow_icon, pill
from .record import Recorder, TouchWatch
from .widgets import DarkTitle, Row, label, put

NAME = "Cassell Assistant"
# Các mục gợi ý khi ghi mẫu: daily mà Trợ Lý Học Viện không làm hộ.
RECORD_LABELS = ["Giải Đấu", "Mở Rương Chi Viện Hồn Khí", "Ủy Thác Học Viện", "Lì Xì Hội", "Thư", "Phúc Lợi", "Mục khác"]
WRAP = 780  # độ rộng xuống dòng của các đoạn mô tả
COUNTDOWN = 60  # số giây báo trước khi tắt máy


def plain(text):
    """Bỏ dấu để tìm kiếm: "Thám Hiểm" -> "tham hiem"."""
    text = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return "".join(c for c in text if not unicodedata.combining(c))


class Popup(DarkTitle, ctk.CTkToplevel):
    pass


IP, HIDDEN = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?"), "•••"


class App(DarkTitle, ctk.CTk):
    def __init__(self):
        T.apply()
        self.cfg = config.load()
        ctk.set_appearance_mode(T.MODES.get(self.cfg["theme"], "light"))
        super().__init__()
        self.switcher = T.Switcher(self)
        self.title(NAME)
        self.geometry("1240x790")
        self.minsize(1080, 690)
        try:
            self.iconbitmap(str(T.app_icon()))
        except Exception:
            pass  # không tạo được biểu tượng thì dùng biểu tượng mặc định
        self.events = queue.Queue()
        self.worker = None
        self.control = Control()
        self.recorder = None
        self.rec_switching = False
        self.auto_done = set()  # (ngày, giờ) đã tự chạy
        self.due = []           # các lịch đã tới giờ nhưng đang bận, chạy ngay khi rảnh
        self.catch_up = schedule.CatchUp(datetime.now())
        self.updater = update.Updater(lambda *a: self.events.put(("update", *a)))
        self.next_check = time.monotonic() + 15  # lần tự tìm bản mới kế tiếp
        self.restart = None     # tham số để mở lại sau khi thoát, None là không mở lại
        self.paused = False     # lượt vừa rồi bị dừng giữa chừng, có thể chạy tiếp
        self.stopping = ""      # "now": đang dừng, "after": sẽ dừng sau trận hoặc mục này
        self.last_ids = set()   # các mục của lượt chạy gần nhất, để Chạy tiếp đúng lượt đó
        self.last_anyway = False
        self.run_ids = []       # các mục của lượt đang chạy, theo thứ tự
        self.running = None     # id mục đang chạy
        self.battle = None      # (số trận xong, tổng) của mục đang chạy
        self.flow_start = 0
        self.quitting = False   # đã bấm Dừng hẳn mà luồng chạy chưa tắt
        self.skipping = None    # id mục người dùng vừa bấm bỏ qua
        self.hide_eva = False   # đang đánh trận mà người dùng muốn xem màn Norma
        self.half = {}          # tiến độ mục đánh trận đang dở, để Chạy tiếp không đánh lại từ trận đầu
        self.status = {}        # {id quy trình: trạng thái đang hiện}
        self.current = "tong_quan"
        self.session_done = set()  # mục đã xong trong lượt chạy hiện tại, để Chạy tiếp không làm lại
        self.waiting = set()       # mục chưa tới giờ mở
        self.touched = False
        self.popup = None
        self.launched = None    # (số máy ảo, pid) của máy ảo do ứng dụng mở, chưa tắt
        self.power_popup, self.power_left = None, 0  # popup đếm ngược tắt máy
        self.tray = None        # biểu tượng ở khay hệ thống, có khi chạy thật (start_tray)
        self.told = False       # đã báo là còn chạy nền, mỗi lần mở chỉ báo một lần
        self.recent = deque(maxlen=20)  # vài dòng nhật ký cuối
        self.last_run = history.load_run()
        self.run_info = None
        self.open_cards = set()    # các mục đang mở rộng
        self.cards, self.battle_labels, self.cost_labels, self.battle_stamp = {}, {}, {}, 0
        self.control_sets = []
        self.force = ctk.BooleanVar(self, False)
        self.player_stamp, self.known = 0, False
        self._build()
        self._show_player()
        self._reload_flows()
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.after(100, self._pump)
        self.after(1000, self._tick)
        self.after(1500, self._peek_player)

    # ---- dựng giao diện ---------------------------------------------------
    def _build(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)
        self._build_menu()
        self._build_run_bar()
        self.pages, self.flow_lists, self.section_btns = {}, {}, []
        for s in plan.SECTIONS:
            if s.key == "tong_quan":
                self.pages[s.key] = Overview(self, self)
                continue
            page = self.pages[s.key] = ctk.CTkScrollableFrame(self, fg_color="transparent", corner_radius=0)
            if s.key == "cai_dat":
                self._build_settings(page)
                self._build_record(page)
            elif s.key == "lich_hen":
                self._build_schedules(page)
        page = self.pages["nhat_ky"] = ctk.CTkFrame(self, fg_color="transparent", corner_radius=0)
        head = self._page_title(page, "Nhật ký", "Mọi việc ứng dụng đã làm từ lúc mở.")
        ctk.CTkButton(head, text="  Quay lại", image=T.icon("E72B", size=13), height=32, command=self._leave_log).pack(side="right")
        ctk.CTkButton(head, text="Mở thư mục nhật ký", height=32, command=self._open_logs).pack(side="right", padx=8)
        self.before_log = "tong_quan"  # trang đang xem trước khi mở nhật ký
        self.bind("<Escape>", lambda _: self._leave_log())
        self.logbox = ctk.CTkTextbox(page, font=(T.BODY, 13), wrap="word", state="disabled")
        self.logbox.pack(fill="both", expand=True, pady=(8, 0))

    def _build_menu(self):
        menu = ctk.CTkFrame(self, width=218, corner_radius=0, fg_color=T.SIDE)
        menu.grid(row=0, column=0, rowspan=2, sticky="nsew")
        menu.pack_propagate(False)
        who = ctk.CTkFrame(menu)
        who.pack(fill="x", padx=8, pady=(10, 6))
        self.who_face = ctk.CTkLabel(who, text="", image=T.avatar(36)[0])
        self.who_face.pack(side="left", padx=(10, 8), pady=8)
        text = ctk.CTkFrame(who, fg_color="transparent")
        text.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.who_name = label(text, "Norma", bold=True, height=18, anchor="w")
        self.who_name.pack(fill="x")
        self.who_about = label(text, size=12, color=T.MUTED, height=18, anchor="w", width=10)
        self.who_about.pack(fill="x")

        self.search = ctk.CTkEntry(menu, placeholder_text="Tìm mục (Ctrl K)", height=32, border_width=0, fg_color=T.CARD)
        self.search.pack(fill="x", padx=8, pady=(0, 6))
        self.search.bind("<KeyRelease>", self._search)
        self.search.bind("<Escape>", lambda _: self._end_search())
        self.bind("<Control-k>", lambda _: self.search.focus_set())
        self.results = None

        self.nav = {}
        bottom = ctk.CTkFrame(menu, fg_color="transparent")
        bottom.pack(side="bottom", fill="x", pady=(0, 8))
        for s in plan.SECTIONS:
            row = Row(bottom if s.group == "app" else menu, lambda k=s.key: self.show(k), hover=T.CARD, corner_radius=6, height=33)
            row.pack(fill="x", padx=8, pady=1)
            row.pack_propagate(False)
            icon = ctk.CTkLabel(row, text="", image=T.icon(s.icon), width=20)
            icon.pack(side="left", padx=(10, 10))
            name = label(row, s.title)
            name.pack(side="left")
            count = label(row, size=12, color=T.MUTED)
            count.pack(side="right", padx=10)
            row.wire()
            self.nav[s.key] = (row, icon, name, count, s.icon)

    def _show_player(self):
        """Avatar, tên, lực chiến vừa đọc được ở sảnh."""
        self.player_stamp = player.stamp()
        found = player.load() if self.player_stamp and not self.cfg["hide_player"] else None
        self.known = bool(found)
        if not found:
            put(self.who_face, image=T.avatar(36)[0])
            for part in (self.who_name, self.who_about):
                put(part, image="")
            return
        put(self.who_face, image=T.player_face(found["avatar"], 36))
        put(self.who_name, text="", image=T.ink(found["name"], T.TEXT, 22, 140))
        put(self.who_about, text="Lực chiến: ", image=T.ink(found["power"], T.TEXT, 18, 78), compound="right")

    def _peek_player(self):
        """Mở ứng dụng mà game đang ở sảnh thì đọc luôn. Chỉ chụp màn hình, không chạm, không mở MuMu."""
        def work():
            try:
                bot = Bot(Device(self.cfg["instance"]), log=lambda *_: None)
                bot.dev.connect()
                screen = bot.dev.screenshot()
                if screen.shape[:2] == (720, 1280) and bot.see(screen, HOME):
                    player.update(screen)
            except Exception:
                pass  # MuMu chưa mở thì thôi, lượt chạy sau sẽ đọc
        if not self.busy:
            threading.Thread(target=work, daemon=True).start()

    def _open_logs(self):
        journal.FOLDER.mkdir(parents=True, exist_ok=True)
        os.startfile(journal.FOLDER)

    def _leave_log(self):
        if self.current == "nhat_ky":
            self.show(self.before_log)

    def show(self, key):
        if key == "nhat_ky" != self.current:
            self.before_log = self.current
        self.switcher.flush()
        self._fill(key)
        self.current = key
        home = key == "tong_quan"
        for k, page in self.pages.items():
            if k == key:
                page.grid(row=0 if home else 1, rowspan=2 if home else 1, column=1, sticky="nsew", padx=16, pady=14 if home else (0, 12))
            else:
                page.grid_remove()
        self.bar.grid_remove() if home else self.bar.grid()
        for k, (row, icon, name, _, code) in self.nav.items():
            on = k == key
            row.set_base(T.SOFT if on else "transparent")
            put(icon, image=T.icon(code, T.ACCENT if on else T.TEXT))
            put(name, text_color=T.ACCENT if on else T.TEXT)
        self.refresh()

    def refresh(self):
        """Vẽ lại mọi thứ theo trạng thái hiện tại. Gọi thoải mái: chỗ nào không đổi thì không vẽ."""
        auto = self.cfg["theme"] == "Tự động"
        dark = self.fighting if auto else self.cfg["theme"] == "EVA"
        mode = "dark" if dark else "light"
        if not self.known:  # chưa đọc được hoặc đang che người chơi thì hiện Norma hoặc EVA
            put(self.who_name, text="EVA" if dark else "Norma")
            put(self.who_about, text="Đang điều khiển" if self.busy else f"MuMu: {self.cfg['instance']}" if self.cfg["hide_player"] else "Lực chiến: ???")
        info = self.controls()
        for pair in self.control_sets:
            for button, which in zip(pair, ("main", "second")):
                code, text, _, on = info[which]
                hot = on and which == "main"
                color = T.ON if hot else T.TEXT if on else T.MUTED
                put(button, text="  " + text, image=T.icon(code, color, 15), text_color=color,
                    fg_color=T.ACCENT if hot else T.CARD2, hover_color=T.ACCENT_HOVER if hot else T.HOVER,
                    state="normal" if on else "disabled")
        put(self.bar_state, text="  " + info["state"])
        put(self.bar_text, text=self.recent[-1] if self.busy and self.recent else info["title"])
        for b in self.section_btns:
            put(b, state="disabled" if self.busy else "normal")
        on = self.enabled()
        for key, (_, _, _, count, _) in self.nav.items():
            every = [f for f in self.flows if plan.section_of(f) == key and not is_hidden(f)]
            mine = [f for f in on if plan.section_of(f) == key]
            done = sum(self.status.get(f["id"]) == "xong" for f in mine)
            bad = any(self.status.get(f["id"]) == "lỗi" for f in mine)
            put(count, text=f"{done}/{len(mine)}" if mine else "Tắt" if every else "", text_color=T.BAD if bad else T.MUTED)
        if self.current == "tong_quan":
            self.pages["tong_quan"].refresh()
        elif self.current in self.flow_lists:
            for f in self.flows:
                if plan.section_of(f) == self.current:
                    self._show_card(f)
        # Đổi màu sau khi xếp xong nội dung: chỉ những gì còn hiện mới phải đổi ngay.
        self.switcher.to(mode, [page for key, page in self.pages.items() if key != self.current] + self.pages["tong_quan"].hidden_rows())

    # ---- hai nút điều khiển ---------------------------------------------------
    def make_controls(self, parent):
        """Nút chính và nút phụ; nội dung do controls() quyết định, giống nhau ở Tổng Quan và thanh trên các tab."""
        pair = []
        for which in ("main", "second"):
            b = ctk.CTkButton(parent, height=34, font=(T.BODY, 13, "bold"), command=lambda w=which: self.controls()[w][2]())
            b.pack(side="left", padx=(0, 10))
            pair.append(b)
        self.control_sets.append(pair)

    def _build_run_bar(self):
        self.bar = ctk.CTkFrame(self, corner_radius=10, height=54)
        self.bar.grid(row=0, column=1, sticky="ew", padx=16, pady=(14, 10))
        self.bar.pack_propagate(False)
        buttons = ctk.CTkFrame(self.bar, fg_color="transparent")
        buttons.pack(side="right", padx=(10, 0))
        self.make_controls(buttons)
        self.bar_state = label(self.bar, size=12, fg_color=T.BG, corner_radius=12, height=24, image=T.dot(), compound="left")
        self.bar_state.pack(side="left", padx=(12, 10))
        self.bar_text = label(self.bar, color=T.MUTED, anchor="w", width=10)
        self.bar_text.pack(side="left", fill="x", expand=True)

    def controls(self):
        """Chữ trên khung chào và hai nút: (biểu tượng, chữ, hàm, bấm được)."""
        run_all = ("E768", "Chạy tất cả", self.run_all, True)
        log = ("E80F", "Tổng Quan", lambda: self.show("tong_quan"), True) if self.current == "nhat_ky" else (
            "E8A5", "Xem nhật ký", lambda: self.show("nhat_ky"), True)
        if self.busy:
            flow, n = self.running_flow, len(self.run_ids)
            fight = bool(flow) and plan.is_combat(flow)
            unit = "trận" if fight else "mục"
            place = f"Mục {self.run_ids.index(self.running) + 1} trên {n}" if flow else f"{n} mục đang đợi"
            about = {"now": "Đang dừng...", "after": f"Sẽ dừng sau {unit} này."}.get(
                self.stopping, f"{place}. Bạn chạm vào game thì ứng dụng tạm dừng.")
            name = plan.short(flow) if flow else "Đang chuẩn bị"
            if fight and plan.is_eva(flow) and not self.fighting:
                second = (COMBAT_ICON, "Xem EVA", self.toggle_view, True)
            else:
                second = ("E769", f"Dừng sau {unit} này", self.finish, not self.stopping)
            if self.fighting:
                name, about = "EVA đang tiếp quản", f"{name}. {about}"
            return {"state": "Đang chiến đấu" if fight else "Đang chạy", "title": name, "about": about, "second": second,
                    "main": ("E71A", "Đang dừng..." if self.stopping == "now" else "Dừng", self.stop, self.stopping != "now")}
        if self.paused:
            n = len(self._left())
            return {"state": "Tạm dừng", "title": "Đang tạm dừng", "about": f"Còn {n} mục chưa xong. Chạy tiếp từ mục đang dở, mục lỗi thử lại sau. Dừng hẳn thì bỏ lượt này.",
                    "main": ("E768", f"Chạy tiếp ({n} mục)", lambda: self.run(resume=True), True),
                    "second": ("E71A", "Dừng hẳn", self.give_up, True)}
        on = self.enabled()
        bad = [f for f in on if self.status.get(f["id"]) == "lỗi"]
        wait = sum(self.status.get(f["id"]) == WAITING for f in on)
        left = sum(self.status.get(f["id"], "") in ("", "đã dừng", "bỏ qua") for f in on)
        hour = datetime.now().hour
        part = "sáng" if 4 <= hour < 11 else "trưa" if 11 <= hour < 13 else "chiều" if 13 <= hour < 18 else "tối"
        parts = [text for n, text in ((left, f"còn {left} mục chưa làm"), (wait, f"{wait} mục đợi giờ mở"),
                                      (len(bad), f"{len(bad)} mục cần xem lại")) if n]
        about = ", ".join(parts) or ("mọi mục đang bật đều đã xong" if on else "chưa bật mục nào")
        return {"state": "Sẵn sàng", "title": f"Chào buổi {part}, Chuyên viên", "about": f"{about[0].upper()}{about[1:]}.", "main": run_all,
                "second": ("E7BA", "Xem mục lỗi", lambda: self.open_flow(bad[0]), True) if bad else log}

    @property
    def running_flow(self):
        return next((f for f in self.flows if f["id"] == self.running), None) if self.busy else None

    @property
    def fighting(self):
        """EVA đang tiếp quản: đang chạy mục của EVA và người dùng chưa chuyển về màn Norma."""
        flow = self.running_flow
        return bool(flow) and plan.is_eva(flow) and not self.hide_eva

    def toggle_view(self):
        self.hide_eva = not self.hide_eva
        self.show("tong_quan")

    def enabled(self):
        """Các mục đang bật của hôm nay, không kể mục ẩn vào ngày nghỉ."""
        return [f for f in self.flows if config.is_enabled(self.cfg, f) and not is_hidden(f)]

    # ---- tìm kiếm -------------------------------------------------------------
    def _search(self, event=None):
        words = plain(self.search.get()).split()
        if self.results:
            self.results.destroy()
            self.results = None
        if not words:
            return
        hits = [(s.title, "Tab", s.icon, lambda k=s.key: self.show(k)) for s in plan.SECTIONS if all(w in plain(s.title) for w in words)]
        titles = {s.key: s.title for s in plan.SECTIONS}
        hits += [(plan.short(f), titles[plan.section_of(f)], flow_icon(f), lambda f=f: self.open_flow(f))
                 for f in self.flows if all(w in plain(f["name"] + " " + plan.short(f)) for w in words)]
        if event is not None and event.keysym == "Return" and hits:
            self._end_search()
            hits[0][3]()
            return
        self.results = box = ctk.CTkFrame(self, border_width=1)
        for title, where, code, go in hits[:8]:
            row = Row(box, lambda go=go: (self._end_search(), go()), corner_radius=6)
            row.pack(fill="x", padx=6, pady=3)
            ctk.CTkLabel(row, text="", image=T.icon(code), width=20).pack(side="left", padx=10, pady=4)
            label(row, title).pack(side="left")
            label(row, where, 12, color=T.MUTED).pack(side="right", padx=(30, 10))
            row.wire()
        if not hits:
            label(box, "Không thấy mục nào", color=T.MUTED).pack(padx=16, pady=10)
        below = self.search.winfo_rooty() - self.winfo_rooty() + self.search.winfo_height()
        box.place(x=8, y=below / self._get_window_scaling() + 4)
        box.lift()

    def _end_search(self):
        self.search.delete(0, "end")
        self.focus_set()
        self._search()

    # ---- các trang --------------------------------------------------------------
    def _page_title(self, page, title, about):
        head = ctk.CTkFrame(page, fg_color="transparent")
        head.pack(fill="x", padx=4, pady=(4, 0))
        label(head, title, 21, True, head=True).pack(side="left")
        if about:
            label(page, about, color=T.MUTED, anchor="w", justify="left", wraplength=WRAP).pack(fill="x", padx=4)
        return head

    def _fill(self, key):
        """Dựng trang chứa các mục ở lần mở đầu tiên, để ứng dụng mở nhanh."""
        s = next((s for s in plan.SECTIONS if s.key == key), None)
        if s is None or key in self.flow_lists or key in ("tong_quan", "cai_dat", "lich_hen"):
            return
        page = self.pages[key]
        head = self._page_title(page, s.title, s.about)
        box = ctk.CTkFrame(page, fg_color="transparent", height=1)
        box.pack(fill="x", pady=(8, 0))
        self.flow_lists[key] = box
        mine = [f for f in self.flows if plan.section_of(f) == key]
        if mine:
            b = ctk.CTkButton(head, text="  Chạy riêng tab này", image=T.icon("E768", size=13), command=lambda: self.run_section(key))
            b.pack(side="right")
            self.section_btns.append(b)
        for flow in mine:
            self._build_card(flow)
        if key == "cong_dong":
            self._build_community(page)
        elif key == "huong_dan":
            self._build_faq(page)
        if s.todo:
            card = self._card(page, "Sắp có")
            label(card, "\n".join(f"•  {t}" for t in s.todo), color=T.MUTED, justify="left", anchor="w").pack(
                anchor="w", padx=14, pady=(0, 10))

    def _build_community(self, page):
        card = self._card(page, "Tier list Dragon Raja: Thức Tỉnh")
        self._note(card, "Bảng xếp hạng nhân vật trên Hideout Gacha (tiếng Anh). Trang mở bằng trình duyệt của bạn.")
        ctk.CTkButton(card, text="  Mở tier list", image=T.icon("E8A7", size=13), height=34,
                      command=lambda: webbrowser.open(hoi_dap.TIER_LIST)).pack(anchor="w", padx=14, pady=(0, 14))

    def _contact(self, page, title, about):
        card = self._card(page, title)
        self._note(card, about)
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=(0, 14))
        label(row, "Discord:", color=T.MUTED).pack(side="left")
        label(row, hoi_dap.DISCORD, 14, True).pack(side="left", padx=(6, 12))
        button = ctk.CTkButton(row, text="Sao chép", width=110, height=30)

        def copy():
            self.clipboard_clear()
            self.clipboard_append(hoi_dap.DISCORD)
            button.configure(text="Đã sao chép")
            self.after(2000, lambda: button.winfo_exists() and button.configure(text="Sao chép"))
        button.configure(command=copy)
        button.pack(side="left")

    def _build_faq(self, page):
        self.faq = []
        for title, questions in hoi_dap.FAQ:
            card = self._card(page, title)
            for question, answer in questions:
                self._question(card, question, answer)
            ctk.CTkFrame(card, fg_color="transparent", height=6).pack()
        self._contact(page, "Liên hệ", "Báo lỗi, góp ý hoặc chưa tìm thấy câu trả lời thì nhắn mình qua Discord, kèm tên mục, dòng lỗi trong Nhật ký và ảnh lỗi nếu có.")

    def _question(self, card, question, answer):
        """Một câu hỏi; bấm vào thì mở hoặc đóng câu trả lời."""
        box = ctk.CTkFrame(card, fg_color="transparent")
        box.pack(fill="x", padx=6)
        text = label(box, answer, color=T.MUTED, anchor="w", justify="left", wraplength=WRAP)

        def toggle():
            opened = bool(text.winfo_manager())
            text.pack_forget() if opened else text.pack(fill="x", padx=(38, 10), pady=(0, 10))
            put(arrow, image=T.icon("E70D" if opened else "E70E", T.MUTED, 12))
        row = Row(box, toggle, corner_radius=6, height=36)
        row.pack(fill="x")
        row.pack_propagate(False)
        arrow = ctk.CTkLabel(row, text="", image=T.icon("E70D", T.MUTED, 12), width=20)
        arrow.pack(side="left", padx=(8, 4))
        label(row, question, anchor="w").pack(side="left")
        row.wire()
        self.faq.append((toggle, text))

    def _card(self, page, title):
        card = ctk.CTkFrame(page)
        card.pack(fill="x", pady=5, padx=2)
        label(card, title, 15, True, head=True).pack(anchor="w", padx=14, pady=(10, 4))
        return card

    @staticmethod
    def _error_image(fid):
        found = sorted((DATA / "errors").glob(f"????????_??????_{fid}.png"))
        return found[-1] if found else None

    def _build_record(self, tab):
        tab = self._card(tab, "Ghi mẫu")
        label(tab, justify="left", anchor="w", wraplength=WRAP, text=(
            "Bạn chơi daily như bình thường, ứng dụng lưu màn hình và vị trí mỗi cú chạm.\n\n"
            "1. Mở game, đăng nhập xong rồi mới bấm Bắt đầu ghi (ảnh màn hình được lưu lại).\n"
            "2. Trước mỗi mục, chọn tên mục và bấm Đánh dấu.\n"
            "3. Chơi chậm: chờ màn hình hiện hết rồi bấm, mỗi cú cách nhau 2 giây. Làm xong mục thì về sảnh.\n"
            "4. Xong hết thì bấm Dừng ghi.")).pack(fill="x", padx=14, pady=(2, 10))
        self.rec_btn = ctk.CTkButton(tab, text="Bắt đầu ghi", command=self.toggle_record)
        self.rec_btn.pack(anchor="w", padx=14)
        row = ctk.CTkFrame(tab, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=12)
        self.label_box = ctk.CTkComboBox(row, values=RECORD_LABELS, width=270)
        self.label_box.set(RECORD_LABELS[0])
        self.label_box.pack(side="left")
        self.mark_btn = ctk.CTkButton(row, text="Đánh dấu", width=100, state="disabled", command=self.mark)
        self.mark_btn.pack(side="left", padx=8)
        self.rec_info = label(tab, "Chưa ghi", color=T.MUTED, anchor="w")
        self.rec_info.pack(fill="x", padx=14)
        ctk.CTkButton(tab, text="Mở thư mục bản ghi", fg_color="transparent", border_width=1, command=self._open_recordings).pack(anchor="w", padx=14, pady=12)

    def _build_settings(self, tab):
        self._page_title(tab, "Cài Đặt", "")
        card = self._card(tab, "Giao diện")
        self.theme = ctk.CTkSegmentedButton(card, values=list(config.THEMES), command=lambda _: (self._save_settings(), self.refresh()))
        self.theme.set(self.cfg["theme"])
        self.theme.pack(anchor="w", padx=14)
        self._note(card, "Tự động: bình thường là Norma, EVA chỉ tiếp quản khi chạy Thám Hiểm (cả Hư Cảnh: Vượt ải), Thí Luyện Kiếm Vực hoặc Ngày Tự Do (cả vòng liên server).")

        card = self._card(tab, "Chạy nền")
        self.background = ctk.CTkSwitch(card, text="Bấm X thì ẩn xuống khay hệ thống, lịch hẹn vẫn chạy", command=self._save_settings)
        self.background.pack(anchor="w", padx=14, pady=(0, 10))
        if self.cfg["background"]:
            self.background.select()
        self.autostart = ctk.CTkSwitch(card, text="Khởi động cùng Windows (mở ẩn ở khay hệ thống)", command=self._save_autostart)
        self.autostart.pack(anchor="w", padx=14)
        if autostart.enabled():
            self.autostart.select()
        self._note(card, "Biểu tượng nằm cạnh đồng hồ, có thể trong mũi tên ^: bấm để mở lại, chuột phải để thoát hẳn. "
                         "Máy phải bật, đã đăng nhập Windows và không ngủ thì lịch mới chạy.")

        card = self._card(tab, "Phiên bản")
        self.auto_update = ctk.CTkSwitch(card, text="Tự tải và cài bản mới", command=self._save_settings)
        self.auto_update.pack(anchor="w", padx=14, pady=(0, 10))
        if self.cfg["auto_update"]:
            self.auto_update.select()
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=14)
        self.update_btn = ctk.CTkButton(row, text="Kiểm tra ngay", width=190, command=self._update_click)
        self.update_btn.pack(side="left")
        self.update_info = label(row, f"Đang dùng bản {VERSION}.", 12, anchor="w", justify="left", wraplength=WRAP - 220)
        self.update_info.pack(side="left", padx=12)
        self._note(card, "Bản mới được cài khi ứng dụng đang ẩn và rảnh, hoặc lúc bạn thoát. Không bao giờ cài giữa lượt chạy. Cài đặt và lịch được giữ nguyên.")
        if not FROZEN:
            self.auto_update.configure(state="disabled")
            self.update_btn.configure(state="disabled")
            put(self.update_info, text=f"Bản {VERSION}, đang chạy từ mã nguồn nên không tự cập nhật.")

        card = self._card(tab, "Riêng tư")
        self.privacy = {}
        for key, text in (("hide_player", "Che người chơi: hiện Norma hoặc EVA thay cho avatar, tên và lực chiến"),
                          ("hide_ip", "Che địa chỉ IP khi kết nối máy ảo")):
            switch = self.privacy[key] = ctk.CTkSwitch(card, text=text, command=self._save_privacy)
            switch.pack(anchor="w", padx=14, pady=(0, 10))
            if self.cfg[key]:
                switch.select()

        card = self._card(tab, "Kim Cương")
        self.spend = ctk.CTkSwitch(card, text="Cho phép quy trình có thể tốn Kim Cương", command=self._save_settings)
        self.spend.pack(anchor="w", padx=14)
        self._note(card, "Trợ Lý Học Viện mua theo cấu hình trong game của bạn. Số Kim Cương ghi trong mục là cấu hình ngày 11/12/2026; "
                         "đổi cấu hình trong game thì số thật sẽ khác.")
        if self.cfg["allow_spend"]:
            self.spend.select()

        card = self._card(tab, "Tốc độ thao tác")
        self.speed = ctk.CTkSegmentedButton(card, values=list(config.SPEEDS), command=lambda _: self._save_settings())
        self.speed.set(self.cfg["speed"])
        self.speed.pack(anchor="w", padx=14)
        self._note(card, "Hay bấm trượt hoặc báo lỗi thì giảm một mức. Chọn Chậm nếu máy lag. Các mục mua bán và các màn có gói nạp tiền "
                         "luôn chạy chậm cho chắc. Đổi tốc độ có tác dụng từ lượt chạy sau.")

        card = self._card(tab, "Máy ảo")
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=(0, 12))
        label(row, "Số máy ảo MuMu").pack(side="left")
        self.inst_entry = self._entry(row, self.cfg["instance"])
        self.after_run = {}
        for key, text in (("close_manager", "Mở được Android device thì đóng cửa sổ quản lý MuMuPlayer"),
                          ("close_device", "Xong việc thì tắt Android device, nếu nó do Cassell Assistant mở"),
                          ("shutdown_pc", "Xong việc mà không còn cửa sổ nào khác thì tắt máy tính")):
            switch = self.after_run[key] = ctk.CTkSwitch(card, text=text, command=self._save_settings)
            switch.pack(anchor="w", padx=14, pady=(0, 10))
            if self.cfg[key]:
                switch.select()
        self._note(card, "Chỉ tính khi lượt chạy đi hết danh sách, bị dừng giữa chừng thì không. Trước khi tắt máy có popup "
                         f"đếm ngược {COUNTDOWN} giây để hủy. Cửa sổ đang thu nhỏ vẫn tính là đang mở.")

        self._build_configs(tab)

    # ---- lưu, xuất, nhập cấu hình -------------------------------------------
    def _build_configs(self, tab):
        card = self._card(tab, "Cấu hình")
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=14)
        self.config_name = ctk.CTkEntry(row, width=240, placeholder_text="Đặt tên, ví dụ: Acc chính")
        self.config_name.pack(side="left")
        self.config_name.bind("<Return>", lambda _: self._config_save())
        ctk.CTkButton(row, text="Lưu cấu hình hiện tại", width=170, command=self._config_save).pack(side="left", padx=8)
        row = self.config_row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=8)
        self.config_menu = ctk.CTkOptionMenu(row, width=240, values=[""])
        self.config_menu.pack(side="left")
        self.config_use = ctk.CTkButton(row, text="Dùng", width=80, command=self._config_use)
        self.config_use.pack(side="left", padx=8)
        self.config_drop = ctk.CTkButton(row, text="Xóa", width=80, fg_color="transparent", border_width=1, command=self._config_delete)
        self.config_drop.pack(side="left")
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=14)
        ctk.CTkButton(row, text="Xuất ra tệp", width=116, command=self._config_export).pack(side="left")
        ctk.CTkButton(row, text="Nhập từ tệp", width=116, command=self._config_import).pack(side="left", padx=8)
        self.config_info = label(card, size=12, anchor="w", justify="left", wraplength=WRAP)
        self.config_info.pack(fill="x", padx=14, pady=(6, 0))
        self._note(card, "Gồm các mục đang bật, tùy chọn từng mục, lịch hẹn, tốc độ, giao diện, riêng tư và nút cho phép tốn Kim Cương. "
                         "Không gồm số máy ảo, các nút đóng và tắt trong mục Máy ảo, avatar, tên hay nhật ký.")
        self._config_list()

    def _config_list(self, pick=None):
        names = config.saved_names()
        self.config_menu.configure(values=names or ["Chưa lưu cấu hình nào"], state="normal" if names else "disabled")
        self.config_menu.set(pick if pick in names else names[0] if names else "Chưa lưu cấu hình nào")
        for b in (self.config_use, self.config_drop):
            b.configure(state="normal" if names else "disabled")

    def _config_say(self, text, bad=False):
        put(self.config_info, text=text, text_color=T.BAD if bad else T.ACCENT)

    def _config_settle(self):
        """Ô đang gõ dở tự lưu khi mất con trỏ: cho lưu xong rồi mới đọc hoặc thay cấu hình."""
        self.focus_set()
        self.update()

    def _config_write(self, path, done):
        self._config_settle()
        try:
            config.write(self.cfg, path)
        except OSError as e:
            self._config_say(f"Không ghi được tệp: {e.strerror}", bad=True)
            return
        self._config_list(path.stem)
        self._config_say(done)

    def _config_save(self):
        name = config.clean_name(self.config_name.get())
        if not name:
            self._config_say("Hãy đặt tên cho cấu hình trước khi lưu.", bad=True)
            return
        path = config.saved_path(name)
        if path.exists() and not messagebox.askyesno("Cấu hình", f"Đã có cấu hình \"{name}\". Ghi đè?", parent=self):
            return
        self._config_write(path, f"Đã lưu \"{name}\".")

    def _config_export(self):
        path = filedialog.asksaveasfilename(parent=self, title="Xuất cấu hình", defaultextension=".json", filetypes=[("Cấu hình", "*.json")],
                                            initialfile=f"cassell_{datetime.now():%Y-%m-%d}.json")
        if path:
            self._config_write(Path(path), f"Đã xuất ra {path}")

    def _config_use(self):
        name = self.config_menu.get()
        self._config_apply(config.saved_path(name), name)

    def _config_import(self):
        path = filedialog.askopenfilename(parent=self, title="Nhập cấu hình", filetypes=[("Cấu hình", "*.json")])
        if path:
            self._config_apply(Path(path), Path(path).stem)

    def _config_delete(self):
        name = self.config_menu.get()
        if messagebox.askyesno("Cấu hình", f"Xóa hẳn cấu hình đã lưu \"{name}\"? Không lấy lại được.", parent=self):
            config.saved_path(name).unlink(missing_ok=True)
            self._config_list()
            self._config_say(f"Đã xóa \"{name}\".")

    def _config_apply(self, path, name):
        if self.busy or self.paused:
            self._config_say("Đang có lượt chạy dở. Hãy dừng hẳn rồi đổi cấu hình.", bad=True)
            return
        self._config_settle()
        try:
            new = config.read(path, self.cfg)
            config.write(self.cfg, config.saved_path(config.BACKUP))
            config.save(new)
        except config.ConfigError as e:
            self._config_say(str(e), bad=True)
            return
        except OSError as e:
            self._config_say(f"Không ghi được tệp: {e.strerror}", bad=True)
            return
        self.cfg = new
        self._sync_widgets()
        self._config_list(name)
        self._config_say(f"Đang dùng \"{name}\": {len(self.enabled())} mục bật, lịch hằng ngày {'bật' if new['schedule_on'] else 'tắt'}, "
                         f"{'có' if new['allow_spend'] else 'không'} cho phép tốn Kim Cương. Cấu hình cũ nằm ở \"{config.BACKUP}\".")

    def _sync_widgets(self):
        """Đưa self.cfg mới lên mọi ô. Trang chứa các mục thì bỏ đi, lần mở sau tự dựng lại."""
        def tick(box, on):
            box.select() if on else box.deselect()

        def fill(entry, text):
            entry.delete(0, "end")
            entry.insert(0, text)

        self.theme.set(self.cfg["theme"])
        self.speed.set(self.cfg["speed"])
        tick(self.spend, self.cfg["allow_spend"])
        tick(self.sched, self.cfg["schedule_on"])
        fill(self.time_entry, self.cfg["schedule_time"])
        fill(self.time_entry2, self.cfg["schedule_time2"])
        for key, (switch, boxes, entry) in self.own.items():
            s = self.cfg["schedules"][key]
            tick(switch, s["on"])
            for d, box in enumerate(boxes):
                tick(box, d in s["days"])
            fill(entry, s["time"])
        tick(self.late_switch, self.cfg["catch_up"])
        fill(self.late_entry, str(self.cfg["catch_up_delay"]))
        for key in self.flow_lists:
            for child in self.pages[key].winfo_children():
                child.destroy()
        self.flow_lists, self.section_btns, self.cards = {}, [], {}
        self.battle_labels, self.cost_labels = {}, {}
        self.open_cards.clear()
        for key, switch in self.privacy.items():
            tick(switch, self.cfg[key])
        self._save_privacy()

    def _entry(self, parent, value, save=None):
        e = ctk.CTkEntry(parent, width=70)
        e.insert(0, value)
        e.pack(side="left", padx=8)
        for ev in ("<FocusOut>", "<Return>"):
            e.bind(ev, lambda _: (save or self._save_settings)())
        return e

    # ---- Lịch Hẹn -------------------------------------------------------------
    def _build_schedules(self, page):
        self._page_title(page, "Lịch Hẹn", "Ứng dụng phải đang mở hoặc chạy nền (Cài Đặt) thì mới tự chạy được. Chỉ chạy các mục đang tick. "
                                           "Hai lịch trùng giờ thì chạy lần lượt.")
        card = self._card(page, "Hằng ngày")
        self.sched = ctk.CTkSwitch(card, text="Tự chạy hai lần mỗi ngày", command=self._save_schedules)
        self.sched.pack(anchor="w", padx=14)
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=8)
        ctk.CTkLabel(row, text="Lúc").pack(side="left")
        self.time_entry = self._entry(row, self.cfg["schedule_time"], self._save_schedules)
        ctk.CTkLabel(row, text="và").pack(side="left")
        self.time_entry2 = self._entry(row, self.cfg["schedule_time2"], self._save_schedules)
        ctk.CTkLabel(row, text="game sang ngày mới lúc 05:00", text_color=T.MUTED).pack(side="left")
        self._note(card, "Chạy mọi tab. Thám Hiểm có lịch riêng đang bật thì lịch này không chạy Thám Hiểm nữa.")
        if self.cfg["schedule_on"]:
            self.sched.select()

        self.own = {}
        for key, title, note in (
                ("tham_hiem", "Thám Hiểm", "Chạy tab Thám Hiểm. Ải khó tốn Thể Lực: nếu có bật Dùng hết Thể Lực trong Nâng Cao thì "
                                           "đặt lịch này chạy trước lịch hằng ngày."),):
            saved = self.cfg["schedules"][key]
            card = self._card(page, title)
            switch = ctk.CTkSwitch(card, text="Tự chạy theo lịch riêng", command=self._save_schedules)
            switch.pack(anchor="w", padx=14)
            if saved["on"]:
                switch.select()
            row = ctk.CTkFrame(card, fg_color="transparent")
            row.pack(fill="x", padx=14, pady=(8, 0))
            boxes = []
            for d, name in enumerate(schedule.DAYS):
                box = ctk.CTkCheckBox(row, text=name, width=62, checkbox_width=20, checkbox_height=20, command=self._save_schedules)
                if d in saved["days"]:
                    box.select()
                box.pack(side="left")
                boxes.append(box)
            row = ctk.CTkFrame(card, fg_color="transparent")
            row.pack(fill="x", padx=14, pady=8)
            ctk.CTkLabel(row, text="Lúc").pack(side="left")
            self.own[key] = (switch, boxes, self._entry(row, saved["time"], self._save_schedules))
            self._note(card, note)

        card = self._card(page, "Lỡ giờ hẹn")
        self.late_switch = ctk.CTkSwitch(card, text="Máy tắt hoặc ngủ lúc tới giờ thì chạy bù sau khi máy bật lại", command=self._save_schedules)
        self.late_switch.pack(anchor="w", padx=14)
        if self.cfg["catch_up"]:
            self.late_switch.select()
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=8)
        ctk.CTkLabel(row, text="Đợi").pack(side="left")
        self.late_entry = self._entry(row, str(self.cfg["catch_up_delay"]), self._save_schedules)
        ctk.CTkLabel(row, text="phút rồi mới chạy").pack(side="left")
        self._note(card, "Tính từ lúc ứng dụng mở lại hoặc máy thức dậy, nên hãy bật Khởi động cùng Windows trong Cài Đặt. "
                         "Lỡ nhiều giờ của cùng một lịch thì chỉ chạy bù một lần. Qua 05:00 sáng là ngày game mới, không bù cho hôm trước.")

    @staticmethod
    def _note(card, text):
        label(card, text, 12, color=T.MUTED, anchor="w", justify="left", wraplength=WRAP).pack(fill="x", padx=14, pady=(4, 10))

    def _save_schedules(self):
        times = [e.get().strip() for e in (self.time_entry, self.time_entry2)]
        own = {key: entry.get().strip() for key, (_, _, entry) in self.own.items()}
        if not all(map(schedule.valid_time, [*times, *own.values()])):
            self.log("Giờ chạy phải có dạng HH:MM, ví dụ 05:10. Giờ sai chưa được lưu.")
        if all(map(schedule.valid_time, times)):
            if times[0] == times[1]:
                self.log("Hai giờ chạy hằng ngày phải khác nhau.")
            else:
                self.cfg["schedule_time"], self.cfg["schedule_time2"] = times
        self.cfg["schedule_on"] = bool(self.sched.get())
        for key, (switch, boxes, _) in self.own.items():
            s = self.cfg["schedules"][key]
            s["days"] = [d for d, box in enumerate(boxes) if box.get()]
            s["on"] = bool(switch.get())
            if schedule.valid_time(own[key]):
                s["time"] = own[key]
            if s["on"] and not s["days"]:
                self.log(f"Lịch {schedule.NAMES[key]} chưa chọn ngày nào nên sẽ không chạy.")
        self.cfg["catch_up"] = bool(self.late_switch.get())
        delay = self.late_entry.get().strip()
        if re.fullmatch(r"[0-9]{1,3}", delay) and int(delay) <= schedule.MAX_DELAY:
            self.cfg["catch_up_delay"] = int(delay)
        else:
            self.log(f"Số phút chờ chạy bù phải từ 0 tới {schedule.MAX_DELAY}. Số sai chưa được lưu.")
        config.save(self.cfg)

    # ---- danh sách quy trình ----------------------------------------------
    def _reload_flows(self):
        try:
            self.flows = load_flows()
        except Exception as e:
            self.flows = []
            self.log(f"Lỗi đọc thư mục flows: {e}")
        self.history = history.sync()
        self.section_by_id = {f["id"]: plan.section_of(f) for f in self.flows}
        self._show_state()
        self.show(self.current)

    def _build_card(self, flow):
        """Một dòng: ô bật tắt, tùy chọn đang đặt, trạng thái. Bấm vào dòng mới mở mô tả và tùy chọn."""
        fid = flow["id"]
        card = ctk.CTkFrame(self.flow_lists[plan.section_of(flow)])
        card.pack(fill="x", pady=3, padx=2)
        row = Row(card, lambda: self._expand(flow), corner_radius=6, height=42)
        row.pack(fill="x", padx=3, pady=3)  # chừa chỗ cho góc bo của thẻ
        row.grid_propagate(False)
        row.grid_rowconfigure(0, weight=1)
        row.grid_columnconfigure(1, weight=1)
        box = ctk.CTkCheckBox(row, text=plan.short(flow), font=(T.BODY, 14, "bold"), width=280, checkbox_width=20, checkbox_height=20)
        box.configure(command=lambda: self._toggle(flow, box.get()))
        if config.is_enabled(self.cfg, flow):
            box.select()
        if flow.get("pending"):
            box.configure(state="disabled")
        box.grid(row=0, column=0, padx=(14, 8))
        detail = label(row, size=12, color=T.MUTED, anchor="w", width=10)
        detail.grid(row=0, column=1, sticky="ew", padx=(0, 10))
        state = label(row, size=12, width=108, height=24, corner_radius=12)
        state.grid(row=0, column=2)
        arrow = ctk.CTkLabel(row, text="", width=28)
        arrow.grid(row=0, column=3, padx=(6, 8))
        row.wire(skip=(box,))
        self.cards[fid] = {"card": card, "detail": detail, "state": state, "arrow": arrow, "body": None}

    def _show_card(self, flow):
        fid = flow["id"]
        c = self.cards[fid]
        text, color = pill(self, flow)
        put(c["state"], text=text, text_color=color, fg_color=T.SOFT if self.status.get(fid) == "đang chạy" else T.CARD2)
        put(c["detail"], text=plan.detail(flow, self.cfg["options"].get(fid)))
        put(c["arrow"], image=T.icon("E70E" if fid in self.open_cards else "E70D", T.MUTED, 12))
        if c["body"]:
            if self.status.get(fid) == "lỗi" and self._error_image(fid):
                c["error"].pack(side="left", padx=(8, 0))
            else:
                c["error"].pack_forget()
            put(c["run"], state="disabled" if self.busy else "normal")

    def _expand(self, flow, on=None):
        fid, c = flow["id"], self.cards[flow["id"]]
        on = fid not in self.open_cards if on is None else on
        (self.open_cards.add if on else self.open_cards.discard)(fid)
        if on and not c["body"]:
            self._build_body(flow, c)
        if c["body"]:
            c["body"].pack(fill="x", padx=(44, 14), pady=(0, 12)) if on else c["body"].pack_forget()
        self._show_card(flow)

    def _build_body(self, flow, c):
        fid = flow["id"]
        body = c["body"] = ctk.CTkFrame(c["card"], fg_color="transparent")
        tags = []
        if flow.get("spends"):
            tags.append("có thể tốn Kim Cương")
        if "spends_if" in flow:
            tags.append("chỉ tốn Kim Cương khi bật làm mới")
        if flow.get("repeat"):
            tags.append("làm lại mỗi lần chạy")
        if flow.get("opens"):
            tags.append(f"mở {flow['opens']}–{flow['closes']}" if flow.get("closes") else f"mở từ {flow['opens']}")
        if flow.get("season"):
            tags.append(f"chủ nhật chốt mùa: tự đánh lúc {SEASON_FROM}")
        if flow.get("closed"):
            few = len(flow["closed"]) <= 3  # nghỉ nhiều ngày thì ghi các ngày mở cho gọn
            days = flow["closed"] if few else [d for d in range(7) if d not in flow["closed"]]
            tags.append(("nghỉ " if few else "chỉ mở ") + ", ".join("chủ nhật" if d == 6 else f"thứ {d + 2}" for d in days))
        if flow.get("pending"):
            tags.append("đợi bản ghi mẫu")
        elif not flow.get("verified"):
            tags.append("chưa chạy thử trọn vẹn")
        text = flow.get("description", "") + (f"\nLưu ý: {'; '.join(tags)}." if tags else "")
        label(body, text, color=T.MUTED, justify="left", anchor="w", wraplength=WRAP).pack(anchor="w")
        if plan.cost_text(flow):
            cost = label(body, color=T.WAIT, justify="left", anchor="w", wraplength=WRAP)
            cost.pack(anchor="w", pady=(6, 0))
            self.cost_labels[fid] = (cost, flow)
        if flow.get("options"):
            self._build_options(body, flow)
        if flow.get("battles"):
            log = label(body, justify="left", anchor="w", wraplength=WRAP)
            log.pack(anchor="w", pady=(8, 0))
            self.battle_labels[fid] = log
        row = ctk.CTkFrame(body, fg_color="transparent")
        row.pack(anchor="w", pady=(10, 0))
        c["run"] = ctk.CTkButton(row, text="  Chạy mục này", image=T.icon("E768", size=13), height=30,
                                 state="disabled" if flow.get("pending") else "normal", command=lambda: self.run({fid}, anyway=True))
        c["run"].pack(side="left")
        c["error"] = ctk.CTkButton(row, text="  Xem ảnh lỗi", image=T.icon("E7BA", T.BAD, 13), height=30, text_color=T.BAD,
                                   command=lambda: os.startfile(self._error_image(fid)))
        self._show_costs()
        self._show_battles()

    def open_flow(self, flow):
        """Mở tab chứa mục, mở rộng mục đó và cuộn tới nơi."""
        key = plan.section_of(flow)
        self._fill(key)
        self._expand(flow, True)
        self.show(key)

        def scroll():
            page, card = self.pages[key], self.cards[flow["id"]]["card"]
            top = card.winfo_rooty() - page.winfo_rooty()
            page._parent_canvas.yview_moveto(max(0, top - 20) / max(1, page.winfo_height()))
        self.after(80, scroll)

    def _build_options(self, card, flow):
        box = ctk.CTkFrame(card, fg_color="transparent")
        box.pack(anchor="w", pady=(8, 0))
        saved = self.cfg["options"].get(flow["id"], {})
        for i, opt in enumerate(flow["options"]):
            if i % 2 == 0:  # mỗi hàng hai tùy chọn, nhiều hơn thì bị cắt ở mép phải
                row = ctk.CTkFrame(box, fg_color="transparent")
                row.pack(anchor="w", pady=(6 if i else 0, 0))
            ctk.CTkLabel(row, text=opt["label"]).pack(side="left", padx=(0, 6))
            if "range" in opt:
                self._number_entry(row, flow, opt, saved.get(opt["key"]))
                continue
            if "choices" in opt:
                self._check_boxes(row, flow, opt, saved.get(opt["key"]))
                continue
            labels = list(opt["values"])
            menu = ctk.CTkOptionMenu(row, values=labels, width=max(70, 9 * max(map(len, labels)) + 30),
                                     command=lambda label, k=opt["key"], f=flow: self._choose(f, k, label))
            menu.set(saved.get(opt["key"]) if saved.get(opt["key"]) in labels else opt["default"])
            menu.pack(side="left", padx=(0, 14))

    def _check_boxes(self, row, flow, opt, label):
        """Các ô tick; đã đủ số tối đa thì không tick thêm được cho tới khi bỏ bớt."""
        picked = option_value(opt, label)
        boxes = {}

        def update(save=True):
            on = [c for c, box in boxes.items() if box.get()]
            for box in boxes.values():
                box.configure(state="normal" if box.get() or len(on) < opt["max"] else "disabled")
            if save:
                self._choose(flow, opt["key"], on)

        for c in opt["choices"]:
            boxes[c] = box = ctk.CTkCheckBox(row, text=c, width=70, checkbox_width=20, checkbox_height=20, command=update)
            if c in picked:
                box.select()
            box.pack(side="left", padx=(0, 4))
        update(save=False)

    def _number_entry(self, row, flow, opt, label):
        """Ô nhập số; gõ ngoài khoảng cho phép thì tự đưa về số gần nhất khi rời ô."""
        low, high = opt["range"]
        entry = ctk.CTkEntry(row, width=56, justify="center")
        entry.insert(0, str(option_value(opt, label)))
        entry.pack(side="left", padx=(0, 6))
        ctk.CTkLabel(row, text=f"({low}–{high})", text_color=T.MUTED).pack(side="left", padx=(0, 14))

        def save(_=None):
            if entry.get().strip().isdecimal():
                self._choose(flow, opt["key"], str(option_value(opt, entry.get().strip())))

        def tidy(_=None):
            save()
            entry.delete(0, "end")
            entry.insert(0, str(option_value(opt, self.cfg["options"].get(flow["id"], {}).get(opt["key"]))))

        entry.bind("<KeyRelease>", save)
        entry.bind("<FocusOut>", tidy)
        entry.bind("<Return>", tidy)

    def _choose(self, flow, key, label):
        self.cfg["options"].setdefault(flow["id"], {})[key] = label
        config.save(self.cfg)
        self._show_costs()
        self._show_card(flow)

    def _show_state(self):
        self.shown_day = game_day()
        done = State().today()
        for flow in self.flows:
            text = done.get(flow["id"], "")
            # Còn ghi "đang chạy" mà ứng dụng không chạy gì: lần trước bị tắt ngang.
            self.status[flow["id"]] = "đã dừng" if text == "đang chạy" else text
        self._show_costs()
        self._show_battles()

    def _show_battles(self):
        self.battle_stamp = battles.stamp()
        data = battles.load()
        for fid, widget in self.battle_labels.items():
            put(widget, text=battles.text(data, fid))

    def _show_costs(self):
        today = wallet.load()["days"].get(self.shown_day, {})
        for fid, (widget, flow) in self.cost_labels.items():
            plan_text = plan.cost_text(flow, self.cfg["options"].get(fid))
            spent = wallet.spent_text(today.get(fid))
            put(widget, text=plan_text.replace("💎 ", "Kim Cương: ") + (f"\n{spent}" if spent else ""))

    def _toggle(self, flow, on):
        self.cfg["enabled"][flow["id"]] = bool(on)
        config.save(self.cfg)
        self.refresh()

    def _save_privacy(self):
        for key, switch in self.privacy.items():
            self.cfg[key] = bool(switch.get())
        config.save(self.cfg)
        self._show_player()
        if self.cfg["hide_ip"]:  # che cả những dòng đã ghi
            text = self.logbox.get("1.0", "end-1c")
            if IP.search(text):
                self.logbox.configure(state="normal")
                self.logbox.delete("1.0", "end")
                self.logbox.insert("end", IP.sub(HIDDEN, text))
                self.logbox.configure(state="disabled")
            self.recent = deque((IP.sub(HIDDEN, line) for line in self.recent), maxlen=self.recent.maxlen)
            journal.rewrite(lambda text: IP.sub(HIDDEN, text))
        self.refresh()

    def _save_settings(self):
        inst = self.inst_entry.get().strip()
        if inst.isdigit():
            self.cfg["instance"] = inst
        self.cfg["allow_spend"] = bool(self.spend.get())
        self.cfg["background"] = bool(self.background.get())
        self.cfg["auto_update"] = bool(self.auto_update.get())
        for key, switch in self.after_run.items():
            self.cfg[key] = bool(switch.get())
        self.cfg["speed"] = self.speed.get() or self.cfg["speed"]
        self.cfg["theme"] = self.theme.get() or self.cfg["theme"]
        config.save(self.cfg)
        self.refresh()

    def _save_autostart(self):
        try:
            autostart.switch(bool(self.autostart.get()))
        except OSError as e:
            self.log(f"Không đổi được cài đặt khởi động cùng Windows: {e.strerror}")
        self.autostart.select() if autostart.enabled() else self.autostart.deselect()

    # ---- chạy -------------------------------------------------------------
    @property
    def busy(self):
        # Chỉ hết bận khi đã xử lý sự kiện "idle": luồng vừa tắt mà chạy lượt mới ngay thì "idle" cũ sẽ xóa nhầm lượt mới.
        return self.worker is not None

    def run_all(self, auto=None):
        """auto: tên lịch đang tới giờ ("ngay", "tham_hiem"), None là người dùng bấm."""
        flows, held = self.enabled(), []
        if auto:
            flows, held = plan.hold_back(schedule.pick(self.cfg, flows, auto), State().today())
        for f in held:
            self.log(f"Không tự chạy lại {f['name']}: lần trước chưa xong trọn vẹn và có thể đã tốn Kim Cương. "
                     "Hãy xem trong game rồi bấm chạy nếu cần.")
        self.run({f["id"] for f in flows}, force=False if auto else None)

    def run_section(self, key):
        self.run({f["id"] for f in self.flows if plan.section_of(f) == key})

    def explore(self):
        """Nút Tự động thám hiểm: chạy mọi mục của tab Thám Hiểm, kể cả chưa tick hoặc hôm nay đã chạy."""
        self.run({f["id"] for f in self.flows if plan.section_of(f) == "tham_hiem"}, anyway=True, force=True)

    def run(self, ids=(), resume=False, force=None, again=(), anyway=False):
        """Chạy các mục đang bật trong 'ids'. resume: chạy nốt lượt vừa bị ngắt. again: mục phải làm lại dù đã xong.
        anyway: người dùng bấm đích danh mục này nên chạy cả khi chưa tick."""
        if self.busy:
            return
        ids = self.last_ids if resume else set(ids)
        self._close_popup()
        self._cancel_shutdown()
        if not resume:
            self.session_done, self.half, self.last_anyway = set(), {}, anyway
            if anyway:  # bấm đích danh thì vẫn chạy dù trước đó đã bảo bỏ qua
                self.control.dropped -= ids
        if self.recorder:
            self.log("Đang ghi mẫu, hãy dừng ghi trước.")
            return
        flows = self._chosen(ids)
        if not flows:
            self.log("Chưa chọn mục nào.")
            return
        if not resume:
            force = bool(self.force.get()) if force is None else force
            self.last_force, self.last_again = force, set(again)
        elif self.run_info:
            done = [f for f in flows if f["id"] in self.session_done]
            flows = done + plan.resume_order([f for f in flows if f not in done], self.run_info["status"])
        self.last_ids = ids
        self.paused = False
        flows = [{**f, "repeat": True} if f["id"] in self.last_again else f for f in flows]
        self.run_ids = [f["id"] for f in flows if f["id"] not in self.session_done]
        self.running = self.battle = None
        self.hide_eva, self.stopping, self.skipping = False, "", None
        self.run_start = time.monotonic()
        if not (resume and self.run_info):
            self.run_info = {"start": datetime.now().isoformat(timespec="minutes"), "seconds": 0, "finished": False, "status": {}}
        self.control.reset()
        self.touched = False
        self.worker = threading.Thread(target=self._work, daemon=True, args=(
            flows, copy.deepcopy(self.cfg), self.last_force, set(self.session_done), dict(self.half)))
        self.worker.start()
        self.refresh()

    def _chosen(self, ids):
        return [f for f in self.flows if f["id"] in ids and not f.get("pending")
                and (self.last_anyway or config.is_enabled(self.cfg, f))]

    def _left(self):
        """Các mục của lượt vừa dừng còn chưa xong."""
        return self._chosen(self.last_ids - self.session_done - self.control.dropped)

    def _work(self, flows, cfg, force, skip, half):
        watch = meter = bot = None
        finished = False
        spends = {f["id"] for f in flows if f.get("spends")}

        def on_status(fid, st):
            # Ghi ngay ra đĩa: lỡ tắt máy giữa chừng thì lượt tự chạy sau vẫn biết mục này có thể đã tốn Kim Cương.
            if fid in spends and st == "đang chạy":
                meter.start(fid)  # đo trước khi ghi "đang chạy": dừng ở đây thì chưa tốn gì
            if fid in spends and st in plan.UNSURE:
                State().mark(fid, st)
            if st in ("xong", "lỗi", "đã dừng"):
                meter.finish(fid, st)
            self.events.put(("status", fid, st))

        try:
            bot = Bot(Device(cfg["instance"]), log=self.log, stop=self.control, **config.pace(cfg))
            bot.progress = half
            bot.auto_lixi = any(f["id"] == "li_xi_hoi" and config.is_enabled(cfg, f) for f in load_flows())
            bot.on_report = lambda done, total: self.events.put(("report", done, total))
            bot.close_manager = cfg["close_manager"]
            meter = wallet.Meter(bot)
            bot.ensure_ready()
            watch = TouchWatch(bot.dev, self._on_touch)
            run_flows(bot, flows, allow_spend=cfg["allow_spend"], force=force, options=cfg["options"], skip=skip,
                      on_status=on_status)
            meter.read()
            finished = True
            self.log("Hoàn tất.")
        except Stopped:
            self.log("Đã dừng.")
        except Exception as e:
            self.log(f"✖ {e}")
        finally:
            if watch:
                watch.close()
            if bot and bot.launched:
                self.launched = (cfg["instance"], bot.launched)
            if finished and cfg["close_device"]:
                self._close_device(bot.dev)
            self.events.put(("idle", finished, dict(bot.progress) if bot else {}))

    def _close_device(self, dev):
        """Chạy ở luồng làm việc, khi còn "bận": lượt mới không chen được vào lúc máy ảo đang tắt."""
        try:
            # So cả pid: người dùng đã tắt rồi tự mở lại thì đó là máy ảo của họ, không được tắt.
            if self.launched != (dev.instance, dev.mumu_info().get("pid")):
                return
            self.log("Tắt Android device do ứng dụng mở...")
            dev.shutdown_mumu()
            end = time.monotonic() + 30
            while dev.mumu_info().get("is_process_started") and time.monotonic() < end:
                time.sleep(1)
            self.launched = None
        except Exception as e:
            self.log(f"✖ Không tắt được Android device: {e}")

    # ---- tắt máy ------------------------------------------------------------
    def _other_windows(self):
        ours = [self.launched[1]] if self.launched else []  # máy ảo do ứng dụng mở không giữ máy tính lại
        return power.others(ours)

    def _plan_shutdown(self):
        """Vừa xong một lượt: đủ điều kiện thì đếm ngược tắt máy."""
        now = datetime.now()
        coming = schedule.next_run(self.cfg, now)
        if self.due or self.recorder or self.waiting and schedule.any_on(self.cfg):
            self.log("Chưa tắt máy: còn việc đang đợi.")
        elif coming and coming[0] - now < timedelta(minutes=15):
            self.log(f"Chưa tắt máy: sắp tới lịch chạy lúc {coming[0]:%H:%M}.")
        elif busy := self._other_windows():
            self.log(f"Không tắt máy vì còn cửa sổ đang mở: {', '.join(busy)}.")
        else:
            self._show_shutdown(coming)

    def _show_shutdown(self, coming):
        self._cancel_shutdown()
        self.power_popup = w = Popup(self)
        w.title(NAME)
        self.after(300, lambda: w.winfo_exists() and w.iconbitmap(str(T.app_icon())))
        w.geometry(f"440x190+{self.winfo_screenwidth() // 2 - 220}+{self.winfo_screenheight() // 2 - 95}")
        w.resizable(False, False)
        w.attributes("-topmost", True)
        ctk.CTkLabel(w, text="Sắp tắt máy", font=(T.HEAD, 18, "bold")).pack(pady=(18, 4))
        self.power_text = ctk.CTkLabel(w, text="")
        self.power_text.pack()
        ctk.CTkLabel(w, text=f"Lịch kế tiếp lúc {coming[0]:%H:%M} sẽ không chạy nếu máy đang tắt." if coming else "").pack()
        ctk.CTkButton(w, text="Hủy tắt máy", width=140, fg_color=T.ACCENT, hover_color=T.ACCENT_HOVER, text_color=T.ON,
                      command=lambda: (self._cancel_shutdown(), self.log("Đã hủy tắt máy."))).pack(pady=10)
        w.protocol("WM_DELETE_WINDOW", lambda: (self._cancel_shutdown(), self.log("Đã hủy tắt máy.")))
        self.power_left = COUNTDOWN + 1
        self._count_down(w)

    def _count_down(self, popup):
        if popup is not self.power_popup:  # đã hủy
            return
        self.power_left -= 1
        if self.power_left > 0:
            self.power_text.configure(text=f"Đã xong việc. Máy tính sẽ tắt sau {self.power_left} giây.")
            self.after(1000, lambda: self._count_down(popup))
            return
        self._cancel_shutdown()
        if busy := self._other_windows():  # mở thêm trong lúc đếm ngược
            self.log(f"Không tắt máy vì còn cửa sổ đang mở: {', '.join(busy)}.")
            return
        try:
            power.shutdown()
        except Exception as e:
            self.log(f"✖ Không tắt được máy: {e}")

    def _cancel_shutdown(self):
        if self.power_popup:
            self.power_popup.destroy()
            self.power_popup = None

    def _on_touch(self):
        """Gọi từ luồng theo dõi: dừng ngay, rồi nhờ luồng giao diện hiện thông báo."""
        self.touched = True
        self.control.stop()
        self.events.put(("touched",))

    def _show_popup(self):
        self._close_popup()
        self.popup = w = Popup(self)
        w.title(NAME)
        self.after(300, lambda: w.winfo_exists() and w.iconbitmap(str(T.app_icon())))
        w.geometry(f"440x190+{self.winfo_screenwidth() // 2 - 220}+{self.winfo_screenheight() // 2 - 95}")
        w.resizable(False, False)
        w.attributes("-topmost", True)  # cửa sổ MuMu đang ở trước
        ctk.CTkLabel(w, text="Đang tạm dừng", font=(T.HEAD, 18, "bold")).pack(pady=(18, 4))
        ctk.CTkLabel(w, text="Bạn vừa chạm vào màn hình game.\nTiếp tục sẽ đi tiếp từ mục đang dở. Tạm dừng thì ứng dụng đứng yên,\nbấm Chạy tiếp trong ứng dụng khi bạn sẵn sàng.").pack()
        row = ctk.CTkFrame(w, fg_color="transparent")
        row.pack(pady=14)
        self.resume_btn = ctk.CTkButton(row, text="Tiếp tục", width=120, fg_color=T.ACCENT, hover_color=T.ACCENT_HOVER, text_color=T.ON,
                                        command=lambda: self.run(resume=True))
        self.resume_btn.configure(state="disabled" if self.busy else "normal")
        self.resume_btn.pack(side="left", padx=6)
        ctk.CTkButton(row, text="Tạm dừng", width=120, command=self._close_popup).pack(side="left", padx=6)
        w.protocol("WM_DELETE_WINDOW", self._close_popup)

    @property
    def resting(self):
        """Người dùng đang tự thao tác trong game: không lịch hay sự kiện nào được tự chạy chen vào."""
        return bool(self.popup) or self.touched and self.paused

    def _close_popup(self):
        if self.popup:
            self.popup.destroy()
            self.popup = None

    def stop(self):
        self.control.stop()
        self.stopping = "now"
        self.log("Đang dừng... Bấm Chạy tiếp để đi tiếp từ mục đang dở.")
        self.refresh()

    def give_up(self):
        """Dừng hẳn: bỏ lượt đang dở, không chạy tiếp nữa. Mục đã xong vẫn được nhớ."""
        self._close_popup()
        self.quitting = self.busy  # luồng chạy chưa kịp tắt thì bỏ lượt ngay khi nó tắt
        if self.busy:
            self.control.stop()
            self.stopping = "now"
        self.paused = False
        self.control.dropped.clear()
        self.log("Đã dừng hẳn lượt này.")
        self.refresh()

    def finish(self):
        self.control.finish()
        self.stopping = "after"
        self.log("Sẽ dừng khi xong trận hoặc mục đang làm.")
        self.refresh()

    def skip(self):
        if self.fighting and not self.stopping:
            self._skip_running()

    def _skip_running(self):
        """Mục của EVA đánh nốt trận đang dở rồi mới sang mục kế; mục khác ngắt ngay."""
        gentle = plan.is_eva(self.running_flow)
        self.log("Bỏ qua mục này sau khi xong trận đang đánh." if gentle else f"Bỏ qua {plan.short(self.running_flow)}, sang mục kế.")
        self.skipping = self.running
        self.control.dropped.add(self.running)
        self.control.skip(gentle=gentle)

    def can_drop(self, fid):
        """Mục trong danh sách chạy còn bỏ qua (hoặc bỏ lệnh bỏ qua) được không."""
        if self.busy and fid == self.running:
            return not self.stopping and fid not in self.control.dropped
        if (self.busy or self.paused) and (fid not in self.run_ids or fid in self.session_done):
            return False
        return self.status.get(fid) != "xong" or bool(self.force.get()) or fid in self.control.dropped

    def toggle_drop(self, fid):
        """Nút bỏ qua trên từng hàng của danh sách chạy: chỉ tác dụng cho lượt này (hoặc lượt sắp chạy)."""
        if not self.can_drop(fid):
            return
        if self.busy and fid == self.running:
            self._skip_running()
        elif fid in self.control.dropped:
            self.control.dropped.discard(fid)
        else:
            self.control.dropped.add(fid)
        self.refresh()

    # ---- ghi mẫu ----------------------------------------------------------
    def toggle_record(self):
        if self.rec_switching:
            return
        self.rec_switching = True
        self.rec_btn.configure(state="disabled", text="Chờ chút...")
        if self.recorder:
            threading.Thread(target=self._record_stop, daemon=True).start()
        elif self.busy:
            self.log("Đang chạy daily, hãy dừng trước khi ghi.")
            self.events.put(("record",))
        else:
            threading.Thread(target=self._record_start, args=(self.cfg["instance"],), daemon=True).start()

    def _record_start(self, instance):
        try:
            dev = Device(instance)
            dev.connect()
            dev.check_resolution(dev.screenshot())
            rec = Recorder(dev, log=self.log)
            rec.start()
            self.recorder = rec
        except Exception as e:
            self.log(f"✖ Không ghi được: {e}")
        self.events.put(("record",))

    def _record_stop(self):
        try:
            self.recorder.stop()
        except Exception as e:
            self.log(f"✖ {e}")
        self.recorder = None
        self.events.put(("record",))

    def mark(self):
        if self.recorder:
            self.recorder.mark(self.label_box.get().strip() or "Mục khác")

    def _open_recordings(self):
        folder = DATA / "recordings"
        folder.mkdir(parents=True, exist_ok=True)
        os.startfile(folder)

    # ---- vòng lặp giao diện -----------------------------------------------
    def log(self, text):
        text = IP.sub(HIDDEN, text) if self.cfg["hide_ip"] else text
        journal.write(text)  # ghi ngay ở đây: máy có thể tắt trước khi giao diện kịp hiện dòng này
        self.events.put(("log", text))

    def report_callback_exception(self, *error):
        """Lỗi trong giao diện: ghi lại rồi chạy tiếp, vì pythonw không có chỗ in ra."""
        DATA.mkdir(parents=True, exist_ok=True)
        (DATA / "crash.log").write_text("".join(traceback.format_exception(*error)), encoding="utf-8")
        self.log(f"✖ Lỗi giao diện: {error[1]}. Chi tiết trong data/crash.log")

    # Hai vòng lặp dưới hẹn lần sau trong "finally": một lỗi vẽ không được làm đứng nhật ký hay lịch hẹn.
    def _pump(self):
        try:
            while True:
                self._handle(*self.events.get_nowait())
        except queue.Empty:
            pass
        finally:
            self.after(100, self._pump)

    def _handle(self, kind, *args):
        if kind == "log":
            self.recent.append(args[0].strip())
            self.logbox.configure(state="normal")
            self.logbox.insert("end", f"{datetime.now():%H:%M:%S}  {args[0]}\n")
            self.logbox.see("end")
            self.logbox.configure(state="disabled")
            if self.busy:
                put(self.bar_text, text=self.recent[-1])
                if self.fighting and self.current == "tong_quan":
                    self.pages["tong_quan"].refresh_side()
        elif kind == "report":
            self.battle = args
            self.refresh()
        elif kind == "status":
            fid, st = args
            self.status[fid] = self.run_info["status"][fid] = st
            if st == "đang chạy":
                self.running, self.battle, self.flow_start = fid, None, time.monotonic()
                if fid in self.control.dropped:  # bấm bỏ qua đúng lúc mục này vừa bắt đầu
                    self._skip_running()
            if st == "xong" or st == "đã dừng" and fid == self.skipping:  # đã bảo bỏ qua thì Chạy tiếp cũng không làm
                self.session_done.add(fid)
            (self.waiting.add if st == WAITING else self.waiting.discard)(fid)
            self.refresh()
        elif kind == "touched":
            self.log("Bạn chạm vào màn hình game nên ứng dụng tạm dừng.")
            if self.busy:
                self.stopping = "now"
            self._show_popup()
            self.refresh()
        elif kind == "idle":
            if self.popup:
                self.resume_btn.configure(state="normal")
            self.worker, self.running, self.battle, self.stopping = None, None, None, ""
            finished, progress = args
            self.half = progress if progress.get("flow") in plan.COMBAT else {}
            self.paused = not finished and not self.quitting and bool(self._left())
            self.quitting = False
            if not self.paused:
                self.control.dropped -= set(self.run_ids)  # chỉ có tác dụng cho một lượt
            if not self.paused:  # chạm đúng lúc lượt vừa xong: không còn gì để tiếp tục
                self._close_popup()
            self.history = history.sync()
            self.run_info["seconds"] += time.monotonic() - self.run_start
            self.run_info["finished"] = finished
            self.last_run = self.run_info
            history.save_run(self.run_info)
            self._show_costs()
            self.refresh()
            if finished and not self.paused and self.cfg["shutdown_pc"]:
                self._plan_shutdown()
        elif kind == "tray":
            # Hẹn sang lượt sau: thoát ngay tại đây thì vòng _pump còn chạy trên cửa sổ đã hủy.
            self.after_idle(self._quit if args[0] == "quit" else self._show_window)
        elif kind == "update":
            self._update_said(*args)
        elif kind == "record":
            self.rec_switching = False
            on = self.recorder is not None
            self.rec_btn.configure(state="normal", text="Dừng ghi" if on else "Bắt đầu ghi")
            self.mark_btn.configure(state="normal" if on else "disabled")

    def _tick(self):
        try:
            self._every_second()
        finally:
            self.after(1000, self._tick)

    def _every_second(self):
        for line in store.take_notes():
            self.log(line)
        rec = self.recorder
        put(self.rec_info, text=f"Đang ghi: {rec.count} thao tác, mục: {rec.label or '(chưa đánh dấu)'}" if rec else "Chưa ghi")
        if self.shown_day != game_day() and not self.busy:
            if self.paused:  # sang ngày mới thì chạy lại từ đầu, không chạy nốt lượt hôm qua
                self.paused = False
            self._show_state()
            self.refresh()
        if self.player_stamp != player.stamp():
            self._show_player()
            self.refresh()
        if self.battle_stamp != battles.stamp():
            self._show_battles()
        if self.current == "tong_quan":
            self.pages["tong_quan"].refresh_clock()
        self._check_timed()  # trước lịch hằng ngày: lịch 20:00 trùng giờ thì sự kiện ngắn đi trước
        self._check_schedule(datetime.now())
        self._check_season()
        self._check_update()
        # Lịch chạy sớm hơn giờ mở (vd. Giải Đấu 10:00): tới giờ thì làm nốt mục đó và nhận thưởng.
        if schedule.any_on(self.cfg) and self.waiting and not self.busy and not self.recorder and not self.resting:
            ready = {f["id"] for f in self.flows if f["id"] in self.waiting and is_open(f)}
            if ready:
                self.waiting -= ready
                self.log("Tới giờ mở, làm nốt các mục còn đợi.")
                self.run(ready | {"tin_chi"}, force=False, again={"tin_chi"})  # nhận nốt Tín Chỉ của các mục vừa làm

    def _check_timed(self):
        """Sự kiện chỉ mở ít phút ("auto" và "closes"): tới giờ thì tự vào, kể cả khi không bật tự chạy hằng ngày."""
        if self.busy or self.recorder or self.resting:
            return
        done = State().today()
        ready = {f["id"] for f in self.flows if f.get("auto") and is_live(f) and config.is_enabled(self.cfg, f)
                 and done.get(f["id"]) != "xong" and (f["id"], game_day()) not in self.auto_done}
        if ready:
            self.auto_done |= {(fid, game_day()) for fid in ready}
            self.log("Tới giờ sự kiện, tự tham gia.")
            self.run(ready, force=False)

    def _check_season(self):
        """Phút cuối mùa thì tự đánh nốt, kể cả khi không bật tự chạy hằng ngày. Mỗi mùa chỉ thử một lần."""
        if not in_season_final() or self.busy or self.recorder or self.resting or ("mùa", game_day()) in self.auto_done:
            return
        self.auto_done.add(("mùa", game_day()))
        done = State().today()
        ready = {f["id"] for f in self.flows if f.get("season") and config.is_enabled(self.cfg, f) and done.get(f["id"]) != "xong"}
        if ready:
            self.log("Sắp hết mùa giải, tự đánh Đối Kháng Vô Song.")
            self.run(ready, force=False)

    def _check_schedule(self, now):
        self.due = [key for key in self.due if schedule.times(self.cfg, key)]  # lịch vừa bị tắt thì thôi
        for key in schedule.due(self.cfg, now):
            stamp = (key, now.date(), f"{now:%H:%M}")
            if stamp not in self.auto_done:
                self.auto_done.add(stamp)
                if key not in self.due:
                    self.due.append(key)
        new, ready = self.catch_up.check(self.cfg, now, self.due)
        for key in new:
            self.log(f"Đã lỡ lịch {schedule.NAMES[key]} lúc {self.catch_up.late[key][0]:%H:%M}, sẽ chạy bù lúc {self.catch_up.at(self.cfg, key):%H:%M}."
                     if key not in ready else f"Đã lỡ lịch {schedule.NAMES[key]}, chạy bù ngay.")
        self.due += ready
        if new or ready:
            self.refresh()
        if self.due and not self.busy and not self.recorder and not self.resting:
            key = self.due.pop(0)
            self.log(f"Đến giờ tự chạy: {schedule.NAMES[key]}.")
            self.run_all(auto=key)

    # ---- cập nhật -------------------------------------------------------------
    def _update_click(self):
        if not self.updater.ready:
            self.update_btn.configure(state="disabled")
            self.updater.start()
        elif self.busy or self.recorder:
            put(self.update_info, text="Đang chạy dở. Bản mới sẽ được cài khi xong, hoặc hãy dừng rồi bấm lại.", text_color=T.BAD)
        else:
            self._restart("gui")

    def _update_said(self, state, text):
        """state: "đang" (còn làm), "xong" (đã tải, đợi cài), "nghỉ" (không có gì mới), "lỗi"."""
        put(self.update_info, text=text, text_color=T.BAD if state == "lỗi" else T.TEXT)
        self.update_btn.configure(state="disabled" if state == "đang" else "normal",
                                  text="Khởi động lại để cập nhật" if state == "xong" else "Kiểm tra ngay")
        if state in ("xong", "lỗi"):
            self.log(text)
        if state == "lỗi":
            self.next_check = min(self.next_check, time.monotonic() + update.RETRY)
        if state == "xong" and self.tray and self.state() != "withdrawn":  # đang ẩn thì sắp tự cài, cài xong mới báo
            self.tray.notify(f"Đã tải bản {self.updater.ready}. Vào Cài Đặt, Phiên bản để cài ngay, hoặc cứ thoát khi dùng xong.")

    def _check_update(self):
        if not (FROZEN and self.cfg["auto_update"]):
            return
        if self.updater.ready:
            if self._can_restart(datetime.now()):
                self._restart("nen")
        elif time.monotonic() > self.next_check and not self.busy:  # đang chạy thì nhường mạng và CPU cho game
            self.next_check = time.monotonic() + update.EVERY
            self.updater.start()

    def _can_restart(self, now):
        """Đang ẩn, rảnh, và không có gì chỉ nhớ trong bộ nhớ: lượt tạm dừng, mục đợi giờ mở, lịch sắp tới."""
        coming = schedule.next_run(self.cfg, now)
        return (self.state() == "withdrawn" and not (self.busy or self.recorder or self.resting or self.paused or self.due or self.power_popup
                                                      or self.waiting or self.catch_up.late)
                and not schedule.due(self.cfg, now) and not (coming and coming[0] - now < timedelta(minutes=3)))

    def _restart(self, command):
        self.restart = command
        self.after_idle(self._quit)

    # ---- khay hệ thống ------------------------------------------------------
    def start_tray(self, hidden=False):
        self.tray = tray.Tray(NAME, T.app_icon(), on_show=lambda: self.events.put(("tray", "show")),
                              on_quit=lambda: self.events.put(("tray", "quit")))
        if hidden and self.tray.hwnd:
            self.withdraw()

    def _show_window(self):
        self.deiconify()
        self.lift()
        self.focus_force()

    def _close(self):
        """Bấm X: ẩn xuống khay nếu đang bật chạy nền, không thì thoát."""
        if not (self.cfg["background"] and self.tray and self.tray.hwnd):
            self._quit()
            return
        self._save_settings()
        self._save_schedules()
        self.withdraw()
        if not self.told:
            self.told = True
            self.tray.notify("Ứng dụng vẫn chạy nền để giữ lịch hẹn. Chuột phải vào biểu tượng này để thoát hẳn.")

    def _quit(self):
        self.control.stop()
        if self.recorder:
            self.recorder.stop()
        self._save_settings()
        self._save_schedules()
        if self.tray:
            self.tray.close()
        self.destroy()
        self.updater.finish(self.restart)
