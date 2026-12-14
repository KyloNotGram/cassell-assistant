"""Hai theme của ứng dụng: Norma (bình thường) và EVA (đánh trận).

customtkinter nhận màu dạng cặp (sáng, tối) và đổi cả cửa sổ bằng một lệnh. Ở đây cặp đó là (Norma, EVA):
set_appearance_mode("light") là Norma, "dark" là EVA. Vì vậy mọi màu trong giao diện phải là cặp lấy từ đây.
"""
from functools import lru_cache

import customtkinter as ctk
from customtkinter import AppearanceModeTracker as Tracker
from PIL import Image, ImageDraw, ImageFont

from . import ROOT

ART = ROOT / "assets" / "art"
MODES = {"Norma": "light", "EVA": "dark"}

BG = ("#10151F", "#150F0F")
SIDE = ("#0C1018", "#0E0A0A")
CARD = ("#19202D", "#211817")
CARD2 = ("#222B3A", "#2E211F")
HOVER = ("#2B3648", "#3A2A27")
LINE = ("#2A3547", "#42302C")
TEXT = ("#EAF0F8", "#F8EEEA")
MUTED = ("#9DABBF", "#BFA9A2")
ACCENT = ("#7CC7FF", "#FF7A45")
ACCENT_HOVER = ("#9BD4FF", "#FF9468")
ON = ("#06263D", "#2E0E02")  # chữ trên nền ACCENT
SOFT = ("#1B3550", "#4A2113")
HERO = ("#16263C", "#2A1512")
HERO2 = ("#20405F", "#5A2415")
OK = ("#79D1A5", "#8FD3E8")
BAD = ("#FF8D85", "#FF9C94")
WAIT = ("#E9C46A", "#E9C46A")

HEAD = "Bahnschrift"
BODY = "Segoe UI"


def apply():
    """Đổi màu mặc định của mọi loại ô, gọi trước khi tạo cửa sổ."""
    ctk.ThemeManager.theme["CTkFont"].update(family=BODY, size=13)
    plain = {"text_color": TEXT, "text_color_disabled": MUTED}
    for name, colors in {
        "CTk": {"fg_color": BG},
        "CTkToplevel": {"fg_color": BG},
        "CTkFrame": {"fg_color": CARD, "top_fg_color": CARD, "border_color": LINE, "corner_radius": 8},
        "CTkButton": {"fg_color": CARD2, "hover_color": HOVER, "border_color": LINE, **plain},
        "CTkLabel": {"text_color": TEXT},
        "CTkEntry": {"fg_color": CARD2, "border_color": LINE, "text_color": TEXT, "placeholder_text_color": MUTED, "border_width": 1},
        "CTkCheckBox": {"fg_color": ACCENT, "hover_color": ACCENT_HOVER, "border_color": MUTED, "checkmark_color": ON,
                        "border_width": 2, **plain},
        "CTkSwitch": {"fg_color": LINE, "progress_color": ACCENT, "button_color": TEXT, "button_hover_color": TEXT, **plain},
        "CTkProgressBar": {"fg_color": CARD2, "progress_color": ACCENT, "border_color": LINE},
        "CTkOptionMenu": {"fg_color": CARD2, "button_color": CARD2, "button_hover_color": HOVER, **plain},
        "CTkComboBox": {"fg_color": CARD2, "border_color": LINE, "button_color": LINE, "button_hover_color": HOVER, **plain},
        "CTkScrollbar": {"button_color": LINE, "button_hover_color": MUTED},
        "CTkSegmentedButton": {"fg_color": CARD2, "selected_color": SOFT, "selected_hover_color": SOFT, "unselected_color": CARD2,
                               "unselected_hover_color": HOVER, **plain},
        "CTkTextbox": {"fg_color": CARD, "border_color": LINE, "text_color": TEXT, "scrollbar_button_color": LINE,
                       "scrollbar_button_hover_color": MUTED},
        "DropdownMenu": {"fg_color": CARD2, "hover_color": HOVER, "text_color": TEXT},
    }.items():
        ctk.ThemeManager.theme[name].update(colors)


class Switcher:
    """Đổi theme mà không khựng: phần đang hiện đổi ngay, các trang đang ẩn đổi dần ở nền."""

    def __init__(self, app):
        self.app, self.left = app, []

    def to(self, mode, hidden):
        """mode: "light" (Norma) hoặc "dark" (EVA). hidden: các trang và các hàng đang ẩn."""
        value = int(mode == "dark")
        if Tracker.appearance_mode == value:
            return
        Tracker.appearance_mode, Tracker.appearance_mode_set_by = value, "user"
        paths = tuple(str(part) + "." for part in hidden)
        now, self.left = [], []
        for callback in list(Tracker.callback_list):
            inside = (str(getattr(callback, "__self__", "")) + ".").startswith(paths) if paths else False
            (self.left if inside else now).append(callback)
        self._call(now)
        self.app.after(30, self._more)

    def _more(self):
        part, self.left = self.left[:25], self.left[25:]
        self._call(part)
        if self.left:
            self.app.after(30, self._more)

    def flush(self):
        """Sắp mở một trang đang ẩn: đổi nốt cho xong."""
        part, self.left = self.left, []
        self._call(part)

    @staticmethod
    def _call(callbacks):
        mode = "Dark" if Tracker.appearance_mode else "Light"
        for callback in callbacks:
            try:
                callback(mode)
            except Exception:
                pass  # ô vừa bị xóa


@lru_cache(maxsize=None)
def icon(code, color=TEXT, size=16):
    """Biểu tượng từ font có sẵn của Windows, vẽ thành ảnh để đứng cạnh chữ. Ví dụ icon("E80F")."""
    def draw(fill):
        image = Image.new("RGBA", (size * 3, size * 3), (0, 0, 0, 0))
        try:
            font = ImageFont.truetype("segmdl2.ttf", size * 3)
        except OSError:
            return image
        ImageDraw.Draw(image).text((size * 1.5, size * 1.5), chr(int(code, 16)), font=font, fill=fill, anchor="mm")
        return image
    return ctk.CTkImage(draw(color[0]), draw(color[1]), size=(size, size))


@lru_cache(maxsize=None)
def dot(color=ACCENT, size=8):
    def draw(fill):
        image = Image.new("RGBA", (size * 4, size * 4), (0, 0, 0, 0))
        ImageDraw.Draw(image).ellipse((0, 0, size * 4 - 1, size * 4 - 1), fill=fill)
        return image
    return ctk.CTkImage(draw(color[0]), draw(color[1]), size=(size, size))


def _person(name, width, top):
    """Phần trên của tranh, phóng tới 'width' và bỏ 'top' điểm đầu. Thiếu tệp tranh thì trả về None."""
    try:
        image = Image.open(ART / f"{name}.webp").convert("RGBA")
    except OSError:
        return None
    return image.resize((width, round(image.height * width / image.width)), Image.LANCZOS).crop((0, top, width, top + 4 * width))


@lru_cache(maxsize=None)
def avatar(size, name=None):
    """Ảnh tròn; name=None thì đổi theo theme."""
    def draw(who, i):
        k = size * 4
        zoom = k * 2
        mask = Image.new("L", (k, k), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, k - 1, k - 1), fill=255)
        image = Image.new("RGBA", (k, k), HERO2[i])
        person = _person(who, zoom, round(zoom * (0.25 if who == "norma" else 0.18)))
        if person:
            image.alpha_composite(person.crop((round(zoom * 0.46) - k // 2, 0, round(zoom * 0.46) - k // 2 + k, k)))
        ImageDraw.Draw(image).ellipse((0, 0, k - 1, k - 1), outline=ACCENT[i], width=max(4, k // 24))
        result = Image.new("RGBA", (k, k), (0, 0, 0, 0))
        result.paste(image, mask=mask)
        return result
    pair = [draw(name or n, i) for i, n in enumerate(("norma", "eva"))]
    return ctk.CTkImage(*pair, size=(size, size)), pair[0]


def player_face(image, size):
    """Avatar người chơi (mảng BGR) thành ảnh tròn có viền màu theme."""
    def draw(i):
        k = size * 4
        face = Image.fromarray(image[..., ::-1].copy()).resize((k, k), Image.LANCZOS)
        mask = Image.new("L", (k, k), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, k - 1, k - 1), fill=255)
        ImageDraw.Draw(face).ellipse((0, 0, k - 1, k - 1), outline=ACCENT[i], width=max(4, k // 24))
        result = Image.new("RGBA", (k, k), (0, 0, 0, 0))
        result.paste(face, mask=mask)
        return result
    return ctk.CTkImage(draw(0), draw(1), size=(size, size))


def ink(mask, color, height, width):
    """Nét chữ cắt từ game (mảng BGR xám, trắng là chữ) tô bằng màu theme, vừa trong height x width."""
    alpha = Image.fromarray(mask[..., 0].copy())
    ratio = min(height / alpha.height, width / alpha.width)
    def draw(fill):
        image = Image.new("RGBA", alpha.size, fill)
        image.putalpha(alpha)
        return image
    return ctk.CTkImage(draw(color[0]), draw(color[1]), size=(round(alpha.width * ratio), round(alpha.height * ratio)))


@lru_cache(maxsize=None)
def banner(width=430, height=188):
    """Mảng bên phải của khung chào: nền xéo, họa tiết và nhân vật."""
    k = 2
    w, h = width * k, height * k

    def draw(i):
        image = Image.new("RGBA", (w, h), HERO[i])
        pen = ImageDraw.Draw(image)
        pen.polygon([(0, h), (130 * k, 0), (w, 0), (w, h)], fill=HERO2[i])
        line = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        pen = ImageDraw.Draw(line)
        color = tuple(int(ACCENT[i][n:n + 2], 16) for n in (1, 3, 5)) + (130,)
        cx, cy = 255 * k, 100 * k
        if i == 0:  # Norma: vòng quét và đường mạch
            r = 112 * k
            pen.ellipse((cx - r, cy - r, cx + r, cy + r), outline=color, width=k)
            r = 136 * k
            for a in range(0, 360, 6):
                pen.arc((cx - r, cy - r, cx + r, cy + r), a, a + 2.5, fill=color, width=k)
            pen.line([(34 * k, 146 * k), (106 * k, 146 * k), (128 * k, 124 * k)], fill=color, width=k)
            pen.line([(w - 48 * k, 42 * k), (w - 22 * k, 42 * k), (w - 22 * k, 90 * k)], fill=color, width=k)
        else:  # EVA: đường chém và tinh thể
            for x in (40, 58):
                pen.line([(x * k, h), ((x + 130) * k, 0)], fill=color, width=k)
            for x, y, r in ((w - 80 * k, 46 * k, 26 * k), (w - 34 * k, 134 * k, 14 * k)):
                pen.line([(x, y - r), (x + r, y), (x, y + r), (x - r, y), (x, y - r)], fill=color, width=k)
        image.alpha_composite(line)
        person = _person(("norma", "eva")[i], 300 * k, (74, 38)[i] * k)
        if person:
            image.alpha_composite(person.crop((0, 0, 300 * k, h)), (cx - 150 * k, 0))
        # Bo hai góc phải cho khớp với khung.
        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).rounded_rectangle((-40 * k, 0, w - 1, h - 1), 10 * k, fill=255)
        result = Image.new("RGBA", (w, h), BG[i])
        result.paste(image, mask=mask)
        return result
    return ctk.CTkImage(draw(0), draw(1), size=(width, height))


def app_icon():
    """Tệp .ico của ứng dụng, dựng sẵn từ assets/art/app.svg (chibi Norma)."""
    return ART / "app.ico"
