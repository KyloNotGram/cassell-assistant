"""Lịch các Lối Chơi Hạn Giờ của game, chép từ bảng "Lịch Sự Kiện". Chỉ để xem, không quyết định mục nào được chạy."""
from datetime import date, datetime

from .bot import VN, _since_reset, game_day
from .schedule import DAYS

# (tên, các thứ mở với 0 là thứ 2, giờ mở, giờ đóng)
EVENTS = (
    ("Săn Bắn Thế Giới", (0, 2, 4, 6), "10:00", "24:00"),
    ("Đối Kháng Hội", (1, 3, 5), "10:00", "23:00"),
    ("Thí Luyện Kiếm Vực", (2, 5), "19:55", "20:15"),
    ("Ngày Tự Do", (6,), "19:55", "20:20"),
    ("Ngày Tự Do Liên Server", (6,), "20:45", "21:10"),
    ("Đấu Trường Bàn Tròn", (0, 2, 4, 5), "05:00", "21:00"),
    ("Game Giải Trí", (5, 6), "10:00", "22:59"),
)
MOST = max(sum(day in e[1] for e in EVENTS) for day in range(7))  # ngày đông nhất có mấy hoạt động
SOON, LIVE, OVER = "Sắp mở", "Đang mở", "Đã hết"


def day_name(now=None):
    """Ngày game hôm nay, ví dụ "CN 13/12"."""
    day = date.fromisoformat(game_day(now))
    return f"{DAYS[day.weekday()]} {day:%d/%m}"


def state(event, now=None):
    """Trạng thái hôm nay của một lối chơi, "" nếu hôm nay không mở."""
    now = (now or datetime.now(VN)).astimezone(VN)
    _, days, opens, closes = event
    if date.fromisoformat(game_day(now)).weekday() not in days:
        return ""
    at = _since_reset(f"{now:%H:%M}")
    return SOON if at < _since_reset(opens) else LIVE if at < _since_reset(closes) else OVER


def today(now=None):
    """Các lối chơi mở hôm nay: [(tên, "10:00–24:00", trạng thái)]."""
    return [(e[0], f"{e[2]}–{e[3]}", state(e, now)) for e in EVENTS if state(e, now)]
