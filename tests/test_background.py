"""Chạy nền và khởi động cùng Windows. Registry thật không bị đụng tới: mỗi kiểm thử dùng khóa riêng rồi xóa."""
import winreg

import pytest

from drdaily import autostart, config, gui
from test_gui import app, until  # noqa: F401

KEY = r"Software\CassellAssistantTest"


@pytest.fixture
def registry(monkeypatch):
    monkeypatch.setattr(autostart, "RUN", KEY + r"\Run")
    monkeypatch.setattr(autostart, "APPROVED", KEY + r"\Approved")
    yield
    for sub in (r"\Run", r"\Approved", ""):
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, KEY + sub)
        except FileNotFoundError:
            pass


def test_autostart_on_off(registry):
    assert not autostart.enabled()
    autostart.switch(False)  # tắt khi chưa từng bật thì không lỗi
    autostart.switch(True)
    assert autostart.enabled() and "pythonw.exe" in autostart.command() and (autostart.HOME / "chay_nen.pyw").exists()
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, autostart.APPROVED) as key:  # người dùng tắt trong Task Manager
        winreg.SetValueEx(key, autostart.NAME, 0, winreg.REG_BINARY, b"\x03" + bytes(11))
    assert not autostart.enabled()
    autostart.switch(True)
    assert autostart.enabled()
    autostart.switch(False)
    assert not autostart.enabled()


def test_background_stays_with_this_machine(tmp_path):
    config.write({**config.DEFAULTS, "background": False}, tmp_path / "c.json")
    assert config.read(tmp_path / "c.json", {"instance": "0", "background": True})["background"] is True


class FakeTray:
    hwnd, said = 1, 0

    def notify(self, text):
        self.said += 1

    def close(self):
        self.hwnd = None


def test_close_hides_and_tray_brings_back(registry, app, monkeypatch):  # noqa: F811
    app.tray = FakeTray()
    quits = []
    monkeypatch.setattr(app, "_quit", lambda: quits.append(1))
    app.deiconify()
    for _ in range(2):
        app._close()
        assert app.state() == "withdrawn" and not quits
        app.events.put(("tray", "show"))
        until(app, lambda: app.state() == "normal")
    assert app.tray.said == 1
    app.events.put(("tray", "quit"))
    until(app, lambda: quits)
    app.background.deselect()
    app._save_settings()
    app._close()
    assert len(quits) == 2 and config.load()["background"] is False


def test_autostart_switch_in_settings(registry, app):  # noqa: F811
    app.autostart.select()
    app._save_autostart()
    assert autostart.enabled()
    app.autostart.deselect()
    app._save_autostart()
    assert not autostart.enabled()
