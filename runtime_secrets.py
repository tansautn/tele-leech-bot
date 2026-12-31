"""Per-deploy secrets generated on first start and reused afterwards.

Stdlib only and no import of the `bot` package, so the separate web process
(web/wserver.py, run by gunicorn) can load the same secrets.

File: <repo>/.runtime_secrets.json (gitignored, mode 0600).
Delete the file to rotate every secret on the next start.
"""

from hashlib import sha256
from hmac import compare_digest, new as hmac_new
from json import dumps, loads
from logging import getLogger
from os import replace, umask
from pathlib import Path
from secrets import token_hex, token_urlsafe

LOGGER = getLogger(__name__)

SECRETS_PATH = Path(__file__).resolve().parent / ".runtime_secrets.json"

# name -> generator. Hex keeps values safe for INI files, shell env and URLs.
SECRET_GENERATORS = {
    "aria2_rpc_secret": lambda: token_hex(24),
    "qbit_password": lambda: token_urlsafe(24),
    "sabnzbd_api_key": lambda: token_hex(16),
    "sabnzbd_nzb_key": lambda: token_hex(16),
    "web_pin_secret": lambda: token_hex(32),
}

WEB_PIN_DIGITS = 8


def _write_private(path: Path, data: dict) -> None:
    tmp = path.with_suffix(".tmp")
    old_umask = umask(0o077)
    try:
        tmp.write_text(dumps(data, indent=2), encoding="utf-8")
    finally:
        umask(old_umask)
    tmp.chmod(0o600)
    replace(tmp, path)


def load_runtime_secrets(path: Path = SECRETS_PATH) -> dict:
    """Read the secrets file, generate any missing secret, persist, return all."""
    data = {}
    if path.exists():
        try:
            data = loads(path.read_text(encoding="utf-8"))
        except ValueError:
            LOGGER.error(f"{path.name} is not valid JSON, regenerating secrets")
            data = {}
    missing = [name for name in SECRET_GENERATORS if not data.get(name)]
    for name in missing:
        data[name] = SECRET_GENERATORS[name]()
    if missing or not path.exists():
        _write_private(path, data)
        LOGGER.info(f"Generated runtime secrets: {', '.join(missing)}")
    return data


def web_pin(gid: str, secret: str) -> str:
    """Pin for the web file selector: HMAC of the job id, WEB_PIN_DIGITS digits."""
    digest = hmac_new(secret.encode(), gid.encode(), sha256).hexdigest()
    return str(int(digest, 16) % 10**WEB_PIN_DIGITS).zfill(WEB_PIN_DIGITS)


def verify_web_pin(gid: str, pin: str, secret: str) -> bool:
    return compare_digest(web_pin(gid, secret), str(pin))
