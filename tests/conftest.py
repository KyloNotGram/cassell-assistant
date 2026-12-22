"""Tcl trên Windows thỉnh thoảng báo không đọc được tệp .tcl của chính nó dù tệp vẫn còn: chỉ riêng lỗi đó thì tạo lại cửa sổ."""
import time
import tkinter

import pytest

_create = tkinter.Tk.__init__
BROKEN = ("installed properly", "couldn't read file", "tcl_findLibrary")  # các dạng của cùng một lỗi nạp tệp


def _patient(self, *args, **kwargs):
    for attempt in range(4):
        try:
            return _create(self, *args, **kwargs)
        except tkinter.TclError as e:
            if attempt == 3 or not any(b in str(e) for b in BROKEN):
                raise
            time.sleep(0.5)


tkinter.Tk.__init__ = _patient


@pytest.fixture(autouse=True)
def _own_journal(tmp_path, monkeypatch):
    """Kiểm thử không được ghi vào nhật ký thật trong data/logs."""
    from drdaily import journal, store
    monkeypatch.setattr(journal, "FOLDER", tmp_path / "logs")
    store.take_notes()
