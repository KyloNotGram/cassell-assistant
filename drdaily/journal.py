"""Nhật ký ghi ra tệp: data/logs/YYYY-MM-DD.log, giữ KEEP ngày gần nhất."""
import re
import threading
from datetime import datetime, timedelta

from . import DATA

FOLDER = DATA / "logs"
KEEP = 14
_lock = threading.Lock()
_cleaned = None  # (thư mục, ngày) đã dọn


def _files():
    return [p for p in FOLDER.glob("*.log") if re.fullmatch(r"\d{4}-\d\d-\d\d", p.stem)]


def write(text, now=None):
    """Không ghi được thì thôi: nhật ký không được làm hỏng lượt chạy."""
    global _cleaned
    now = now or datetime.now()
    day = f"{now:%Y-%m-%d}"
    with _lock:
        try:
            FOLDER.mkdir(parents=True, exist_ok=True)
            with open(FOLDER / f"{day}.log", "a", encoding="utf-8") as f:
                f.write(f"{now:%H:%M:%S}  {text}\n")
            if _cleaned != (FOLDER, day):
                _cleaned = FOLDER, day
                oldest = f"{now - timedelta(days=KEEP - 1):%Y-%m-%d}"
                for p in _files():
                    if p.stem < oldest:
                        p.unlink(missing_ok=True)
        except OSError:
            pass


def rewrite(change):
    """Sửa các tệp đã ghi, dùng khi người dùng bật che địa chỉ IP."""
    with _lock:
        for p in _files():
            try:
                old = p.read_text(encoding="utf-8")
                new = change(old)
                if new != old:
                    p.write_text(new, encoding="utf-8")
            except (OSError, ValueError):
                continue
