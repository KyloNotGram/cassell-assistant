"""Lịch hẹn: lịch hằng ngày và lịch riêng của Thám Hiểm. Không dính tới giao diện."""
import json
import re
from datetime import datetime, timedelta

from . import DATA, plan

SEEN = DATA / "schedule_seen.json"  # {tên lịch: lần cuối ứng dụng còn thức để canh lịch đó}
MAX_DELAY = 600  # phút

DAYS = ("T2", "T3", "T4", "T5", "T6", "T7", "CN")
NAMES = {"ngay": "Hằng ngày", "tham_hiem": "Thám Hiểm"}
# Lịch nào lo tab nào; các tab còn lại thuộc lịch hằng ngày.
TABS = {"tham_hiem": "tham_hiem"}


def valid_time(text):
    return bool(re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", text))


def times(cfg, key):
    """Các giờ chạy của một lịch, theo ngày trong tuần: [(ngày 0-6, "HH:MM")]. Lịch đang tắt thì rỗng."""
    if key == "ngay":
        return [(d, t) for d in range(7) for t in (cfg["schedule_time"], cfg["schedule_time2"])] if cfg["schedule_on"] else []
    s = cfg["schedules"].get(key, {})
    return [(d, s["time"]) for d in s.get("days", ())] if s.get("on") else []


def any_on(cfg):
    return any(times(cfg, key) for key in NAMES)


def next_run(cfg, now):
    """(thời điểm, tên lịch) của lượt tự chạy gần nhất sắp tới, None khi mọi lịch đều tắt."""
    found = []
    for key in NAMES:
        for day, clock in times(cfg, key):
            hour, minute = map(int, clock.split(":"))
            at = now.replace(hour=hour, minute=minute, second=0, microsecond=0) + timedelta(days=(day - now.weekday()) % 7)
            found.append((at if at > now else at + timedelta(days=7), key))
    return min(found, key=lambda x: x[0], default=None)


def due(cfg, now):
    """Các lịch tới giờ ở phút này, hằng ngày trước."""
    return [key for key in NAMES if (now.weekday(), f"{now:%H:%M}") in times(cfg, key)]


def missed(cfg, key, since, now):
    """Giờ hẹn gần nhất đã trôi qua sau "since" mà không ai canh, None nếu không có. Chỉ tính trong ngày game hiện tại."""
    from .bot import game_day
    minute = now.replace(second=0, microsecond=0)  # phút này là việc của due()
    found = []
    for day, clock in times(cfg, key):
        hour, mins = map(int, clock.split(":"))
        at = minute.replace(hour=hour, minute=mins) - timedelta(days=(now.weekday() - day) % 7)
        if since < at < minute and game_day(at) == game_day(now):
            found.append(at)
    return max(found, default=None)


class CatchUp:
    """Nhận ra giờ hẹn trôi qua lúc ứng dụng tắt hoặc máy ngủ, rồi chạy bù sau số phút đã chọn."""

    def __init__(self, now):
        try:
            saved = json.loads(SEEN.read_text(encoding="utf-8"))
            self.seen = {k: datetime.fromisoformat(saved[k]) for k in NAMES if k in saved}
        except (OSError, ValueError, TypeError):
            self.seen = {}
        self.seen = {k: min(self.seen.get(k, now), now) for k in NAMES}  # đồng hồ từng bị chỉnh lùi
        self.marks = dict(self.seen)  # bản ghi ra tệp, đứng yên khi lịch còn đợi chạy
        self.late = {}   # {tên lịch: (giờ đã lỡ, lúc phát hiện)}
        self.held = set()
        self.saved = None

    def at(self, cfg, key):
        """Thời điểm sẽ chạy bù."""
        return self.late[key][1] + timedelta(minutes=cfg["catch_up_delay"])

    def check(self, cfg, now, queued):
        """Gọi mỗi giây. queued: các lịch đã tới giờ, đang đợi chạy. Trả về (vừa phát hiện lỡ, tới lúc chạy bù)."""
        from .bot import game_day
        for key, (at, _) in list(self.late.items()):  # lịch đã tới giờ kế tiếp, bị tắt, hoặc đã sang ngày game mới
            if key in queued or not cfg["catch_up"] or not times(cfg, key) or game_day(at) != game_day(now):
                del self.late[key]
        new = []
        if cfg["catch_up"]:
            for key in NAMES:
                at = None if key in queued or key in self.late else missed(cfg, key, self.seen[key], now)
                if at:
                    self.late[key] = (at, now)
                    new.append(key)
        ready = sorted((k for k in self.late if self.at(cfg, k) <= now), key=lambda k: self.late[k][0])
        # Lịch còn đợi thì giữ mốc cũ trong tệp: tắt máy lúc đang đợi, lần mở sau vẫn biết là chưa chạy.
        held = set(queued) | set(self.late)
        for key in NAMES:
            self.seen[key] = now
            if key not in held:
                self.marks[key] = now
        if self.saved != f"{now:%H:%M}" or self.held - held:
            self.saved = f"{now:%H:%M}"
            self._save()
        self.held = held
        for key in ready:
            del self.late[key]
        return new, ready

    def _save(self):
        try:
            SEEN.parent.mkdir(parents=True, exist_ok=True)
            SEEN.write_text(json.dumps({k: v.isoformat(timespec="seconds") for k, v in self.marks.items()}), encoding="utf-8")
        except OSError:
            pass  # phút sau ghi lại


def pick(cfg, flows, key):
    """Các mục một lịch sẽ chạy. Tab có lịch riêng đang bật thì lịch hằng ngày không chạy nữa."""
    if key in TABS:
        return [f for f in flows if plan.section_of(f) == TABS[key]]
    own = {TABS[k] for k in TABS if times(cfg, k)}
    return [f for f in flows if plan.section_of(f) not in own]


def text(cfg):
    """Dòng tóm tắt cho Tổng Quan."""
    lines = []
    if cfg["schedule_on"]:
        lines.append(f"Hằng ngày: {cfg['schedule_time']} và {cfg['schedule_time2']}")
    for key in TABS:
        found = times(cfg, key)
        if found:
            days = [DAYS[d] for d, _ in found]
            lines.append(f"{NAMES[key]}: {found[0][1]} " + ("mỗi ngày" if len(days) == 7 else ", ".join(days)))
    return "\n".join(lines) or "Tự chạy đang tắt (bật trong tab Lịch Hẹn)"
