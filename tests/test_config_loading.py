"""Tests for layered config loading: Config class < config.py < .env < env vars."""

import ast
from pathlib import Path

import pytest

from bot.core import config_manager
from bot.core.config_manager import Config

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REQUIRED = {
    "BOT_TOKEN": "123:abc",
    "OWNER_ID": "1",
    "TELEGRAM_API": "2",
    "TELEGRAM_HASH": "hash",
}
TOUCHED_KEYS = list(REQUIRED) + ["SUDO_USERS", "DATABASE_URL", "STATUS_LIMIT", "MEDIA_GROUP"]


@pytest.fixture
def clean_config(monkeypatch, tmp_path):
    """Snapshot Config, isolate env and .env, restore afterwards."""
    snapshot = {key: getattr(Config, key) for key in TOUCHED_KEYS}
    for key in TOUCHED_KEYS:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(config_manager, "DOTENV_PATH", tmp_path / ".env")
    yield tmp_path
    for key, value in snapshot.items():
        setattr(Config, key, value)


def _set_required(monkeypatch):
    for key, value in REQUIRED.items():
        monkeypatch.setenv(key, value)


class TestDefaultsFile:
    def test_config_py_has_only_literal_assignments(self):
        tree = ast.parse((PROJECT_ROOT / "config.py").read_text(encoding="utf-8"))
        for node in tree.body:
            assert isinstance(node, ast.Assign), f"line {node.lineno}: only assignments allowed"
            ast.literal_eval(node.value)

    def test_config_py_keys_are_valid_config_attrs(self):
        tree = ast.parse((PROJECT_ROOT / "config.py").read_text(encoding="utf-8"))
        for node in tree.body:
            name = node.targets[0].id
            assert hasattr(Config, name), f"{name} is not a Config attribute"
            value = ast.literal_eval(node.value)
            assert isinstance(value, type(getattr(Config, name))), f"{name} type mismatch"


class TestPrecedence:
    def test_env_var_overrides_defaults(self, clean_config, monkeypatch):
        _set_required(monkeypatch)
        monkeypatch.setenv("SUDO_USERS", "111 222")
        Config.load()
        assert Config.SUDO_USERS == "111 222"
        assert Config.OWNER_ID == 1

    def test_dotenv_file_is_loaded(self, clean_config, monkeypatch):
        _set_required(monkeypatch)
        (clean_config / ".env").write_text('DATABASE_URL="mongodb://db"\nSTATUS_LIMIT=9\n')
        Config.load()
        assert Config.DATABASE_URL == "mongodb://db"
        assert Config.STATUS_LIMIT == 9

    def test_process_env_wins_over_dotenv(self, clean_config, monkeypatch):
        _set_required(monkeypatch)
        (clean_config / ".env").write_text("STATUS_LIMIT=9\n")
        monkeypatch.setenv("STATUS_LIMIT", "3")
        Config.load()
        assert Config.STATUS_LIMIT == 3

    def test_empty_env_keeps_default(self, clean_config, monkeypatch):
        _set_required(monkeypatch)
        monkeypatch.setenv("STATUS_LIMIT", "")
        Config.load()
        assert Config.STATUS_LIMIT == 4

    def test_false_string_overrides(self, clean_config, monkeypatch):
        _set_required(monkeypatch)
        Config.MEDIA_GROUP = True
        monkeypatch.setenv("MEDIA_GROUP", "False")
        Config.load()
        assert Config.MEDIA_GROUP is False

    def test_missing_required_raises(self, clean_config, monkeypatch):
        Config.BOT_TOKEN = ""
        with pytest.raises(ValueError):
            Config.load()


class TestDeployConfig:
    def test_snapshot_contains_env_values(self, clean_config, monkeypatch):
        _set_required(monkeypatch)
        monkeypatch.setenv("SUDO_USERS", "111")
        Config.load()
        snapshot = Config.get_deploy_config()
        assert snapshot["SUDO_USERS"] == "111"
        assert snapshot["OWNER_ID"] == 1

    def test_snapshot_is_serializable_values_only(self, clean_config, monkeypatch):
        _set_required(monkeypatch)
        Config.load()
        allowed = (str, int, float, bool, list, dict)
        assert all(isinstance(v, allowed) for v in Config.get_deploy_config().values())

    def test_snapshot_not_exported_by_get_all(self, clean_config, monkeypatch):
        _set_required(monkeypatch)
        Config.load()
        assert all(not key.startswith("_") for key in Config.get_all())


class TestProcessValueKeepsFalsy:
    def test_false_bool_is_kept(self):
        assert Config._process_config_value("MEDIA_GROUP", False) is False

    def test_zero_int_is_kept(self):
        assert Config._process_config_value("QUEUE_ALL", 0) == 0

    def test_whitespace_string_is_unset(self):
        assert Config._process_config_value("BOT_TOKEN", "   ") is None
