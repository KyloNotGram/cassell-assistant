import copy
import json

import pytest

from drdaily import config
from drdaily.bot import load_flows


def test_round_trip_keeps_own_instance(tmp_path):
    cfg = {**copy.deepcopy(config.DEFAULTS), "instance": "2", "enabled": {"a": True}, "options": {"a": {"x": "1", "y": ["b"]}}}
    config.write(cfg, tmp_path / "c.json")
    assert config.read(tmp_path / "c.json", {"instance": "5"}) == {**cfg, "instance": "5"}


@pytest.mark.parametrize("bad", [
    {"speed": "Bay"}, {"catch_up_delay": -1}, {"catch_up_delay": "5"}, {"theme": 1}, {"allow_spend": "true"}, {"schedule_time": "25:00"}, {"enabled": {"a": 1}}, {"enabled": []},
    {"options": {"a": "x"}}, {"options": {"a": {"x": {}}}}, {"schedules": {"tham_hiem": {"days": [9]}}}, {"schedules": {"tham_hiem": 1}}])
def test_broken_file_is_refused(tmp_path, bad):
    path = tmp_path / "c.json"
    path.write_text(json.dumps({config.MARK: 1, **bad}), encoding="utf-8")
    with pytest.raises(config.ConfigError):
        config.read(path, config.DEFAULTS)


def test_not_a_config(tmp_path):
    for text in ("", "[]", "{}", "chữ"):
        (tmp_path / "c.json").write_text(text, encoding="utf-8")
        with pytest.raises(config.ConfigError):
            config.read(tmp_path / "c.json", config.DEFAULTS)


def test_names_are_safe():
    assert config.clean_name("../a:b?") == "ab" and config.clean_name(" con ") == "" and config.clean_name("Acc 2.") == "Acc 2"


def test_everything_starts_off(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PATH", tmp_path / "chua_co.json")
    cfg, flows = config.load(), load_flows()
    assert not any(config.is_enabled(cfg, f) for f in flows)
    assert not any(v for v in cfg.values() if type(v) is bool) and not cfg["schedules"]["tham_hiem"]["on"]


def test_settings_from_before_keep_running_the_same(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PATH", tmp_path / "c.json")
    config.PATH.write_text(json.dumps({"enabled": {"odin": False, "cao_toc": True}}), encoding="utf-8")
    cfg = config.load()
    on = {f["id"] for f in load_flows() if config.is_enabled(cfg, f)}
    assert on == set(config.OLD_ON) - {"odin"} | {"cao_toc"} and cfg["background"]
    config.save({**cfg, "enabled": {}})  # đã là định dạng mới thì không bật lại
    assert config.load()["enabled"] == {}
