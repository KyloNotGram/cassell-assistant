"""Tự cập nhật bản exe từ GitHub Releases.

Tải bản mới đặt cạnh exe đang chạy, đối chiếu SHA-256, cho chạy thử, và chỉ thay exe lúc ứng dụng thoát:
bản exe còn đọc mã từ chính tệp của nó khi đang chạy.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from . import FROZEN, REPO, VERSION

API = f"https://api.github.com/repos/{REPO}/releases/latest"
ASSET = "CassellAssistant.exe"
AFTER = "sau_cap_nhat"  # tham số cho bản vừa được mở lại sau khi cập nhật
EVERY = 6 * 3600
RETRY = 30 * 60  # lần trước lỗi (mất mạng...) thì thử lại sớm hơn
EXE = Path(sys.executable)


class UpdateError(Exception):
    pass


def staged():
    return EXE.with_name(EXE.stem + ".moi.exe")


def old():
    return EXE.with_name(EXE.stem + ".cu.exe")


def number(text):
    """"v1.2.0" -> (1, 2, 0), None nếu không phải số phiên bản."""
    m = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", text.strip())
    return tuple(map(int, m.groups())) if m else None


def _open(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "CassellAssistant"}), timeout=30)


def latest():
    """(phiên bản, địa chỉ tải, sha256, có gì mới) nếu có bản mới hơn, không thì None."""
    try:
        with _open(API) as r:
            data = json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 404:  # GitHub trả 404 cả khi kho riêng tư
            raise UpdateError("không thấy bản phát hành nào (kho riêng tư hoặc chưa đăng bản nào)") from e
        raise
    found = number(data.get("tag_name", ""))
    if not found or found <= number(VERSION):
        return None
    for asset in data.get("assets", ()):
        if asset["name"] == ASSET:
            kind, _, digest = (asset.get("digest") or "").partition(":")
            if kind != "sha256" or not digest:
                raise UpdateError("bản mới không có mã kiểm tra")
            return ".".join(map(str, found)), asset["browser_download_url"], digest, notes(data.get("body"))
    raise UpdateError("bản phát hành mới chưa có tệp exe")


def notes(body):
    """Nội dung bản phát hành thành vài dòng chữ thường."""
    lines = [re.sub(r"[*`]", "", line).strip() for line in (body or "").splitlines()]
    lines = [re.sub(r"^(#+|-)\s+", lambda m: "• " if m[1] == "-" else "", line) for line in lines if line]
    return "\n".join(lines[:8])[:600]


def _digest(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _environment():
    """Để exe mới tự giải nén, không dùng lại thư mục tạm của bản đang chạy."""
    return {**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"}


def download(url, digest, progress=lambda percent: None):
    path = staged()
    if path.exists() and _digest(path) == digest:
        return
    part = path.with_suffix(".tai")
    try:
        with _open(url) as r, open(part, "wb") as f:
            total, done, shown = getattr(r, "length", None), 0, 0
            while block := r.read(1 << 18):
                f.write(block)
                done += len(block)
                if total and done * 100 // total >= shown + 5:
                    shown = done * 100 // total
                    progress(shown)
        if _digest(part) != digest:
            raise UpdateError("tệp tải về bị hỏng")
        os.replace(part, path)
    finally:
        part.unlink(missing_ok=True)


def check_runs(version):
    """Chạy thử bản mới: bản không mở nổi mà đã thay vào thì lịch hẹn sẽ lặng lẽ ngừng chạy."""
    try:
        ok = subprocess.run([str(staged()), "thu"], env=_environment(), timeout=180).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        ok = False
    if not ok:
        staged().unlink(missing_ok=True)
        raise UpdateError(f"bản {version} không mở được trên máy này")


def self_test():
    """Nạp mọi thứ ứng dụng cần mà không ghi gì và không chạm vào game. 0 là ổn."""
    try:
        import tkinter
        from . import gui, reader, theme, vision  # noqa: F401
        from .bot import load_flows
        root = tkinter.Tk()
        root.withdraw()
        root.iconbitmap(str(theme.app_icon()))
        root.destroy()
        return 0 if load_flows() and vision.Templates().names() and reader.Reader().glyphs else 1
    except Exception:
        return 1


def swap():
    """Thay exe bằng bản đã tải. Không thay được thì giữ nguyên bản cũ."""
    try:
        old().unlink(missing_ok=True)
        os.rename(EXE, old())
    except OSError:
        return False
    try:
        os.rename(staged(), EXE)
        return True
    except OSError:
        os.rename(old(), EXE)
        return False


def clean():
    """Xóa exe cũ sau khi cập nhật. Tiến trình cũ có thể chưa tắt hẳn nên thử vài lần."""
    def work():
        for _ in range(20):
            try:
                old().unlink(missing_ok=True)
                return
            except OSError:
                time.sleep(3)
    if FROZEN:
        threading.Thread(target=work, daemon=True).start()


class Updater:
    """say(trạng thái, câu) được gọi từ luồng riêng."""

    def __init__(self, say):
        self.say = say
        self.ready = None  # phiên bản đã tải và chạy thử xong
        self.thread = None

    def start(self):
        if not self.ready and not (self.thread and self.thread.is_alive()):
            self.thread = threading.Thread(target=self._work, daemon=True)
            self.thread.start()

    def _work(self):
        try:
            self.say("đang", "Đang tìm bản mới...")
            found = latest()
            if not found:
                self.say("nghỉ", f"Bạn đang dùng bản mới nhất ({VERSION}).")
                return
            version, url, digest, news = found
            self.say("đang", f"Đang tải bản {version}...")
            download(url, digest, lambda n: self.say("đang", f"Đang tải bản {version}: {n}%"))
            self.say("đang", f"Đang chạy thử bản {version}...")
            check_runs(version)
            self.ready = version
            self.say("xong", f"Đã tải bản {version}. Sẽ cài khi ứng dụng ẩn và rảnh, hoặc lúc thoát." + (f"\n{news}" if news else ""))
        except (OSError, ValueError, KeyError, UpdateError) as e:
            self.say("lỗi", f"Chưa cập nhật được: {e}")

    def finish(self, command=None):
        """Gọi sau khi cửa sổ đã đóng. command: mở lại ứng dụng với lệnh này."""
        if self.ready:
            swap()
        if command:
            subprocess.Popen([str(EXE), command, AFTER], env=_environment(), cwd=EXE.parent)
