"""SABnzbd.ini patch only touches the top-level [misc] section."""

from bot.core.startup import patch_ini_section

INI = """__version__ = 19
[misc]
host = ::
port = 8070
api_key = mltb
[servers]
[[main]]
host = news.example.com
"""


def test_misc_values_replaced():
    out = patch_ini_section(INI, "misc", {"host": "127.0.0.1", "api_key": "abc", "nzb_key": "def"})
    assert "host = 127.0.0.1" in out
    assert "api_key = abc" in out
    assert "nzb_key = def" in out
    assert "api_key = mltb" not in out


def test_server_host_untouched():
    out = patch_ini_section(INI, "misc", {"host": "127.0.0.1"})
    assert "host = news.example.com" in out
