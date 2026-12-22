import json
from datetime import datetime

import pytest

from drdaily import bot as B
from drdaily import config, journal, store


def test_broken_settings_come_back_from_the_backup(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PATH", tmp_path / "config.json")
    cfg = config.load()
    cfg.update(enabled={"odin": True}, schedule_on=True)
    config.save(cfg)
    text = config.PATH.read_text(encoding="utf-8")
    for broken in (text[:len(text) // 2], "", "[]", "\0" * 50):
        config.PATH.write_text(broken, encoding="utf-8")
        assert config.load() == cfg
        assert "khôi phục" in store.take_notes()[0]
        assert config.PATH.read_text(encoding="utf-8") == text
        assert config.load() == cfg and store.take_notes() == []


def test_broken_file_without_a_backup_is_kept_and_reported(tmp_path):
    path = tmp_path / "s.json"
    path.write_text('{"day": ', encoding="utf-8")
    assert store.load(path) == {}
    assert "không có bản dự phòng" in store.take_notes()[0]
    assert (tmp_path / "s.json.hong").read_text(encoding="utf-8") == '{"day": '


def test_missing_file_is_a_fresh_start_even_with_a_backup(tmp_path):
    store.save(tmp_path / "s.json", {"a": 1})
    (tmp_path / "s.json").unlink()
    assert store.load(tmp_path / "s.json") == {} and store.take_notes() == []


def test_interrupted_write_leaves_the_old_file(tmp_path, monkeypatch):
    path = tmp_path / "s.json"
    store.save(path, {"a": 1})
    monkeypatch.setattr(store.os, "fsync", lambda _: (_ for _ in ()).throw(OSError("mất điện")))
    with pytest.raises(OSError):
        store.save(path, {"a": 2})
    assert json.loads(path.read_text(encoding="utf-8")) == {"a": 1}
    assert not list(tmp_path.glob("*.tmp"))


def test_broken_state_still_remembers_a_spending_flow(tmp_path):
    state = B.State(tmp_path / "state.json")
    state.mark("gia_cong", "đang chạy")
    state.path.write_text("{", encoding="utf-8")
    assert state.today() == {"gia_cong": "đang chạy"}


def test_journal_keeps_two_weeks_and_leaves_other_files(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "FOLDER", tmp_path)
    for name in ("2026-12-08.log", "2026-12-09.log", "ghi_chu.log"):
        (tmp_path / name).write_text("cũ\n", encoding="utf-8")
    journal.write("▶ Odin", datetime(2026, 12, 22, 5, 10, 3))
    journal.write("✔ Odin", datetime(2026, 12, 22, 5, 11, 0))
    assert sorted(p.name for p in tmp_path.iterdir()) == ["2026-12-09.log", "2026-12-22.log", "ghi_chu.log"]
    assert (tmp_path / "2026-12-22.log").read_text(encoding="utf-8") == "05:10:03  ▶ Odin\n05:11:00  ✔ Odin\n"


def test_journal_that_cannot_write_is_silent(tmp_path, monkeypatch):
    (tmp_path / "f").write_text("", encoding="utf-8")
    monkeypatch.setattr(journal, "FOLDER", tmp_path / "f")
    journal.write("x")
