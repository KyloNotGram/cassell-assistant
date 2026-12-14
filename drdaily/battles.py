"""Kết quả từng trận để hiện ngay dưới mục trong ứng dụng, lưu trong data/battles.json.

{ngày game: {id quy trình: [dòng chữ, ...]}}
"""
import json
import re
from datetime import date, datetime

from . import DATA
from .bot import VN, game_day

PATH = DATA / "battles.json"
KEEP = 60


def load():
    try:
        data = json.loads(PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def add(fid, line):
    data = load()
    data.setdefault(game_day(), {}).setdefault(fid, []).append(line)
    PATH.parent.mkdir(parents=True, exist_ok=True)
    PATH.write_text(json.dumps(dict(sorted(data.items())[-KEEP:]), ensure_ascii=False, indent=1), encoding="utf-8")


def note(bot, line):
    """Ghi kết quả vào nhật ký của mục đang chạy."""
    fid = bot.progress.get("flow")
    if fid:
        add(fid, f"{datetime.now(VN):%H:%M}  {line}")


def wins(data, day):
    """Số trận thắng đã ghi trong ngày."""
    total = 0
    for line in (line for lines in data.get(day, {}).values() for line in lines):
        many = re.search(r"Thắng (\d+) trận", line)
        total += int(many[1]) if many else line.endswith("thắng")
    return total


def stamp():
    """Đổi khi có trận mới, để giao diện biết lúc cần vẽ lại."""
    try:
        return PATH.stat().st_mtime_ns
    except OSError:
        return 0


def text(data, fid):
    """Các trận của ngày gần nhất có đánh."""
    day = max((d for d in data if data[d].get(fid)), default=None)
    if day is None:
        return "Nhật ký: chưa có trận nào."
    return "\n".join([f"Nhật ký {'hôm nay' if day == game_day() else 'ngày'} {date.fromisoformat(day):%d/%m}:", *data[day][fid]])
