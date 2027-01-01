# Default configuration values (tracked in git).
#
# Load order, lowest to highest priority (see bot/core/config_manager.py):
#   1. Config class attributes   — schema + type of every key
#   2. this file                  — project-wide defaults, edit here
#   3. .env                       — secrets and per-deploy values (gitignored)
#   4. process environment vars   — systemd / supervisor / shell
#   5. MongoDB settings.config    — /bsetting overrides, only while 2-4 are unchanged
#
# Rules for this file:
#   - Plain literal assignments only: no imports, no getenv(), no secrets.
#   - Every name MUST be an attribute of Config (tests/test_config_loading.py checks it).
#   - An empty string means "unset" and never overrides a lower layer.

# ── Required (set the real values in .env) ──────────────────────────────
BOT_TOKEN = ""
OWNER_ID = 0
TELEGRAM_API = 0
TELEGRAM_HASH = ""

# ── Telegram ────────────────────────────────────────────────────────────
USER_SESSION_STRING = ""  # secret → .env
PYROGRAM_SESSION_FILE_NAME_PREFIX = "bot"
TG_PROXY = {}
CMD_SUFFIX = ""
AUTHORIZED_CHATS = ""  # space separated: "chat_id chat_id|thread_id|thread_id"
SUDO_USERS = ""  # space separated user ids
STATUS_LIMIT = 4
STATUS_UPDATE_INTERVAL = 15
INCOMPLETE_TASK_NOTIFIER = False

# ── Database ────────────────────────────────────────────────────────────
DATABASE_URL = ""  # secret → .env
DATABASE_NAME = "mltb"

# ── Engines ─────────────────────────────────────────────────────────────
# NOTE: bot/__init__.py reads ENABLED_MODULES from .env / env var, not from here.
ENABLED_MODULES = "aria2c tgLeech ytDlp"
PROXY_URL = ""  # socks5://user:pass@host:port — aria2c, qBit, yt-dlp, JD, direct HTTP
TORRENT_TIMEOUT = 0
YT_DLP_OPTIONS = {}
FFMPEG_CMDS = {}
JD_EMAIL = ""
JD_PASS = ""  # secret → .env
USENET_SERVERS = []
HYDRA_IP = ""
HYDRA_API_KEY = ""  # secret → .env
FILELION_API = ""
STREAMWISH_API = ""

# ── Queue ───────────────────────────────────────────────────────────────
QUEUE_ALL = 0
QUEUE_DOWNLOAD = 0
QUEUE_UPLOAD = 0

# ── Upload: common ──────────────────────────────────────────────────────
DEFAULT_UPLOAD = "rc"  # "gd" = Google Drive, anything else = Rclone
UPLOAD_PATHS = {}
EXCLUDED_EXTENSIONS = ""
INCLUDED_EXTENSIONS = ""
NAME_SUBSTITUTE = ""
STOP_DUPLICATE = False
USE_SERVICE_ACCOUNTS = False

# ── Upload: Google Drive ────────────────────────────────────────────────
GDRIVE_ID = ""
IS_TEAM_DRIVE = False
INDEX_URL = ""
CLONE_DUMP_CHATS = ""

# ── Upload: Rclone ──────────────────────────────────────────────────────
RCLONE_PATH = ""
RCLONE_FLAGS = ""
RCLONE_SERVE_URL = ""
RCLONE_SERVE_PORT = 8080
RCLONE_SERVE_USER = ""
RCLONE_SERVE_PASS = ""  # secret → .env

# ── Upload: Telegram (leech) ────────────────────────────────────────────
LEECH_SPLIT_SIZE = 2097152000
LEECH_DUMP_CHAT = ""
LEECH_FILENAME_PREFIX = ""
AS_DOCUMENT = False
EQUAL_SPLITS = False
MEDIA_GROUP = False
HYBRID_LEECH = False
USER_TRANSMISSION = False
THUMBNAIL_LAYOUT = ""
FILES_LINKS = False

# ── Web file selector ───────────────────────────────────────────────────
BASE_URL = ""
BASE_URL_PORT = 80
WEB_PINCODE = False

# ── RSS & search ────────────────────────────────────────────────────────
RSS_CHAT = ""
RSS_DELAY = 600
RSS_SIZE_LIMIT = 0
SEARCH_API_LINK = ""
SEARCH_LIMIT = 0
SEARCH_PLUGINS = []

# ── Self update (/restart) ──────────────────────────────────────────────
UPSTREAM_REPO = ""
UPSTREAM_BRANCH = "master"
