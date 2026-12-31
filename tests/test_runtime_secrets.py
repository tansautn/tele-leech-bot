"""Tests for runtime_secrets: generated once, reused, private file, HMAC pin."""

import json
import stat

from runtime_secrets import SECRET_GENERATORS, load_runtime_secrets, verify_web_pin, web_pin


class TestLoadRuntimeSecrets:
    def test_generates_all_on_first_start(self, tmp_path):
        path = tmp_path / ".runtime_secrets.json"
        data = load_runtime_secrets(path)
        assert set(SECRET_GENERATORS) <= set(data)
        assert all(data[k] for k in SECRET_GENERATORS)
        assert path.exists()

    def test_reuses_existing_values(self, tmp_path):
        path = tmp_path / ".runtime_secrets.json"
        first = load_runtime_secrets(path)
        second = load_runtime_secrets(path)
        assert first == second

    def test_fills_only_missing_keys(self, tmp_path):
        path = tmp_path / ".runtime_secrets.json"
        path.write_text(json.dumps({"aria2_rpc_secret": "keep-me"}))
        data = load_runtime_secrets(path)
        assert data["aria2_rpc_secret"] == "keep-me"
        assert data["qbit_password"]

    def test_file_is_private(self, tmp_path):
        path = tmp_path / ".runtime_secrets.json"
        load_runtime_secrets(path)
        assert stat.S_IMODE(path.stat().st_mode) == 0o600

    def test_corrupt_file_is_regenerated(self, tmp_path):
        path = tmp_path / ".runtime_secrets.json"
        path.write_text("{not json")
        data = load_runtime_secrets(path)
        assert data["web_pin_secret"]

    def test_no_hardcoded_defaults(self, tmp_path):
        data = load_runtime_secrets(tmp_path / ".runtime_secrets.json")
        assert "mltb" not in data.values()
        assert "mltbmltb" not in data.values()


class TestWebPin:
    def test_pin_is_8_digits_and_stable(self):
        pin = web_pin("abc123", "secret")
        assert len(pin) == 8 and pin.isdigit()
        assert pin == web_pin("abc123", "secret")

    def test_pin_depends_on_secret(self):
        assert web_pin("abc123", "s1") != web_pin("abc123", "s2")

    def test_pin_not_derived_from_gid_digits(self):
        gid = "1234abcd5678"
        assert web_pin(gid, "secret") != "1234"

    def test_verify(self):
        pin = web_pin("gid", "secret")
        assert verify_web_pin("gid", pin, "secret")
        assert not verify_web_pin("gid", "00000000", "secret") or pin == "00000000"
