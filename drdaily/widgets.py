"""Các mảnh ghép dùng chung của giao diện."""
import ctypes

import customtkinter as ctk

from . import theme as T


def put(widget, **values):
    """configure() nhưng bỏ qua khi không có gì đổi, vì mỗi lần configure là một lần vẽ lại."""
    seen = widget.__dict__.setdefault("_put", {})
    new = {k: v for k, v in values.items() if k not in seen or seen[k] != v}
    if new:
        seen.update(new)
        widget.configure(**new)


def label(parent, text="", size=13, bold=False, color=T.TEXT, head=False, **kw):
    font = (T.HEAD if head else T.BODY, size, *(("bold",) if bold else ()))
    return ctk.CTkLabel(parent, text=text, font=font, text_color=color, **kw)


def link(parent, text, command):
    """Chữ bấm được, màu nhấn."""
    item = label(parent, text, 12, color=T.ACCENT, cursor="hand2")
    item.bind("<Button-1>", lambda _: command())
    return item


class Line(ctk.CTkFrame):
    """Đường kẻ 1 điểm ảnh. Khung bình thường vẽ bằng hình bo góc nên mảnh quá thì mất; ở đây tô thẳng màu nền."""

    def __init__(self, parent):
        super().__init__(parent, height=1, corner_radius=0, fg_color=T.LINE, bg_color=T.LINE)


class DarkTitle:
    """Thanh tiêu đề luôn tối: cả hai theme đều nền tối, và không chớp cửa sổ mỗi lần đổi theme."""

    _title_done = False

    def _windows_set_titlebar_color(self, mode):
        if not self._title_done:
            self._title_done = True
            super()._windows_set_titlebar_color("dark")
        else:
            value = ctypes.c_int(1)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                ctypes.windll.user32.GetParent(self.winfo_id()), 20, ctypes.byref(value), ctypes.sizeof(value))


class Row(ctk.CTkFrame):
    """Một hàng bấm được, sáng lên khi rê chuột. Gọi wire() sau khi đặt xong các ô bên trong."""

    def __init__(self, parent, command, base="transparent", hover=T.CARD2, **kw):
        super().__init__(parent, fg_color=base, **kw)
        self.command, self.base, self.hover = command, base, hover

    def wire(self, skip=()):
        def walk(widget):
            if widget in skip:
                return
            widget.bind("<Enter>", lambda _: put(self, fg_color=self.hover), add="+")
            widget.bind("<Leave>", self._leave, add="+")
            widget.bind("<Button-1>", lambda _: self.command(), add="+")
            for child in widget.winfo_children():
                if isinstance(child, ctk.CTkBaseClass):
                    walk(child)
        walk(self)
        self.configure(cursor="hand2")

    def _leave(self, event):
        x, y = event.x_root - self.winfo_rootx(), event.y_root - self.winfo_rooty()
        if not (0 < x < self.winfo_width() and 0 < y < self.winfo_height()):
            put(self, fg_color=self.base)

    def set_base(self, base):
        self.base = base
        put(self, fg_color=base)


class Tip:
    """Chú thích hiện khi rê chuột, cho nút chỉ có biểu tượng."""

    def __init__(self, widget, text):
        self.widget, self.text, self.box = widget, text, None
        widget.bind("<Enter>", self._show, add="+")
        widget.bind("<Leave>", self._hide, add="+")

    def _show(self, _):
        if self.box:
            return
        top = self.widget.winfo_toplevel()
        self.box = ctk.CTkFrame(top, border_width=1, fg_color=T.CARD2, corner_radius=6)
        label(self.box, self.text, 12).pack(padx=10, pady=4)
        scale = ctk.ScalingTracker.get_widget_scaling(self.widget)
        x = self.widget.winfo_rootx() - top.winfo_rootx() + self.widget.winfo_width()
        y = self.widget.winfo_rooty() - top.winfo_rooty()
        self.box.place(x=x / scale, y=y / scale - 4, anchor="se")
        self.box.lift()

    def _hide(self, _):
        if self.box:
            self.box.destroy()
            self.box = None


class Tile(ctk.CTkFrame):
    """Ô số liệu: tên, số lớn, thanh tiến độ, dòng chú thích."""

    def __init__(self, parent):
        super().__init__(parent)
        self.name = label(self, color=T.MUTED, compound="left", padx=0)
        self.name.pack(anchor="w", padx=14, pady=(8, 0))
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=14)
        self.value = label(row, size=24, bold=True, head=True)
        self.value.pack(side="left")
        self.unit = label(row, color=T.MUTED, head=True)
        self.unit.pack(side="left", padx=(6, 0), pady=(7, 0))
        self.bar = ctk.CTkProgressBar(self, height=5)
        self.bar.pack(fill="x", padx=14, pady=(3, 0))
        self.note = label(self, size=12, color=T.MUTED, anchor="w", width=10)
        self.note.pack(fill="x", padx=14, pady=(2, 7))

    def set(self, icon, name, value, unit="", part=None, note=""):
        put(self.name, text="  " + name, image=T.icon(icon, T.MUTED, 15))
        put(self.value, text=value)
        put(self.unit, text=unit)
        put(self.note, text=note)
        # Không có tiến độ thì giấu thanh bằng màu nền, để bốn ô vẫn thẳng hàng.
        put(self.bar, fg_color=T.CARD if part is None else T.CARD2, progress_color=T.CARD if part is None else T.ACCENT)
        part = min(1, max(0, part or 0))
        if getattr(self, "_part", None) != part:
            self._part = part
            self.bar.set(part)
