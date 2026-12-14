"""Lịch sử các ngày, lưu trong data/history.json: {ngày game: {id quy trình: trạng thái}}."""
import json

from . import DATA

PATH = DATA / "history.json"
STATE = DATA / "state.json"
RUN = DATA / "last_run.json"
KEEP = 60  # số ngày giữ lại


def _read(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def load():
    return _read(PATH)


def sync():
    """Chép trạng thái mới nhất vào lịch sử. state.json chỉ giữ một ngày, nên gọi lúc mở ứng dụng và sau mỗi lượt chạy."""
    days, state = load(), _read(STATE)
    if state.get("day") and state.get("done") and days.get(state["day"]) != state["done"]:
        days[state["day"]] = state["done"]
        days = dict(sorted(days.items())[-KEEP:])
        PATH.parent.mkdir(parents=True, exist_ok=True)
        PATH.write_text(json.dumps(days, ensure_ascii=False, indent=1), encoding="utf-8")
    return days


def load_run():
    """Lượt chạy gần nhất: {"start", "seconds", "finished", "status": {id quy trình: trạng thái}}."""
    return _read(RUN)


def save_run(run):
    RUN.parent.mkdir(parents=True, exist_ok=True)
    RUN.write_text(json.dumps(run, ensure_ascii=False, indent=1), encoding="utf-8")


def count(done):
    """(số mục xong, số mục lỗi)"""
    values = list(done.values())
    return values.count("xong"), values.count("lỗi")
