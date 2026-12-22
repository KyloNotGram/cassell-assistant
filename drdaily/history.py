"""Lịch sử các ngày, lưu trong data/history.json: {ngày game: {id quy trình: trạng thái}}."""
from . import DATA, store

PATH = DATA / "history.json"
STATE = DATA / "state.json"
RUN = DATA / "last_run.json"
KEEP = 60  # số ngày giữ lại


def _read(path):
    return store.load(path)


def load():
    return _read(PATH)


def sync():
    """Chép trạng thái mới nhất vào lịch sử. state.json chỉ giữ một ngày, nên gọi lúc mở ứng dụng và sau mỗi lượt chạy."""
    days, state = load(), _read(STATE)
    if state.get("day") and state.get("done") and days.get(state["day"]) != state["done"]:
        days[state["day"]] = state["done"]
        days = dict(sorted(days.items())[-KEEP:])
        store.save(PATH, days)
    return days


def load_run():
    """Lượt chạy gần nhất: {"start", "seconds", "finished", "status": {id quy trình: trạng thái}}."""
    return _read(RUN)


def save_run(run):
    store.save(RUN, run)


def count(done):
    """(số mục xong, số mục lỗi)"""
    values = list(done.values())
    return values.count("xong"), values.count("lỗi")
