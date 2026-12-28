"""Kết nối giả lập MuMu: tìm máy ảo, chụp màn hình, chạm, vuốt."""
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

import cv2
import numpy as np

from . import GAME_PACKAGE, SCREEN_H, SCREEN_W

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class DeviceError(RuntimeError):
    pass


def _run(args, timeout=20):
    try:
        return subprocess.run(args, capture_output=True, stdin=subprocess.DEVNULL,
                              timeout=timeout, creationflags=NO_WINDOW)
    except subprocess.TimeoutExpired as e:
        raise DeviceError(f"Lệnh quá thời gian: {Path(args[0]).name} {' '.join(args[1:4])}") from e
    except OSError as e:
        raise DeviceError(f"Không chạy được {args[0]}: {e}") from e


def find_mumu_dir():
    """Thư mục cài MuMu, đọc từ registry gỡ cài đặt."""
    if os.name != "nt":
        return None
    import winreg
    base = r"SOFTWARE\{}Microsoft\Windows\CurrentVersion\Uninstall"
    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        for wow in ("", "WOW6432Node\\"):
            try:
                root = winreg.OpenKey(hive, base.format(wow))
            except OSError:
                continue
            with root:
                for i in range(winreg.QueryInfoKey(root)[0]):
                    try:
                        with winreg.OpenKey(root, winreg.EnumKey(root, i)) as k:
                            name = winreg.QueryValueEx(k, "DisplayName")[0]
                            if "mumu" not in name.lower():
                                continue
                            loc = Path(winreg.QueryValueEx(k, "InstallLocation")[0].strip('"'))
                            if loc.is_dir():
                                return loc
                    except OSError:
                        continue
    return None


def decode_raw(raw):
    """Ảnh screencap thô (rộng, cao, kiểu, không gian màu, RGBA...), nhanh hơn PNG. Không đúng dạng thì None."""
    if len(raw) < 16:
        return None
    w, h, fmt = np.frombuffer(raw[:12], np.uint32).tolist()
    if fmt != 1 or len(raw) != 16 + w * h * 4:
        return None
    return cv2.cvtColor(np.frombuffer(raw, np.uint8, offset=16).reshape(h, w, 4), cv2.COLOR_RGBA2BGR)


class Device:
    def __init__(self, instance="0", adb=None, manager=None):
        self.instance = str(instance)
        mumu = find_mumu_dir()
        self.manager = Path(manager) if manager else (mumu / "nx_main" / "MuMuManager.exe" if mumu else None)
        # Ưu tiên adb có sẵn trong PATH: hai bản adb khác phiên bản sẽ giành server của nhau.
        self.adb = adb or shutil.which("adb") or (str(mumu / "nx_main" / "adb.exe") if mumu else None)
        if not self.adb:
            raise DeviceError("Không tìm thấy adb (cần cài MuMu hoặc Android platform-tools).")
        self.serial = None

    # ---- MuMu -------------------------------------------------------------
    def mumu_info(self):
        if not self.manager or not self.manager.exists():
            raise DeviceError("Không tìm thấy MuMuManager.exe.")
        for attempt in range(3):  # MuMu đang khởi động thì lệnh này hay bị quá giờ
            try:
                return self._mumu_info()
            except DeviceError:
                if attempt == 2:
                    raise
                time.sleep(3)

    def _mumu_info(self):
        out = _run([str(self.manager), "info", "-v", self.instance]).stdout.decode("utf-8", "replace")
        try:
            data = json.loads(out)
        except ValueError as e:
            raise DeviceError(f"MuMuManager trả về dữ liệu lạ: {out[:120]!r}") from e
        # "-v all" trả về dict theo số máy, "-v 0" trả thẳng một máy.
        return data.get(self.instance, data)

    def launch_mumu(self):
        _run([str(self.manager), "control", "-v", self.instance, "launch"], timeout=60)

    def shutdown_mumu(self):
        _run([str(self.manager), "control", "-v", self.instance, "shutdown"], timeout=60)

    def kill_mumu(self):
        """Máy ảo treo thì bỏ qua lệnh tắt: ép đóng đúng tiến trình của máy ảo này."""
        pid = self.mumu_info().get("pid")
        if pid:
            _run(["taskkill", "/F", "/FI", f"PID eq {int(pid)}", "/FI", "IMAGENAME eq MuMuNxDevice.exe"])

    # ---- ADB --------------------------------------------------------------
    def connect(self):
        info = self.mumu_info()
        if not info.get("is_android_started"):
            raise DeviceError("MuMu chưa khởi động xong.")
        self.serial = f"{info.get('adb_host_ip', '127.0.0.1')}:{info['adb_port']}"
        error = None
        for attempt in range(12):
            _run([self.adb, "connect", self.serial])
            try:
                if self.shell("echo ok", timeout=10) == "ok":
                    return self.serial
            except DeviceError as e:
                error = e
            # Sau khi MuMu khởi động lại, adb giữ kết nối cũ ở trạng thái offline: phải ngắt rồi nối lại.
            _run([self.adb, "disconnect", self.serial])
            time.sleep(4)
        raise DeviceError(f"Không kết nối được ADB tới {self.serial}. Hãy khởi động lại MuMu.") from error

    def _adb(self, *args, timeout=20):
        if not self.serial:
            raise DeviceError("Chưa kết nối giả lập.")
        r = _run([self.adb, "-s", self.serial, *args], timeout)
        if r.returncode:
            raise DeviceError(r.stderr.decode("utf-8", "replace").strip() or f"adb lỗi {r.returncode}")
        return r.stdout

    def shell(self, cmd, timeout=20):
        return self._adb("shell", cmd, timeout=timeout).decode("utf-8", "replace").strip()

    def screenshot(self):
        error = None
        for _ in range(3):
            try:
                raw = self._adb("exec-out", "screencap", timeout=15)
                img = decode_raw(raw)
                if img is None:  # Android khác có thể dùng kiểu điểm ảnh khác: quay về PNG
                    raw = self._adb("exec-out", "screencap", "-p", timeout=15)
                    img = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR) if raw else None
                if img is not None:
                    return img
            except DeviceError as e:
                error = e
            time.sleep(1)
        raise DeviceError("Không chụp được màn hình giả lập.") from error

    def check_resolution(self, img):
        h, w = img.shape[:2]
        if (w, h) != (SCREEN_W, SCREEN_H):
            raise DeviceError(f"Màn hình đang là {w}x{h}. Hãy chỉnh MuMu về {SCREEN_W}x{SCREEN_H} (game ở chế độ ngang).")

    def tap(self, x, y):
        self.shell(f"input tap {int(x)} {int(y)}")

    def swipe(self, x1, y1, x2, y2, ms=600):
        self.shell(f"input swipe {int(x1)} {int(y1)} {int(x2)} {int(y2)} {int(ms)}")

    def support_button(self):
        """Khung [x1, y1, x2, y2] của nút hỗ trợ nổi (cửa sổ riêng của game, rộng ra khi mở bảng), hoặc None."""
        for window in self.shell("dumpsys window windows").split("Window #")[1:]:
            if f" {GAME_PACKAGE}/" not in window.split("\n", 1)[0] or "mViewVisibility=0x0" not in window:
                continue
            m = re.search(r" frame=\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]", window)
            box = tuple(map(int, m.groups())) if m else None
            if box and 0 < box[3] - box[1] <= 200 and (box[0] <= 0 or box[2] >= SCREEN_W):
                return box
        return None

    def foreground_package(self):
        m = re.search(r"mCurrentFocus=.*?\s([\w.]+)/", self.shell("dumpsys window"))
        return m.group(1) if m else None

    def game_running(self):
        return self.foreground_package() == GAME_PACKAGE

    def stop_game(self):
        self.shell(f"am force-stop {GAME_PACKAGE}")

    def launch_game(self):
        self.shell(f"monkey -p {GAME_PACKAGE} -c android.intent.category.LAUNCHER 1")
