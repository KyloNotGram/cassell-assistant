"""Tự cập nhật: chỉ nhận bản mới hơn, đúng mã kiểm tra, và thay exe không làm mất bản đang dùng."""
import hashlib
import io
import json
import urllib.error

import pytest

from drdaily import gui, update
from test_gui import app  # noqa: F401

NEW = b"ban moi"
SHA = hashlib.sha256(NEW).hexdigest()


@pytest.fixture
def exe(monkeypatch, tmp_path):
    path = tmp_path / "Cassell.exe"
    path.write_bytes(b"ban cu")
    monkeypatch.setattr(update, "EXE", path)
    monkeypatch.setattr(update, "VERSION", "1.2.0")
    return path


def serve(monkeypatch, tag="v1.10.0", digest="sha256:" + SHA, name=update.ASSET, body=NEW):
    release = {"tag_name": tag, "body": "## Mới\r\n\r\n- Thêm **lịch**", "assets": [{"name": name, "digest": digest, "browser_download_url": "x"}]}
    monkeypatch.setattr(update, "_open", lambda url: io.BytesIO(json.dumps(release).encode() if url == update.API else body))


def said(monkeypatch):
    out = []
    u = update.Updater(lambda *a: out.append(a))
    u._work()
    return u, out[-1][0]


def test_new_version_is_staged_then_swapped(exe, monkeypatch):
    serve(monkeypatch)
    monkeypatch.setattr(update, "check_runs", lambda v: None)
    u, state = said(monkeypatch)
    assert state == "xong" and u.ready == "1.10.0" and exe.read_bytes() == b"ban cu"
    u.finish()
    assert exe.read_bytes() == NEW and update.old().read_bytes() == b"ban cu" and not update.staged().exists()


@pytest.mark.parametrize("release,state", [
    ({"tag": "v1.2.0"}, "nghỉ"), ({"tag": "v1.1.9"}, "nghỉ"), ({"tag": "thu-nghiem"}, "nghỉ"), ({"digest": None}, "lỗi"),
    ({"name": "khac.zip"}, "lỗi"), ({"body": b"hong"}, "lỗi")])
def test_anything_else_is_left_alone(exe, monkeypatch, release, state):
    serve(monkeypatch, **release)
    u, got = said(monkeypatch)
    assert got == state and not u.ready and [p.name for p in exe.parent.iterdir()] == [exe.name]


def test_notes_and_progress(exe, monkeypatch):
    serve(monkeypatch)
    assert update.latest()[3] == "Mới\n• Thêm lịch" and update.notes(None) == ""
    seen, body = [], io.BytesIO(NEW * 200_000)
    body.length = len(NEW) * 200_000
    monkeypatch.setattr(update, "_open", lambda url: body)
    update.download("x", hashlib.sha256(NEW * 200_000).hexdigest(), seen.append)
    assert seen == sorted(set(seen)) and seen[-1] == 100


def test_error_is_retried_sooner(app):  # noqa: F811
    app.next_check = gui.time.monotonic() + update.EVERY
    app._update_said("lỗi", "mất mạng")
    assert app.next_check <= gui.time.monotonic() + update.RETRY


def test_no_release_yet_and_no_network(exe, monkeypatch):
    for error, state in ((urllib.error.HTTPError("x", 404, "", {}, None), "lỗi"), (urllib.error.URLError("mất mạng"), "lỗi")):
        def fail(url):
            raise error
        monkeypatch.setattr(update, "_open", fail)
        assert said(monkeypatch)[1] == state


def test_version_that_cannot_start_is_dropped(exe, monkeypatch):
    serve(monkeypatch)  # b"ban moi" không phải tệp chạy được
    u, state = said(monkeypatch)
    assert state == "lỗi" and not u.ready and not update.staged().exists()


def test_failed_swap_keeps_the_old_one(exe):
    assert not update.swap() and exe.read_bytes() == b"ban cu"


def test_restarts_only_when_hidden_and_idle(app, monkeypatch):  # noqa: F811
    monkeypatch.setattr(gui, "FROZEN", True)
    app.cfg["auto_update"] = True
    restarts = []
    monkeypatch.setattr(app, "_restart", restarts.append)
    app.updater.ready = "9.9.9"
    now = gui.datetime.fromisoformat("2026-12-14 12:00:00")
    assert app._can_restart(now)
    for name, value in (("paused", True), ("due", ["ngay"]), ("waiting", {"giai_dau"}), ("worker", object())):
        before = getattr(app, name)
        setattr(app, name, value)
        assert not app._can_restart(now)
        setattr(app, name, before)
    app.cfg.update(schedule_on=True, schedule_time="12:02")
    assert not app._can_restart(now)
    app.cfg["schedule_on"] = False
    app.deiconify()
    app._check_update()
    assert not restarts
    app.withdraw()
    app._check_update()
    assert restarts == ["nen"]
    app.cfg["auto_update"] = False
    app._check_update()
    assert len(restarts) == 1
