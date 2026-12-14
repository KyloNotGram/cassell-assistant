"""Trang Tổng Quan: khung chào, bốn ô số liệu, hoạt động hôm nay, danh sách chạy, lần chạy trước và lối tắt.

Trang chỉ đọc trạng thái của App rồi vẽ; các nút gọi lại hàm của App. Có hai bộ nội dung: bình thường (Norma)
và đang đánh trận (EVA, khi app.fighting).
"""
import time
from datetime import datetime

import customtkinter as ctk

from . import battles, events, plan, schedule, theme as T, wallet
from .bot import CLOSED, MISSED, WAITING, opens_at
from .widgets import Line, Row, Tile, Tip, label, link, put

PILLS = {"xong": ("Xong", T.OK), "lỗi": ("Lỗi", T.BAD), "đang chạy": ("Đang chạy", T.ACCENT), "đã dừng": ("Đã dừng", T.WAIT),
         "bỏ qua": ("Bỏ qua", T.MUTED), CLOSED: ("Nghỉ hôm nay", T.MUTED), MISSED: ("Đã qua giờ", T.MUTED), "": ("Chưa chạy", T.MUTED)}
COMBAT_ICON, DEFAULT_ICON = "E7C1", "E9D5"


def number(n):
    return f"{n:,}".replace(",", ".")


def spell(seconds):
    return f"{round(seconds / 60)} phút" if seconds >= 60 else "dưới 1 phút"


def pill(app, flow):
    """(chữ, màu) cho ô trạng thái của một mục."""
    state = app.status.get(flow["id"], "")
    if flow["id"] in app.control.dropped and state != "xong":
        return ("Đang bỏ qua" if state == "đang chạy" else "Bỏ qua" if state in ("bỏ qua", "lỗi") else "Sẽ bỏ qua"), T.MUTED
    if state == "đang chạy" and app.battle:
        done, total = app.battle
        return (f"Lượt {min(done + 1, total)}/{total}" if total else f"Xong {done} trận"), T.ACCENT
    if state == WAITING:
        return f"Chờ {opens_at(flow)}", T.WAIT
    return PILLS.get(state, (state, T.MUTED))


def flow_icon(flow):
    if plan.is_combat(flow):
        return COMBAT_ICON
    return next((s.icon for s in plan.SECTIONS if s.key == plan.section_of(flow)), DEFAULT_ICON)


class Overview(ctk.CTkFrame):
    def __init__(self, parent, app):
        super().__init__(parent, fg_color="transparent", corner_radius=0)
        self.app = app
        self.rows, self.shape, self.at = {}, None, None
        self.actions, self.minute = (), ""
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)
        self._build_hero()
        tiles = ctk.CTkFrame(self, fg_color="transparent")
        tiles.grid(row=1, column=0, sticky="ew", pady=12)
        self.tiles = []
        for i in range(4):
            tiles.grid_columnconfigure(i, weight=1, uniform="tile")
            self.tiles.append(Tile(tiles))
            self.tiles[i].grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 6, 0 if i == 3 else 6))
        low = ctk.CTkFrame(self, fg_color="transparent")
        low.grid(row=2, column=0, sticky="nsew")
        low.grid_columnconfigure(0, weight=1)
        low.grid_rowconfigure(1, weight=1)
        self._build_today(low)
        self._build_list(low)
        self._build_side(low)

    # ---- dựng ---------------------------------------------------------------
    def _build_hero(self):
        hero = ctk.CTkFrame(self, fg_color=T.HERO, corner_radius=10, height=188)
        hero.grid(row=0, column=0, sticky="ew")
        hero.pack_propagate(False)
        ctk.CTkLabel(hero, text="", image=T.banner()).place(relx=1, x=0, y=0, anchor="ne")
        self.state = label(hero, size=12, fg_color=T.BG, corner_radius=12, height=24, image=T.dot(), compound="left")
        self.state.pack(anchor="w", padx=24, pady=(18, 0))
        self.title = label(hero, size=25, bold=True, head=True, height=34)
        self.title.pack(anchor="w", padx=24, pady=(6, 0))
        self.about = label(hero, color=T.MUTED, height=20)
        self.about.pack(anchor="w", padx=24)
        row = ctk.CTkFrame(hero, fg_color="transparent")
        row.pack(anchor="w", padx=24, pady=(14, 0))
        self.app.make_controls(row)

    def _build_today(self, low):
        """Dải nhỏ: hôm nay có những Lối Chơi Hạn Giờ nào."""
        card = ctk.CTkFrame(low)
        card.grid(row=0, column=0, sticky="ew", padx=(0, 12), pady=(0, 12))
        self.day = label(card, bold=True, head=True, justify="left", height=36)
        self.day.grid(row=0, column=0, padx=(14, 12), pady=8)
        self.today = []
        for i in range(events.MOST):
            card.grid_columnconfigure(i + 1, weight=1, uniform="event")
            name = label(card, size=12, bold=True, anchor="w", width=10, height=18)
            name.grid(row=0, column=i + 1, sticky="new", padx=(0, 6), pady=(8, 0))
            time_ = label(card, size=11, anchor="w", width=10, height=18)
            time_.grid(row=0, column=i + 1, sticky="sew", padx=(0, 6), pady=(0, 8))
            self.today.append((name, time_))

    def _build_list(self, low):
        card = ctk.CTkFrame(low)
        card.grid(row=1, column=0, sticky="nsew", padx=(0, 12))
        head = ctk.CTkFrame(card, fg_color="transparent")
        head.pack(fill="x", padx=14, pady=(10, 4))
        self.list_title = label(head, size=15, bold=True, head=True)
        self.list_title.pack(side="left")
        self.list_about = label(head, size=12, color=T.MUTED)
        self.list_about.pack(side="left", padx=10)
        self.again = ctk.CTkButton(head, text="", width=32, height=28, command=self._toggle_again)
        self.again.pack(side="right")
        Tip(self.again, "Chạy lại mục đã xong")
        self.box = ctk.CTkScrollableFrame(card, fg_color="transparent", corner_radius=0)
        self.box.pack(fill="both", expand=True, padx=(6, 2), pady=(0, 8))
        self.empty = label(self.box, "Chưa bật mục nào. Mở các tab bên trái rồi tick mục bạn muốn chạy.", color=T.MUTED)

    def _build_side(self, low):
        side = ctk.CTkFrame(low, fg_color="transparent", width=290)
        side.grid(row=0, column=1, rowspan=2, sticky="ns")
        side.pack_propagate(False)
        card = ctk.CTkFrame(side)
        card.pack(fill="x")
        head = ctk.CTkFrame(card, fg_color="transparent")
        head.pack(fill="x", padx=14, pady=(10, 0))
        self.run_title = label(head, size=15, bold=True, head=True)
        self.run_title.pack(side="left")
        link(head, "Xem nhật ký", lambda: self.app.show("nhat_ky")).pack(side="right")
        self.run_about = label(card, size=12, color=T.MUTED, anchor="w", width=10, height=20)
        self.run_about.pack(fill="x", padx=14)
        self.lines = []
        for i in range(4):
            row = ctk.CTkFrame(card, fg_color="transparent")
            row.pack(fill="x", padx=14, pady=(4 if i == 0 else 0, 8 if i == 3 else 0))
            right = label(row, color=T.MUTED, height=22, width=0)
            right.pack(side="right")
            left = label(row, anchor="w", width=10, height=22)
            left.pack(side="left", fill="x", expand=True)
            self.lines.append((left, right))
        card = ctk.CTkFrame(side)
        card.pack(fill="x", pady=(12, 0))
        self.short_title = label(card, size=15, bold=True, head=True)
        self.short_title.pack(anchor="w", padx=14, pady=(10, 4))
        self.shortcuts = []
        for i in range(3):
            button = ctk.CTkButton(card, height=32, font=(T.BODY, 13), command=lambda i=i: self.actions[i]())
            button.pack(fill="x", padx=14, pady=(0, 12 if i == 2 else 6))
            self.shortcuts.append(button)

    # ---- vẽ lại -------------------------------------------------------------
    def refresh(self):
        info = self.app.controls()
        put(self.state, text="  " + info["state"])
        put(self.title, text=info["title"])
        put(self.about, text=info["about"])
        self._refresh_tiles()
        self._refresh_today()
        self._refresh_list()
        self.refresh_side()

    def _refresh_tiles(self):
        app, now = self.app, datetime.now()
        money = wallet.load()
        last = money["last"]
        stamina = last.get("the_luc") or None
        tile = ("E945", "Thể Lực", "Chưa đọc", "", None)
        if stamina:
            tile = ("E945", "Thể Lực", number(stamina[0]), f"/ {stamina[1]}", stamina[0] / max(1, stamina[1]))
        if app.fighting:
            flow = app.running_flow
            done, total = app.battle or (0, None)
            if total:
                self.tiles[0].set(COMBAT_ICON, "Lượt đang đánh", str(min(done + 1, total)), f"/ {total}", done / total, plan.short(flow))
            else:
                self.tiles[0].set(COMBAT_ICON, "Trận đã xong", str(done), "", None, plan.short(flow))
            self.tiles[1].set("E8FB", "Thắng hôm nay", str(battles.wins(battles.load(), app.shown_day)), "trận", None,
                              "Đối Kháng Hội, Sóng Gió, Thám Hiểm")
            self.refresh_clock()
            self.tiles[3].set(*tile, "Đọc ở sảnh ở lần chạy gần nhất")
            return
        on = app.enabled()
        done = sum(app.status.get(f["id"]) == "xong" for f in on)
        bad = sum(app.status.get(f["id"]) == "lỗi" for f in on)
        left = len(on) - done
        self.tiles[0].set(*tile, f"Đủ cho {stamina[0] // 5} lượt càn quét" if stamina else "Đọc ở sảnh mỗi khi chạy")
        self.tiles[1].set("E9D5", "Hôm nay", str(done), f"/ {len(on)} mục", done / len(on) if on else 0,
                          (f"Còn {left} mục" if left else "Đã xong hết") + (f", trong đó {bad} mục lỗi" if bad else ""))
        today = money["days"].get(app.shown_day, {})
        spent = sum(n or 0 for runs in today.values() for n in runs)
        most = sum(plan.cost(f, app.cfg["options"].get(f["id"])) for f in on)
        have = last.get("kim_cuong")
        self.tiles[2].set("E8C7", "Kim Cương đã tiêu", number(spent), f"/ {number(most)} dự kiến" if most else "",
                          spent / most if most else None,
                          f"Đang có {wallet.amount('kim_cuong', have)}" if have is not None else "Chưa đọc số dư")
        found = schedule.next_run(app.cfg, now)
        late = min(((app.catch_up.at(app.cfg, k), k) for k in app.catch_up.late), default=None)
        if late and (not found or late[0] < found[0]):
            self.tiles[3].set("E823", "Lượt hẹn kế tiếp", f"{late[0]:%H:%M}", "", None, f"Chạy bù lịch {schedule.NAMES[late[1]]}")
        elif found:
            days = (found[0].date() - now.date()).days
            day = {0: "Hôm nay", 1: "Ngày mai"}.get(days, f"{found[0]:%d/%m}")
            self.tiles[3].set("E823", "Lượt hẹn kế tiếp", f"{found[0]:%H:%M}", "", None, f"{day}, lịch {schedule.NAMES[found[1]]}")
        else:
            self.tiles[3].set("E823", "Lượt hẹn kế tiếp", "Chưa đặt", "", None, "Bật trong tab Lịch Hẹn")

    def _refresh_today(self):
        self.minute = f"{datetime.now():%H:%M}"
        put(self.day, text="Hôm nay\n" + events.day_name())
        colors = {events.LIVE: T.OK, events.SOON: T.WAIT, events.OVER: T.MUTED}
        found = events.today()
        for i, (name, time_) in enumerate(self.today):
            if i < len(found):
                title, hours, state = found[i]
                put(name, text=title, text_color=T.MUTED if state == events.OVER else T.TEXT)
                put(time_, text=f"{hours} · {state}", text_color=colors[state])
            else:
                put(name, text="")
                put(time_, text="")

    def refresh_clock(self):
        app = self.app
        if self.minute != f"{datetime.now():%H:%M}":
            self._refresh_today()
        if not app.fighting:
            return
        seconds = int(time.monotonic() - app.flow_start)
        minutes = plan.limit(app.running_flow, app.cfg["options"].get(app.running))
        self.tiles[2].set("E916", "Thời gian chạy", f"{seconds // 60:02}:{seconds % 60:02}", "",
                          seconds / 60 / minutes if minutes else None,
                          f"Giới hạn {minutes} phút" if minutes else "Không giới hạn")

    def _toggle_again(self):
        self.app.force.set(not self.app.force.get())
        self._refresh_list()

    def _refresh_list(self):
        app = self.app
        if app.fighting:
            flows = [f for f in app.flows if plan.is_eva(f) and f["id"] in app.run_ids]
            put(self.list_title, text="Trận trong lượt này")
            about = "EVA đánh lần lượt từ trên xuống"
        else:
            flows = app.enabled()
            put(self.list_title, text="Danh sách chạy")
            about = "Theo các mục đang bật"
        again = self.app.force.get()
        if again and not app.busy:
            about = "Lượt tới chạy lại cả mục đã xong"
        put(self.list_about, text=about)
        put(self.again, image=T.icon("E8EE", T.ON if again else T.TEXT, 15), fg_color=T.ACCENT if again else T.CARD2,
            hover_color=T.ACCENT_HOVER if again else T.HOVER)
        shape = [f["id"] for f in flows]
        if shape != self.shape:
            self.shape = shape
            self._arrange_rows(flows)
        for f in flows:
            parts = self.rows[f["id"]]
            text, color = pill(app, f)
            running = app.status.get(f["id"]) == "đang chạy"
            put(parts["state"], text=text, text_color=color, fg_color=T.SOFT if running else T.CARD2)
            put(parts["icon"], fg_color=T.ACCENT if running else T.CARD2, image=T.icon(flow_icon(f), T.ON if running else T.TEXT, 15))
            put(parts["detail"], text=plan.detail(f, app.cfg["options"].get(f["id"])))
            can, dropped = app.can_drop(f["id"]), f["id"] in app.control.dropped
            code = "E7A7" if dropped and not running else "E893"  # đã bỏ qua thì nút thành "hoàn tác"
            put(parts["drop"], image=T.icon(code, T.TEXT if can else T.CARD2, 13), state="normal" if can else "disabled")
        # Cuộn tới mục đang chạy, mỗi mục một lần để không giành với người dùng.
        if app.busy and app.running in shape and self.at != app.running:
            self.at = app.running
            top = max(0, shape.index(app.running) - 1) / len(shape)
            self.after(50, lambda: self.box._parent_canvas.yview_moveto(top))

    def _arrange_rows(self, flows):
        """Xếp lại các hàng. Hàng đã dựng thì giữ để dùng lại: dựng mới cả danh sách mất gần một giây."""
        app = self.app
        self.at = None
        for parts in self.rows.values():
            parts["line"].pack_forget()
            parts["row"].pack_forget()
        if flows:
            self.empty.pack_forget()
        else:
            self.empty.pack(anchor="w", padx=8, pady=8)
        for i, f in enumerate(flows):
            if f["id"] not in self.rows:
                self.rows[f["id"]] = self._build_row(f)
            parts = self.rows[f["id"]]
            if i:
                parts["line"].pack(fill="x", padx=8)
            parts["row"].pack(fill="x")

    def hidden_rows(self):
        return [parts[k] for fid, parts in self.rows.items() if fid not in self.shape for k in ("row", "line")]

    def _build_row(self, f):
        row = Row(self.box, lambda: self.app.open_flow(f), corner_radius=6, height=42)
        row.grid_propagate(False)
        row.grid_rowconfigure(0, weight=1)
        row.grid_columnconfigure(1, minsize=214)
        row.grid_columnconfigure(2, weight=1)
        icon = ctk.CTkLabel(row, text="", width=28, height=28, corner_radius=6)
        icon.grid(row=0, column=0, padx=(8, 10))
        label(row, plan.short(f), 13, True, anchor="w").grid(row=0, column=1, sticky="w")
        detail = label(row, size=12, color=T.MUTED, anchor="w", width=10)
        detail.grid(row=0, column=2, sticky="ew", padx=(4, 10))
        state = label(row, size=12, width=108, height=24, corner_radius=12)
        state.grid(row=0, column=3)
        drop = ctk.CTkButton(row, text="", width=30, height=28, fg_color="transparent", command=lambda: self.app.toggle_drop(f["id"]))
        drop.grid(row=0, column=4, padx=(6, 0))
        Tip(drop, "Bỏ qua mục này trong lượt chạy, bấm lại để bỏ lệnh")
        ctk.CTkLabel(row, text="", image=T.icon("E76C", T.MUTED, 11), width=24).grid(row=0, column=5, padx=(4, 0))
        row.wire(skip=(drop,))
        return {"row": row, "drop": drop, "line": Line(self.box), "icon": icon, "detail": detail, "state": state}

    def refresh_side(self):
        app = self.app
        if app.fighting:
            lines = [(text, "") for text in list(app.recent)[-4:]]
            put(self.run_title, text="Nhật ký trận")
            put(self.run_about, text="Cập nhật trực tiếp")
            put(self.short_title, text="Điều khiển")
            self.actions = (app.skip, app.toggle_view, lambda: app.show("nhat_ky"))
            labels = (("E893", "Bỏ qua mục này", not app.stopping), ("E80F", "Về màn Norma", True), ("E8A5", "Xem toàn bộ nhật ký", True))
        else:
            run = app.last_run
            lines = []
            for s in plan.SECTIONS:
                mine = [st for fid, st in run.get("status", {}).items() if app.section_by_id.get(fid) == s.key]
                if mine:
                    lines.append((s.title, f"{mine.count('xong')}/{len(mine)}"))
            lines.sort(key=lambda x: len(set(x[1].split("/"))) == 1)  # tab còn dở lên trước
            put(self.run_title, text="Lần chạy trước")
            about = "Chưa chạy lần nào"
            if run:
                at = datetime.fromisoformat(run["start"])
                day = "Hôm nay" if at.date() == datetime.now().date() else f"{at:%d/%m}"
                about = f"{day} {at:%H:%M}, chạy {spell(run['seconds'])}" + ("" if run["finished"] else ", bị dừng")
            put(self.run_about, text=about)
            put(self.short_title, text="Lối tắt")
            self.actions = (lambda: app.run_section("tin_chi"), lambda: app.run({"het_the_luc"}, anyway=True), app.explore)
            idle = not app.busy
            labels = (("E9D5", "Chạy Nhiệm Vụ", idle), ("E945", "Dùng hết Thể Lực", idle), ("E707", "Tự động thám hiểm", idle))
        for (left, right), (a, b) in zip(self.lines, lines + [("", "")] * 4):
            put(left, text=a)
            put(right, text=b)
        for button, (code, text, on) in zip(self.shortcuts, labels):
            put(button, text="  " + text, image=T.icon(code, T.TEXT if on else T.MUTED, 15), state="normal" if on else "disabled")
