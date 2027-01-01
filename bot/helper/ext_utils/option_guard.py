"""Allow-lists for options that users pass through to yt-dlp, rclone, aria2, qBittorrent.

Rule (default deny):
    allowed = options the installed module exports right now
              - options that run commands, read/write arbitrary files or change daemon wiring
    Anything the module does not export is rejected too.
"""

from configparser import RawConfigParser, Error as ConfigParserError
from re import findall

from ... import LOGGER

# ── Settings toggles (/usetting "tog" callback) ─────────────────────────
USER_TOGGLE_KEYS = frozenset(
    {
        "AS_DOCUMENT",
        "EQUAL_SPLITS",
        "MEDIA_GROUP",
        "USER_TRANSMISSION",
        "HYBRID_LEECH",
        "FILES_LINKS",
        "STOP_DUPLICATE",
        "USER_TOKENS",
    }
)
# Privilege keys: only super users (owner / sudo) may toggle them.
SUPER_USER_TOGGLE_KEYS = frozenset({"AUTH", "SUDO"})


def is_toggle_allowed(key: str, is_super_user: bool) -> bool:
    if key in USER_TOGGLE_KEYS:
        return True
    return is_super_user and key in SUPER_USER_TOGGLE_KEYS


# ── yt-dlp ──────────────────────────────────────────────────────────────
YTDLP_DENY = frozenset(
    {
        # run commands / load code
        "netrc_cmd",
        "external_downloader",
        "external_downloader_args",
        "postprocessors",
        "postprocessor_args",
        "ffmpeg_location",
        "js_runtimes",
        "remote_components",
        "extractor_args",
        "match_filter",
        "retry_sleep_functions",
        # read / write files outside the task folder
        "usenetrc",
        "netrc_location",
        "outtmpl",
        "paths",
        "print_to_file",
        "cookiefile",
        "cookiesfrombrowser",
        "download_archive",
        "cachedir",
        "load_pages",
        "write_pages",
        "dump_intermediate_pages",
        "enable_file_urls",
        "client_certificate",
        "client_certificate_key",
        "client_certificate_password",
        # network wiring (use -px for proxy)
        "proxy",
        "geo_verification_proxy",
        "source_address",
        # bot-controlled / internal
        "download_ranges",
        "playlist_items",
        "logtostderr",
        "consoletitle",
        "debug_printtraffic",
        "compat_opts",
        "_warnings",
        "_deprecation_warnings",
    }
)
_ytdlp_exported = None


def get_ytdlp_exported_options() -> frozenset:
    """Option names the installed yt-dlp maps from its CLI into YoutubeDL params."""
    global _ytdlp_exported
    if _ytdlp_exported is None:
        try:
            from yt_dlp import parse_options

            keys = parse_options(["--ignore-config"]).ydl_opts.keys()
            _ytdlp_exported = frozenset(k for k in keys if isinstance(k, str))
        except Exception as e:
            LOGGER.error(f"Cannot read yt-dlp options, rejecting all user options: {e}")
            _ytdlp_exported = frozenset()
    return _ytdlp_exported


def filter_ytdlp_options(options: dict, exported=None) -> tuple[dict, list]:
    exported = get_ytdlp_exported_options() if exported is None else exported
    allowed, rejected = {}, []
    for key, value in options.items():
        if isinstance(key, str) and key in exported and key not in YTDLP_DENY:
            allowed[key] = value
        else:
            rejected.append(str(key))
    return allowed, rejected


# ── rclone ──────────────────────────────────────────────────────────────
RCLONE_DENY_PREFIXES = ("--rc", "--local-", "--dump", "--log-", "--config", "--cache-")
RCLONE_DENY_SUBSTRINGS = (
    "password",
    "command",
    "mapper",
    "ssh",
    "exec",
    "-file",
    "-from",
    "cert",
    "-key",
    "temp-dir",
    "cache-dir",
    "auth",
)
_rclone_exported = None


def parse_rclone_flag_names(help_text: str) -> frozenset:
    return frozenset(findall(r"(?<![\w-])(--[a-z0-9][a-z0-9-]*)", help_text))


async def get_rclone_exported_flags() -> frozenset:
    """Global + backend flag names the installed rclone exports (`rclone help flags`)."""
    global _rclone_exported
    if _rclone_exported is None:
        from .bot_utils import cmd_exec

        try:
            stdout, stderr, code = await cmd_exec(["rclone", "help", "flags"])
        except Exception as e:
            stdout, stderr, code = "", str(e), 1
        if code != 0:
            LOGGER.error(f"Cannot read rclone flags, rejecting all user flags: {stderr}")
            _rclone_exported = frozenset()
        else:
            _rclone_exported = parse_rclone_flag_names(stdout)
    return _rclone_exported


def is_rclone_flag_denied(flag: str) -> bool:
    return flag.startswith(RCLONE_DENY_PREFIXES) or any(s in flag for s in RCLONE_DENY_SUBSTRINGS)


def filter_rclone_flags(rc_flags: str, exported) -> tuple[str, list]:
    """`rc_flags` uses the bot format "--key:value|--flag". Returns (allowed, rejected)."""
    allowed, rejected = [], []
    for item in filter(None, (x.strip() for x in rc_flags.split("|"))):
        name = item.split(":", 1)[0].strip()
        if name.startswith("--") and name in exported and not is_rclone_flag_denied(name):
            allowed.append(item)
        else:
            rejected.append(name)
    return "|".join(allowed), rejected


# Remote types that reach the server's own filesystem, and wrappers that can point to it.
RCLONE_LOCAL_TYPES = frozenset({"local", "memory"})
RCLONE_WRAPPER_OPTIONS = ("remote", "upstreams")


def find_rclone_local_access(config_text: str) -> str | None:
    """Return the first section of a user rclone config that reaches the local disk."""
    config = RawConfigParser()
    try:
        config.read_string(config_text)
    except ConfigParserError as e:
        return f"invalid rclone config: {e}"
    for section in config.sections():
        if config.get(section, "type", fallback="").strip().lower() in RCLONE_LOCAL_TYPES:
            return section
        for option in RCLONE_WRAPPER_OPTIONS:
            for target in config.get(section, option, fallback="").split():
                name = target.split(":", 1)[0] if ":" in target else ""
                # bare path (no "remote:"), on-the-fly backend (":local:"),
                # or a path before the colon ("/srv:ro") = local disk
                if not name or any(c in name for c in "/\\~") or name.startswith("."):
                    return section
    return None


# ── aria2 (global options, /bsetting) ───────────────────────────────────
ARIA2_DENY = frozenset(
    {
        "on-download-start",
        "on-download-pause",
        "on-download-stop",
        "on-download-complete",
        "on-download-error",
        "on-bt-download-complete",
        "dir",
        "log",
        "input-file",
        "save-session",
        "save-cookies",
        "load-cookies",
        "netrc-path",
        "conf-path",
        "dht-file-path",
        "dht-file-path6",
        "server-stat-of",
        "server-stat-if",
        "certificate",
        "private-key",
        "ca-certificate",
        "rpc-secret",
        "rpc-listen-all",
        "rpc-listen-port",
        "rpc-allow-origin-all",
        "rpc-certificate",
        "rpc-private-key",
        "rpc-secure",
        "enable-rpc",
        "stop-with-process",
    }
)


def is_aria2_option_allowed(key: str, exported) -> bool:
    return key in exported and key not in ARIA2_DENY


# ── qBittorrent (preferences, /bsetting) ────────────────────────────────
QBIT_DENY_PREFIXES = (
    "autorun",
    "web_ui_",
    "mail_notification",
    "bypass_",
    "export_dir",
    "temp_path",
    "save_path",
    "scan_dirs",
    "rss_",
)


def is_qbit_option_allowed(key: str, exported) -> bool:
    return key in exported and not key.startswith(QBIT_DENY_PREFIXES)
