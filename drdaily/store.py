"""Đọc và ghi các tệp JSON trong data sao cho mất điện hay tắt máy giữa lúc ghi cũng không mất dữ liệu.

Ghi ra tệp tạm rồi mới thay tệp thật, kèm một bản dự phòng .bak. Tệp thật hỏng thì lấy lại từ bản dự phòng,
tệp hỏng được giữ thành .hong, và có một dòng báo để giao diện ghi vào nhật ký.
"""
import json
import os
import threading
import time
from pathlib import Path

_lock = threading.RLock()  # luồng chạy và giao diện cùng ghi state.json
_notes = []


def beside(path, ending):
    return Path(f"{path}{ending}")


def take_notes():
    """Các dòng báo chưa ghi vào nhật ký; lấy ra rồi thì xóa."""
    with _lock:
        lines = list(_notes)
        _notes.clear()
    return lines


def _put(path, text):
    part = beside(path, f".{os.getpid()}.tmp")
    try:
        with open(part, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())  # thiếu bước này thì mất điện vẫn có thể để lại tệp rỗng
        for attempt in range(5):
            try:
                os.replace(part, path)
                return
            except PermissionError:  # trình diệt virus hoặc chương trình khác đang mở tệp
                if attempt == 4:
                    raise
                time.sleep(0.05)
    finally:
        part.unlink(missing_ok=True)


def save(path, data, backup=True):
    path = Path(path)
    text = json.dumps(data, ensure_ascii=False, indent=1)
    with _lock:
        path.parent.mkdir(parents=True, exist_ok=True)
        _put(path, text)
        if backup:
            try:
                _put(beside(path, ".bak"), text)
            except OSError:
                pass  # tệp thật đã ghi xong, bản dự phòng cũ vẫn còn


def _parse(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("không phải một bảng")
    return data


def load(path):
    """Nội dung tệp. Chưa có tệp thì {}; tệp hỏng thì lấy bản dự phòng, không có nữa thì {}."""
    path = Path(path)
    with _lock:
        try:
            return _parse(path)
        except OSError:
            return {}
        except ValueError:
            pass
        try:
            data = _parse(beside(path, ".bak"))
        except (OSError, ValueError):
            data = {}
        try:
            os.replace(path, beside(path, ".hong"))
            if data:
                _put(path, json.dumps(data, ensure_ascii=False, indent=1))
        except OSError:
            pass  # vẫn dùng được dữ liệu vừa đọc
        line = (f"Tệp {path.name} bị hỏng, đã khôi phục từ bản dự phòng." if data
                else f"⚠ Tệp {path.name} bị hỏng và không có bản dự phòng, dùng lại mặc định. Bản hỏng còn ở {path.name}.hong.")
        if line not in _notes:
            _notes.append(line)
        return data
