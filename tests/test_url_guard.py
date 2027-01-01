"""Tests for url_guard: normalization + SSRF rejection (no real DNS)."""

from asyncio import run

import pytest

from bot.helper.ext_utils.url_guard import check_user_url, is_public_ip, normalize_url


def fake_resolver(mapping):
    async def resolve(host, port):
        if host not in mapping:
            raise OSError("no such host")
        return set(mapping[host])

    return resolve


PUBLIC = fake_resolver({"example.com": ["93.184.216.34"], "t.me": ["149.154.167.99"]})


class TestNormalize:
    def test_adds_scheme_and_lowercases_host(self):
        assert normalize_url("Example.COM/a?b=1") == "http://example.com/a?b=1"

    def test_drops_default_port_keeps_fragment(self):
        assert normalize_url("https://mega.nz:443/file/x#key") == "https://mega.nz/file/x#key"

    def test_keeps_custom_port(self):
        assert normalize_url("http://example.com:8080/") == "http://example.com:8080/"

    def test_idna(self):
        assert normalize_url("http://bücher.de/").startswith("http://xn--bcher-kva.de/")

    def test_empty_raises(self):
        with pytest.raises(ValueError):
            normalize_url("  ")


class TestIsPublicIp:
    @pytest.mark.parametrize(
        "ip", ["127.0.0.1", "10.0.0.5", "192.168.1.1", "169.254.169.254", "::1", "::ffff:127.0.0.1", "0.0.0.0", "fd00::1", "224.0.0.1"]
    )
    def test_non_public(self, ip):
        assert not is_public_ip(ip)

    def test_public(self):
        assert is_public_ip("93.184.216.34")


class TestCheckUserUrl:
    def test_public_url_passes(self):
        verdict = run(check_user_url("https://example.com/file.zip", resolver=PUBLIC))
        assert verdict.ok and verdict.url == "https://example.com/file.zip"

    @pytest.mark.parametrize(
        "url",
        [
            "http://localhost:6800/jsonrpc",
            "http://foo.localhost/",
            "http://nas.local/x",
        ],
    )
    def test_local_names_rejected(self, url):
        verdict = run(check_user_url(url, resolver=PUBLIC))
        assert not verdict.ok

    def test_loopback_ip_rejected(self):
        resolver = fake_resolver({"127.0.0.1": ["127.0.0.1"]})
        verdict = run(check_user_url("http://127.0.0.1:6800/jsonrpc?method=aria2.addUri", resolver=resolver))
        assert not verdict.ok and "non-public" in verdict.reason

    def test_dns_to_private_rejected(self):
        resolver = fake_resolver({"evil.example": ["10.0.0.1"]})
        assert not (run(check_user_url("http://evil.example/", resolver=resolver))).ok

    def test_any_private_answer_rejected(self):
        resolver = fake_resolver({"mixed.example": ["93.184.216.34", "127.0.0.1"]})
        assert not (run(check_user_url("http://mixed.example/", resolver=resolver))).ok

    def test_unresolvable_rejected(self):
        assert not (run(check_user_url("http://nope.invalid/", resolver=PUBLIC))).ok

    def test_bad_scheme_rejected(self):
        verdict = run(check_user_url("file:///etc/passwd", resolver=PUBLIC))
        assert not verdict.ok

    def test_userinfo_trick_checks_real_host(self):
        resolver = fake_resolver({"127.0.0.1": ["127.0.0.1"], "example.com": ["93.184.216.34"]})
        verdict = run(check_user_url("http://example.com@127.0.0.1:6800/", resolver=resolver))
        assert not verdict.ok
