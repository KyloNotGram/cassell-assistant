"""Tìm hình mẫu trong ảnh chụp màn hình."""
import ctypes
import os
import time
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from . import TEMPLATES

DEFAULT_THRESHOLD = 0.86
# TM_CCOEFF_NORMED bỏ qua độ sáng, nên nút bị popup che mờ vẫn khớp gần 1.0.
# Chênh lệch màu trung bình lớn hơn mức này nghĩa là nút đang bị che, không bấm được.
MAX_COLOR_DIFF = 45
cv2.setNumThreads(1)  # máy chạy giả lập thường sát trần bộ nhớ


@dataclass(frozen=True)
class Match:
    x: int
    y: int
    w: int
    h: int
    score: float

    @property
    def center(self):
        return self.x + self.w // 2, self.y + self.h // 2


def read_image(path):
    """cv2.imread không đọc được đường dẫn có dấu trên Windows."""
    return cv2.imdecode(np.fromfile(str(path), np.uint8), cv2.IMREAD_COLOR)


def write_image(path, img):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    ok, buf = cv2.imencode(path.suffix, img)
    if not ok:
        raise ValueError(f"Không ghi được ảnh {path}")
    buf.tofile(str(path))


def free_commit_mb():
    """Bộ nhớ còn cấp phát được (RAM + pagefile). Cạn thì OpenCV sập ngang chứ không báo lỗi."""
    class Status(ctypes.Structure):
        _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
            (n, ctypes.c_ulonglong) for n in ("phys", "phys_free", "commit", "commit_free", "virt", "virt_free", "ext")]
    st = Status(length=ctypes.sizeof(Status))
    if os.name != "nt" or not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st)):
        return 1 << 20
    return st.commit_free >> 20


def _match_gray(screen, tpl):
    """So khớp ảnh xám: ảnh màu cần mảng tạm 22MB, dễ lỗi khi RAM gần cạn."""
    for attempt in range(4):
        try:
            return cv2.matchTemplate(screen, tpl, cv2.TM_CCOEFF_NORMED)
        except cv2.error as e:
            if e.code != cv2.Error.StsNoMem or attempt == 3:
                raise
            time.sleep(1.5)


class Templates:
    def __init__(self, folder=TEMPLATES):
        self.folder = Path(folder)
        self._cache = {}
        self._gray = (None, None)  # ảnh xám của màn hình vừa xét, dùng chung cho mọi mẫu

    def _screen_gray(self, screen):
        if self._gray[0] is not screen:
            self._gray = (screen, cv2.cvtColor(screen, cv2.COLOR_BGR2GRAY))
        return self._gray[1]

    def names(self):
        return sorted(p.stem for p in self.folder.glob("*.png"))

    def get(self, name):
        path = self.folder / f"{name}.png"
        if not path.exists():
            raise KeyError(f"Thiếu hình mẫu '{name}'. Hãy cắt ở thẻ Cắt mẫu.")
        stamp = path.stat().st_mtime_ns
        if self._cache.get(name, (None,))[0] != stamp:
            img = read_image(path)
            self._cache[name] = (stamp, img, cv2.cvtColor(img, cv2.COLOR_BGR2GRAY))
        return self._cache[name][1]

    def find_all(self, screen, name, threshold=DEFAULT_THRESHOLD, region=None, any_color=False):
        """Mọi vị trí khớp, từ trên xuống dưới. region = [x1, y1, x2, y2].

        any_color=True: chấp nhận cả khi hình bị popup phủ mờ.
        """
        tpl = self.get(name)
        h, w = tpl.shape[:2]
        gray = self._screen_gray(screen)
        ox = oy = 0
        if region:
            x1, y1, x2, y2 = region
            ox, oy = max(0, x1), max(0, y1)
            screen, gray = screen[oy:y2, ox:x2], gray[oy:y2, ox:x2]
        if screen.shape[0] < h or screen.shape[1] < w:
            return []
        res = _match_gray(gray, self._cache[name][2])
        np.nan_to_num(res, copy=False, nan=0.0, posinf=0.0, neginf=0.0)
        found = []
        while True:
            _, score, _, (x, y) = cv2.minMaxLoc(res)
            if score < threshold:
                break
            patch = screen[y:y + h, x:x + w].astype(np.int16)
            if any_color or np.abs(patch - tpl).mean() <= MAX_COLOR_DIFF:
                found.append(Match(x + ox, y + oy, w, h, float(score)))
            # Xóa vùng quanh điểm vừa tìm để không đếm trùng.
            res[max(0, y - h // 2):y + h // 2 + 1, max(0, x - w // 2):x + w // 2 + 1] = 0
        return sorted(found, key=lambda m: (m.y, m.x))

    def is_dimmed(self, screen, name):
        """Hình có trên màn nhưng đang bị popup phủ mờ.

        So phần sáng nhất (chữ, biểu tượng trắng) chứ không so cả nền, vì nền thay đổi theo từng màn hình.
        """
        tpl = self.get(name)
        found = self.find_all(screen, name, any_color=True)
        return bool(found) and all(
            np.percentile(screen[m.y:m.y + m.h, m.x:m.x + m.w], 97) < 0.65 * np.percentile(tpl, 97) for m in found)

    def find(self, screen, name, threshold=DEFAULT_THRESHOLD, region=None, any_color=False):
        found = self.find_all(screen, name, threshold, region, any_color)
        return max(found, key=lambda m: m.score) if found else None
