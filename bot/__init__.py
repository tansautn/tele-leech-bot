try:
    from uvloop import install
    install()
except ImportError:
    pass
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from asyncio import Lock, new_event_loop, set_event_loop
from logging import (
    getLogger,
    FileHandler,
    StreamHandler,
    INFO,
    basicConfig,
    WARNING,
    ERROR,
)
from time import time
from os import cpu_count, environ, getcwd
from pathlib import Path

from dotenv import load_dotenv

# Load <repo>/.env before reading any env var (ENABLED_MODULES below).
# Real process env vars win over .env (override=False).
load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=False)

from runtime_secrets import load_runtime_secrets

# Generated on first start in <repo>/.runtime_secrets.json, reused afterwards.
RUNTIME_SECRETS = load_runtime_secrets()

ENABLED_MODULES = environ.get("ENABLED_MODULES", "aria2c tgLeech ytDlp").split()
if "tgLeech" not in ENABLED_MODULES:
    ENABLED_MODULES.append("tgLeech")

getLogger("requests").setLevel(WARNING)
getLogger("urllib3").setLevel(WARNING)
getLogger("pyrogram").setLevel(ERROR)
getLogger("httpx").setLevel(WARNING)
getLogger("pymongo").setLevel(WARNING)
getLogger("aiohttp").setLevel(WARNING)

bot_start_time = time()

bot_loop = new_event_loop()
set_event_loop(bot_loop)

basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[FileHandler("log.txt"), StreamHandler()],
    level=INFO,
)

LOGGER = getLogger(__name__)
cpu_no = cpu_count()
threads = max(1, cpu_no // 2)
cores = ",".join(str(i) for i in reversed(range(threads)))

DOWNLOAD_DIR = f"{getcwd()}/downloads/"
intervals = {"status": {}, "qb": "", "jd": "", "nzb": "", "stopAll": False}
qb_torrents = {}
jd_downloads = {}
nzb_jobs = {}
user_data = {}
aria2_options = {}
qbit_options = {}
nzb_options = {}
queued_dl = {}
queued_up = {}
status_dict = {}
task_dict = {}
rss_dict = {}
auth_chats = {}
excluded_extensions = ["aria2", "!qB"]
included_extensions = []
drives_names = []
drives_ids = []
index_urls = []
sudo_users = []
non_queued_dl = set()
non_queued_up = set()
multi_tags = {}
task_dict_lock = Lock()
queue_dict_lock = Lock()
qb_listener_lock = Lock()
nzb_listener_lock = Lock()
jd_listener_lock = Lock()
cpu_eater_lock = Lock()
same_directory_lock = Lock()

if "nZB" in ENABLED_MODULES:
    from sabnzbdapi import SabnzbdClient
    sabnzbd_client = SabnzbdClient(
        host="http://localhost",
        api_key=RUNTIME_SECRETS["sabnzbd_api_key"],
        port="8070",
    )
else:
    sabnzbd_client = None

scheduler = AsyncIOScheduler(event_loop=bot_loop)
