"""URL normalizer + SSRF guard for every link a user sends.

Every user link MUST go through `check_user_url()` at the first place that
handles it (command handler), before any handler, downloader or listener
touches it. A rejected link stops there and the user is told why.
"""

from asyncio import get_running_loop
from dataclasses import dataclass
from ipaddress import ip_address
from socket import AF_UNSPEC, SOCK_STREAM, gaierror
from urllib.parse import urlsplit, urlunsplit

ALLOWED_SCHEMES = {"http", "https", "ftp", "rtmp", "rtmps", "rtsp", "mms"}
DEFAULT_PORTS = {"http": 80, "https": 443, "ftp": 21}
BLOCKED_HOST_SUFFIXES = ("localhost", ".localhost", ".local", ".internal", ".localdomain")


@dataclass(frozen=True)
class UrlVerdict:
    ok: bool
    url: str
    reason: str = ""


def normalize_url(url: str) -> str:
    """Canonical form: scheme added if missing, lower-case scheme/host,
    IDNA host, default port dropped. Fragment kept (some file hosts need it).

    Callers pass the normalized URL downstream, so the host that was checked
    is the host that gets fetched (no parser differential).

    Raises ValueError on a malformed URL.
    """
    text = url.strip()
    if not text:
        raise ValueError("empty link")
    if "://" not in text:
        text = f"http://{text}"
    parts = urlsplit(text)
    scheme = parts.scheme.lower()
    host = parts.hostname
    if not host:
        raise ValueError("link has no host")
    try:
        host = host.encode("idna").decode("ascii").lower()
    except UnicodeError as e:
        raise ValueError(f"invalid host name: {e}") from e
    try:
        port = parts.port
    except ValueError as e:
        raise ValueError(f"invalid port: {e}") from e
    netloc = f"[{host}]" if ":" in host else host
    if port and port != DEFAULT_PORTS.get(scheme):
        netloc = f"{netloc}:{port}"
    if parts.username or parts.password:
        userinfo = parts.username or ""
        if parts.password is not None:
            userinfo = f"{userinfo}:{parts.password}"
        netloc = f"{userinfo}@{netloc}"
    return urlunsplit((scheme, netloc, parts.path or "/", parts.query, parts.fragment))


def is_public_ip(value: str) -> bool:
    ip = ip_address(value.split("%", 1)[0])
    mapped = getattr(ip, "ipv4_mapped", None)
    if mapped is not None:
        ip = mapped
    return ip.is_global and not ip.is_multicast


async def _resolve(host: str, port: int) -> set[str]:
    infos = await get_running_loop().getaddrinfo(host, port, family=AF_UNSPEC, type=SOCK_STREAM)
    return {info[4][0] for info in infos}


async def check_user_url(url: str, resolver=_resolve) -> UrlVerdict:
    """Normalize `url` and reject anything that can reach this host or its LAN."""
    try:
        normalized = normalize_url(url)
    except ValueError as e:
        return UrlVerdict(False, url, str(e))

    parts = urlsplit(normalized)
    if parts.scheme not in ALLOWED_SCHEMES:
        return UrlVerdict(False, normalized, f"scheme '{parts.scheme}' is not allowed")

    host = parts.hostname
    if host == "localhost" or host.endswith(BLOCKED_HOST_SUFFIXES):
        return UrlVerdict(False, normalized, f"host '{host}' is local")

    port = parts.port or DEFAULT_PORTS.get(parts.scheme, 80)
    try:
        addresses = await resolver(host, port)
    except (gaierror, OSError, UnicodeError) as e:
        return UrlVerdict(False, normalized, f"cannot resolve host '{host}': {e}")
    if not addresses:
        return UrlVerdict(False, normalized, f"cannot resolve host '{host}'")
    for address in addresses:
        try:
            public = is_public_ip(address)
        except ValueError:
            public = False
        if not public:
            return UrlVerdict(False, normalized, f"host '{host}' points to a non-public address")
    return UrlVerdict(True, normalized)
