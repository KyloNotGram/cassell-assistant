"""Khởi động cùng Windows: một dòng trong khóa Run của người dùng hiện tại, không cần quyền quản trị.

Registry là nơi duy nhất ghi trạng thái này, vì người dùng còn có thể tắt nó trong Task Manager.
"""
import sys
import winreg
import zlib
from pathlib import Path

from . import FROZEN, HOME

RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
APPROVED = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"  # Task Manager ghi bật/tắt ở đây
# Mỗi thư mục một tên: chạy nhiều acc là chép cả thư mục ra, các bản không được ghi đè nhau.
NAME = f"CassellAssistant-{zlib.crc32(str(HOME).lower().encode()):08x}"


def command():
    if FROZEN:
        return f'"{sys.executable}" nen'
    return f'"{Path(sys.executable).with_name("pythonw.exe")}" "{HOME / "chay_nen.pyw"}"'


def _read(path):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as key:
            return winreg.QueryValueEx(key, NAME)[0]
    except OSError:
        return None


def _delete(path):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, NAME)
    except FileNotFoundError:
        pass


def enabled():
    blocked = _read(APPROVED)
    return _read(RUN) == command() and not (blocked and blocked[0] & 1)  # số lẻ: bị tắt trong Task Manager


def switch(on):
    """Bật hoặc tắt. Không ghi được thì OSError."""
    if on:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN) as key:
            winreg.SetValueEx(key, NAME, 0, winreg.REG_SZ, command())
    else:
        _delete(RUN)
    _delete(APPROVED)
