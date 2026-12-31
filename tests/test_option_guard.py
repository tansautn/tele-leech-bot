"""Tests for option_guard allow-lists (default deny)."""

from bot.helper.ext_utils.option_guard import (
    filter_rclone_flags,
    filter_ytdlp_options,
    find_rclone_local_access,
    is_aria2_option_allowed,
    is_qbit_option_allowed,
    is_toggle_allowed,
    parse_rclone_flag_names,
)

YTDLP_EXPORTED = frozenset({"format", "writesubtitles", "netrc_cmd", "external_downloader", "outtmpl", "paths"})
RCLONE_HELP = """
      --buffer-size SizeSuffix   In memory buffer size (default 16Mi)
      --password-command SpaceSepList   Command for supplying password
      --log-file string    Log everything to this file
      --drive-starred-only   Only show files that are starred
      --metadata-mapper SpaceSepList   Program to run to transform metadata
      --transfers int   Number of file transfers to run in parallel
"""


class TestToggle:
    def test_user_key_allowed(self):
        assert is_toggle_allowed("AS_DOCUMENT", is_super_user=False)

    def test_privilege_key_denied_for_normal_user(self):
        assert not is_toggle_allowed("SUDO", is_super_user=False)
        assert not is_toggle_allowed("AUTH", is_super_user=False)

    def test_privilege_key_allowed_for_super_user(self):
        assert is_toggle_allowed("SUDO", is_super_user=True)

    def test_unknown_key_denied_for_everyone(self):
        assert not is_toggle_allowed("THUMBNAIL", is_super_user=True)


class TestYtDlp:
    def test_exported_safe_option_passes(self):
        allowed, rejected = filter_ytdlp_options({"format": "best"}, YTDLP_EXPORTED)
        assert allowed == {"format": "best"} and rejected == []

    def test_dangerous_exported_option_rejected(self):
        _, rejected = filter_ytdlp_options({"netrc_cmd": "id", "external_downloader": {"default": "curl"}}, YTDLP_EXPORTED)
        assert set(rejected) == {"netrc_cmd", "external_downloader"}

    def test_path_options_rejected(self):
        _, rejected = filter_ytdlp_options({"outtmpl": "/root/x", "paths": {"home": "/"}}, YTDLP_EXPORTED)
        assert set(rejected) == {"outtmpl", "paths"}

    def test_not_exported_rejected(self):
        _, rejected = filter_ytdlp_options({"made_up": 1}, YTDLP_EXPORTED)
        assert rejected == ["made_up"]

    def test_empty_export_rejects_all(self):
        allowed, rejected = filter_ytdlp_options({"format": "best"}, frozenset())
        assert allowed == {} and rejected == ["format"]


class TestRclone:
    def test_parse_help(self):
        names = parse_rclone_flag_names(RCLONE_HELP)
        assert {"--buffer-size", "--password-command", "--transfers"} <= names

    def test_safe_flags_pass(self):
        exported = parse_rclone_flag_names(RCLONE_HELP)
        allowed, rejected = filter_rclone_flags("--buffer-size:8M|--drive-starred-only", exported)
        assert allowed == "--buffer-size:8M|--drive-starred-only" and rejected == []

    def test_exec_and_file_flags_rejected(self):
        exported = parse_rclone_flag_names(RCLONE_HELP)
        _, rejected = filter_rclone_flags(
            "--password-command:sh -c id|--log-file:/etc/cron.d/x|--metadata-mapper:/bin/x", exported
        )
        assert set(rejected) == {"--password-command", "--log-file", "--metadata-mapper"}

    def test_unknown_or_bare_flag_rejected(self):
        exported = parse_rclone_flag_names(RCLONE_HELP)
        _, rejected = filter_rclone_flags("--not-real|buffer-size:8M", exported)
        assert set(rejected) == {"--not-real", "buffer-size"}


class TestRcloneConfig:
    def test_cloud_config_ok(self):
        assert find_rclone_local_access("[gd]\ntype = drive\ntoken = x\n") is None

    def test_local_type_rejected(self):
        assert find_rclone_local_access("[disk]\ntype = local\n") == "disk"

    def test_alias_to_path_rejected(self):
        assert find_rclone_local_access("[a]\ntype = alias\nremote = /etc\n") == "a"

    def test_alias_to_onthefly_local_rejected(self):
        assert find_rclone_local_access("[a]\ntype = alias\nremote = :local:/root\n") == "a"

    def test_crypt_over_remote_ok(self):
        cfg = "[gd]\ntype = drive\n[c]\ntype = crypt\nremote = gd:secret\n"
        assert find_rclone_local_access(cfg) is None

    def test_union_with_local_path_rejected(self):
        assert find_rclone_local_access("[u]\ntype = union\nupstreams = gd: /srv:ro\n") == "u"


class TestDaemonOptions:
    def test_aria2_hook_rejected(self):
        exported = {"on-download-complete", "max-concurrent-downloads"}
        assert not is_aria2_option_allowed("on-download-complete", exported)
        assert is_aria2_option_allowed("max-concurrent-downloads", exported)

    def test_aria2_not_exported_rejected(self):
        assert not is_aria2_option_allowed("made-up", {"max-concurrent-downloads"})

    def test_qbit_autorun_rejected(self):
        exported = {"autorun_program", "max_ratio", "web_ui_address"}
        assert not is_qbit_option_allowed("autorun_program", exported)
        assert not is_qbit_option_allowed("web_ui_address", exported)
        assert is_qbit_option_allowed("max_ratio", exported)
