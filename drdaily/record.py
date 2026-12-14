"""Ghi mẫu: lưu màn hình ngay trước mỗi cú chạm khi người chơi tự làm daily."""
import json
import re
import subprocess
import threading
import time
from datetime import datetime

from . import DATA, SCREEN_H, SCREEN_W
from .device import NO_WINDOW, DeviceError

EVENT = re.compile(r"(EV_ABS|EV_KEY|EV_SYN)\s+(\S+)\s+(\S+)")
SWIPE_PX = 25
IDLE_FRAME_SEC = 10


def to_screen(raw_x, raw_y, max_x, max_y, orientation):
    """Đổi tọa độ cảm ứng gốc sang tọa độ màn hình 1280x720 đang xoay."""
    u, v = raw_x / max_x, raw_y / max_y
    if orientation == 1:
        u, v = v, 1 - u
    elif orientation == 3:
        u, v = 1 - v, u
    elif orientation == 2:
        u, v = 1 - u, 1 - v
    return (min(SCREEN_W - 1, max(0, round(u * SCREEN_W))),
            min(SCREEN_H - 1, max(0, round(v * SCREEN_H))))


class TouchParser:
    """Đọc từng dòng getevent -l, trả về (x1, y1, x2, y2) gốc khi ngón tay nhấc lên."""

    def __init__(self, on_down, on_up):
        self.on_down, self.on_up = on_down, on_up
        self.x = self.y = self.start = None
        self.down = self.reported = self.lifted = False

    def feed(self, line):
        m = EVENT.search(line)
        if not m:
            return
        _, code, value = m.groups()
        if code == "ABS_MT_POSITION_X":
            self.x = int(value, 16)
        elif code == "ABS_MT_POSITION_Y":
            self.y = int(value, 16)
        elif code == "ABS_MT_TRACKING_ID":
            if value.lower() == "ffffffff":
                self.lifted = True
            else:
                self.down, self.reported = True, False
        elif code == "BTN_TOUCH":
            if value == "DOWN":
                self.down = True
            else:
                self.lifted = True
        elif code == "SYN_REPORT":
            if self.down and not self.reported and self.x is not None and self.y is not None:
                self.reported, self.start = True, (self.x, self.y)
                self.on_down()
            if self.lifted and self.reported:
                self.on_up(*self.start, self.x, self.y)
            if self.lifted:
                self.down = self.reported = self.lifted = False


def find_touchscreen(dev):
    """(đường dẫn thiết bị cảm ứng, x lớn nhất, y lớn nhất)"""
    for block in dev.shell("getevent -pl 2>/dev/null").split("add device ")[1:]:
        mx = re.search(r"ABS_MT_POSITION_X.*?max (\d+)", block)
        my = re.search(r"ABS_MT_POSITION_Y.*?max (\d+)", block)
        node = re.search(r"/dev/input/event\d+", block)
        if mx and my and node:
            return node.group(), int(mx.group(1)), int(my.group(1))
    raise DeviceError("Không tìm thấy màn cảm ứng của MuMu.")


class TouchWatch:
    """Gọi on_touch một lần khi người dùng tự chạm vào giả lập.

    Cú chạm của ứng dụng đi qua lệnh 'input' nên không xuất hiện ở getevent: chỉ người thật mới kích hoạt.
    """

    def __init__(self, device, on_touch):
        self.dev, self.on_touch = device, on_touch
        self._stop = threading.Event()
        self._proc = None
        self.node = find_touchscreen(device)[0]
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        while not self._stop.is_set():
            self._proc = subprocess.Popen(
                [self.dev.adb, "-s", self.dev.serial, "shell", "-tt", f"getevent -lt {self.node}"],
                stdout=subprocess.PIPE, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)
            if self._stop.is_set():
                self._proc.kill()
                return
            parser = TouchParser(self._touched, lambda *_: None)
            for line in self._proc.stdout:
                if self._stop.is_set():
                    return
                parser.feed(line.decode("utf-8", "replace"))
            self._stop.wait(2)  # adb vừa mất kết nối: nối lại

    def _touched(self):
        if not self._stop.is_set():
            self.close()
            self.on_touch()

    def close(self):
        self._stop.set()
        if self._proc:
            self._proc.kill()


class Recorder:
    def __init__(self, device, log=print, folder=None):
        self.dev, self.log = device, log
        self.dir = folder or DATA / "recordings" / f"{datetime.now():%Y-%m-%d_%H%M%S}"
        self.label = ""
        self.count = 0
        self._stop = threading.Event()
        self._frames = []  # [(thời điểm bắt đầu chụp, png)], giữ 2 khung mới nhất
        self._lock = threading.Lock()
        self._pending = None
        self._proc = None
        self._t0 = time.monotonic()
        self._last_saved = 0.0

    # ---- điều khiển -------------------------------------------------------
    def start(self):
        self._find_touchscreen()
        self.dir.mkdir(parents=True, exist_ok=True)
        # -tt: buộc getevent xuất ngay từng dòng thay vì dồn bộ đệm.
        self._proc = subprocess.Popen(
            [self.dev.adb, "-s", self.dev.serial, "shell", "-tt", f"getevent -lt {self.node}"],
            stdout=subprocess.PIPE, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)
        self._write(type="start", raw_max=[self.max_x, self.max_y], orientation=self.orientation)
        self._threads = [threading.Thread(target=t, daemon=True) for t in (self._capture_loop, self._event_loop)]
        for t in self._threads:
            t.start()
        self.log(f"Đang ghi vào data/recordings/{self.dir.name}")

    def stop(self):
        if self._stop.is_set():
            return
        self._stop.set()
        if self._proc:
            self._proc.kill()
        for t in self._threads:
            t.join(timeout=8)
        try:
            (self.dir / "cuoi.png").write_bytes(self.dev._adb("exec-out", "screencap", "-p"))
        except (DeviceError, OSError) as e:
            self.log(f"Không chụp được ảnh cuối: {e}")
        self._write(type="end", image="cuoi.png")
        self.log(f"Đã ghi xong {self.count} thao tác.")

    @property
    def running(self):
        return not self._stop.is_set()

    def mark(self, label):
        """Đánh dấu bắt đầu một mục daily, ví dụ 'Giải Đấu'."""
        self.label = label
        self._write(type="mark", label=label)
        self.log(f"  Mục: {label}")

    # ---- bên trong --------------------------------------------------------
    def _find_touchscreen(self):
        self.node, self.max_x, self.max_y = find_touchscreen(self.dev)
        m = re.search(r"SurfaceOrientation:\s*(\d)", self.dev.shell("dumpsys input"))
        self.orientation = int(m.group(1)) if m else 1

    def _write(self, **data):
        data = {"t": round(time.monotonic() - self._t0, 2), **data}
        with self._lock, open(self.dir / "steps.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(data, ensure_ascii=False) + "\n")

    def _capture_loop(self):
        errors = 0
        while not self._stop.is_set():
            began = time.monotonic()
            try:
                png = self.dev._adb("exec-out", "screencap", "-p")
                errors = 0
            except DeviceError as e:
                errors += 1
                if errors in (1, 10):
                    self.log(f"Lỗi chụp màn hình khi ghi: {e}")
                self._stop.wait(1)
                continue
            if png:
                self._frames = [*self._frames[-1:], (began, time.monotonic(), png)]
                if began - self._last_saved > IDLE_FRAME_SEC:  # cho thấy lúc chờ trận, chờ tải
                    name = f"cho_{int(began - self._t0):05d}.png"
                    self._save(name, png)
                    self._write(type="idle", image=name)
            self._stop.wait(0.4)  # chụp dồn dập hơn có thể làm game đứng hình

    def _save(self, name, png):
        (self.dir / name).write_bytes(png)
        self._last_saved = time.monotonic()

    def _event_loop(self):
        parser = TouchParser(self._on_down, self._on_up)
        for line in self._proc.stdout:
            if self._stop.is_set():
                return
            parser.feed(line.decode("utf-8", "replace"))
        if not self._stop.is_set():
            self.log("Mất kết nối đọc cú chạm. Hãy dừng và ghi lại.")

    def _on_down(self):
        now = time.monotonic()
        # Chỉ lấy khung đã chụp xong trước khi chạm, để ảnh là màn hình lúc người chơi quyết định bấm.
        done = [png for _, end, png in self._frames if end <= now]
        self._pending = (now, done[-1] if done else None)

    def _on_up(self, rx1, ry1, rx2, ry2):
        if not self._pending:
            return
        began, png = self._pending
        self._pending = None
        self.count += 1
        args = (self.max_x, self.max_y, self.orientation)
        x1, y1 = to_screen(rx1, ry1, *args)
        x2, y2 = to_screen(rx2, ry2, *args)
        swipe = abs(x2 - x1) + abs(y2 - y1) > SWIPE_PX
        step = {"type": "swipe" if swipe else "tap", "n": self.count, "label": self.label, "x": x1, "y": y1,
                "ms": int((time.monotonic() - began) * 1000), "raw": [rx1, ry1, rx2, ry2]}
        if swipe:
            step.update(x2=x2, y2=y2)
        if png:
            step["image"] = f"{self.count:04d}.png"
            self._save(step["image"], png)
        self._write(**step)
        self.log(f"  {self.count}. {'vuốt' if swipe else 'chạm'} ({x1}, {y1})")
