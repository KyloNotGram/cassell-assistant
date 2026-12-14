"""Đọc tài nguyên ở sảnh và ghi Kim Cương đã tiêu, lưu trong data/wallet.json.

{"last": {"time", "kim_cuong", "vang", "the_luc"}, "days": {ngày game: {id quy trình: [số đã tiêu mỗi lần chạy]}}}
Số đã tiêu là mức thay đổi ròng (trước trừ sau); None nghĩa là lần đó không đo được.
"""
import json
from datetime import datetime

from . import DATA, player
from .bot import HOME, FlowError, Stopped, game_day
from .device import DeviceError
from .reader import Reader

PATH = DATA / "wallet.json"
KEEP = 60


def load():
    try:
        data = json.loads(PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    return {"last": data.get("last") or {}, "days": data.get("days") or {}}


def save(data):
    data["days"] = dict(sorted(data["days"].items())[-KEEP:])
    PATH.parent.mkdir(parents=True, exist_ok=True)
    PATH.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def add_spent(fid, spent, day=None):
    data = load()
    data["days"].setdefault(day or game_day(), {}).setdefault(fid, []).append(spent)
    save(data)


def spent_today(fid):
    return sum(n or 0 for n in load()["days"].get(game_day(), {}).get(fid, []))


def add_today(fid, amount):
    """Cộng dồn vào một con số cho cả ngày, dùng cho mục tự đếm số đã tiêu."""
    data = load()
    data["days"].setdefault(game_day(), {})[fid] = [spent_today(fid) + amount]
    save(data)


def spent_text(runs):
    """[2060, 0] -> "Hôm nay đã tiêu: 2060 (2 lần chạy: 2060, 0)"."""
    if not runs:
        return ""
    known = [n for n in runs if n is not None]
    parts = ", ".join("không đo được" if n is None else f"{n:,}".replace(",", ".") for n in runs)
    if not known:
        return "Hôm nay đã tiêu: không đo được"
    text = f"Hôm nay đã tiêu: {sum(known):,}".replace(",", ".")
    return text if len(runs) == 1 else f"{text} ({len(runs)} lần chạy: {parts})"


def amount(key, value):
    if value is None:
        return "?"
    if key == "the_luc":
        return f"{value[0]}/{value[1]}"
    if value >= 10_000_000:
        return f"{value // 10000:,} vạn".replace(",", ".")
    return f"{value:,}".replace(",", ".")


class Meter:
    """Đo quanh các quy trình tốn Kim Cương. Đo hỏng thì chỉ ghi nhật ký, không làm hỏng lượt chạy."""

    def __init__(self, bot, reader=None):
        self.bot = bot
        self.reader = reader or Reader()
        self.before = {}

    def read(self, go_home=True):
        """Đọc ở sảnh. Hai ảnh liên tiếp phải ra cùng số Kim Cương: số có thể đang chạy lên xuống."""
        try:
            if go_home:
                self.bot.go_home()
            previous = None
            for _ in range(6):
                screen = self.bot.shot()
                now = self.reader.home(screen) if self.bot.see(screen, HOME) else {"kim_cuong": None}
                if now["kim_cuong"] is not None and previous == now["kim_cuong"]:
                    data = load()
                    data["last"] = {"time": datetime.now().isoformat(timespec="minutes"), **now}
                    save(data)
                    player.update(screen)
                    return now
                previous = now["kim_cuong"]
                self.bot.sleep(0.7)
        except (FlowError, DeviceError) as e:
            self.bot.log(f"  Không đọc được tài nguyên: {e}")
        return {}

    def start(self, fid):
        self.before[fid] = self.read().get("kim_cuong"), game_day()

    def finish(self, fid, status="xong"):
        """Gọi khi quy trình kết thúc. Lỗi thì chỉ đọc nếu đang ở sảnh sẵn, để còn chụp được ảnh lỗi."""
        before, day = self.before.pop(fid, (None, None))
        if day is None:
            return
        try:
            after = None if status == "đã dừng" else self.read(go_home=status == "xong").get("kim_cuong")
        except Stopped:  # quy trình đã xong rồi; bước kế tiếp sẽ tự dừng
            after = None
        spent = None if before is None or after is None else before - after
        add_spent(fid, spent, day)
        self.bot.log("  Không đo được Kim Cương đã tiêu." if spent is None
                     else f"  💎 {amount('', before)} → {amount('', after)}: tiêu {amount('', spent)}")
