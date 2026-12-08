import asyncio
from types import SimpleNamespace

import asyncssh
import pytest

from app import ssh_client
from app.ssh_client import AsyncSSHRunner, UnknownHostKey, friendly_error, trust_host

KEY = asyncssh.generate_private_key("ssh-ed25519")
FP = KEY.get_fingerprint()


@pytest.fixture
def fake_key(monkeypatch):
    async def get_key(host, port):
        return KEY
    monkeypatch.setattr(ssh_client.asyncssh, "get_server_host_key", get_key)


async def test_fetch_fingerprint(fake_key):
    assert await ssh_client.fetch_fingerprint("10.0.0.1", 22) == FP


async def test_trust_appends_known_hosts(tmp_path, fake_key):
    kh = tmp_path / "known_hosts"
    kh.write_text("other ssh-rsa AAA\n")
    await trust_host("10.0.0.1", 2222, FP, known_hosts=kh)
    lines = kh.read_text().splitlines()
    assert lines[0] == "other ssh-rsa AAA"
    assert lines[1].startswith("[10.0.0.1]:2222 ssh-ed25519 ")


async def test_trust_port_22_plain_host(tmp_path, fake_key):
    kh = tmp_path / ".ssh" / "known_hosts"
    await trust_host("10.0.0.1", 22, FP, known_hosts=kh)
    assert kh.read_text().startswith("10.0.0.1 ssh-ed25519 ")


async def test_trust_rejects_changed_fingerprint(tmp_path, fake_key):
    kh = tmp_path / "known_hosts"
    with pytest.raises(ValueError, match="Host key değişti"):
        await trust_host("10.0.0.1", 22, "SHA256:baska", known_hosts=kh)
    assert not kh.exists()


async def test_runner_decodes_invalid_utf8():
    class Conn:
        async def run(self, cmd, **kw):
            assert kw["timeout"] == 30
            return SimpleNamespace(stdout=b"ok\xff\r\n", stderr=b"", exit_status=0)

    assert await AsyncSSHRunner(Conn()).run("echo") == ("ok�\n", "", 0)


async def test_runner_timeout_raises():
    class Conn:
        async def run(self, cmd, **kw):
            raise asyncssh.TimeoutError(None, None, None, None, None, None, None, None)

    with pytest.raises(asyncio.TimeoutError):
        await AsyncSSHRunner(Conn()).run("sleep 99")


def test_friendly_errors():
    assert friendly_error(asyncio.TimeoutError()) == "Bağlantı zaman aşımı"
    assert friendly_error(asyncssh.PermissionDenied("x")) == "SSH kimlik doğrulama başarısız (şifre/key)"
    assert friendly_error(UnknownHostKey("SHA256:abc")) == "Bilinmeyen host key: SHA256:abc"
    assert friendly_error(OSError("No route to host")) == "Sunucuya ulaşılamadı: No route to host"


OTHER = asyncssh.generate_private_key("ssh-ed25519")


def _line(host, key):
    return f"{host} {key.export_public_key().decode().strip()}\n"


def test_has_known_key(tmp_path):
    kh = tmp_path / "known_hosts"
    kh.write_text(_line("[10.0.0.1]:2222", OTHER))
    assert ssh_client.has_known_key("10.0.0.1", 2222, kh) is True
    assert ssh_client.has_known_key("10.0.0.2", 22, kh) is False
    assert ssh_client.has_known_key("10.0.0.1", 22, tmp_path / "yok") is False


async def test_trust_refuses_when_host_already_has_key(tmp_path, fake_key):
    kh = tmp_path / "known_hosts"
    kh.write_text(_line("10.0.0.1", OTHER))
    with pytest.raises(ValueError, match="Host key değişti"):
        await trust_host("10.0.0.1", 22, FP, known_hosts=kh)
    assert kh.read_text() == _line("10.0.0.1", OTHER)


def _capture_connect(monkeypatch, exc=None):
    seen = {}

    async def fake_connect(host, port, **kw):
        seen.update(kw)
        if exc:
            raise exc
        class Conn:
            async def __aenter__(self): return self
            async def __aexit__(self, *a): return False
        return Conn()
    monkeypatch.setattr(ssh_client.asyncssh, "connect", fake_connect)
    return seen


SERVER = {"host": "10.0.0.1", "port": 22, "ssh_user": "postgres", "key_path": None}


async def test_connect_changed_key_raises_host_key_changed(tmp_path, monkeypatch, fake_key):
    kh = tmp_path / "known_hosts"
    kh.write_text(_line("10.0.0.1", OTHER))
    monkeypatch.setattr(ssh_client, "KNOWN_HOSTS", kh)
    _capture_connect(monkeypatch, asyncssh.HostKeyNotVerifiable("x"))
    with pytest.raises(ssh_client.HostKeyChanged):
        async with ssh_client.connect(SERVER):
            pass


async def test_connect_unknown_key_raises_unknown(tmp_path, monkeypatch, fake_key):
    monkeypatch.setattr(ssh_client, "KNOWN_HOSTS", tmp_path / "known_hosts")
    _capture_connect(monkeypatch, asyncssh.HostKeyNotVerifiable("x"))
    with pytest.raises(UnknownHostKey) as e:
        async with ssh_client.connect(SERVER):
            pass
    assert e.value.fingerprint == FP


async def test_connect_creates_missing_known_hosts_and_no_agent_path(tmp_path, monkeypatch):
    kh = tmp_path / ".ssh" / "known_hosts"
    monkeypatch.setattr(ssh_client, "KNOWN_HOSTS", kh)
    seen = _capture_connect(monkeypatch)
    async with ssh_client.connect(SERVER):
        pass
    assert kh.exists()
    assert "agent_path" not in seen


def test_friendly_command_timeout():
    exc = asyncssh.TimeoutError(None, None, None, None, None, None, None, None)
    assert friendly_error(exc) == "Komut zaman aşımı (30 sn)"


def test_friendly_host_key_changed():
    assert friendly_error(ssh_client.HostKeyChanged("SHA256:x")).startswith("Host key değişti")


async def test_connect_uses_saved_password_for_allowed_host(tmp_path, monkeypatch):
    from app import credentials
    monkeypatch.setattr(ssh_client, "KNOWN_HOSTS", tmp_path / "known_hosts")
    credentials.set_password("s3cret", ["10.0.0.1:22"])
    seen = _capture_connect(monkeypatch)
    async with ssh_client.connect(SERVER):
        pass
    assert seen["password"] == "s3cret"
    assert seen["client_keys"] is None


async def test_connect_refuses_password_for_unapproved_host(tmp_path, monkeypatch):
    from app import credentials
    monkeypatch.setattr(ssh_client, "KNOWN_HOSTS", tmp_path / "known_hosts")
    credentials.set_password("s3cret", ["10.0.0.1:22"])
    seen = _capture_connect(monkeypatch)
    with pytest.raises(ssh_client.PasswordNotAllowed):
        async with ssh_client.connect({**SERVER, "host": "10.6.6.6"}):
            pass
    assert seen == {}


def test_friendly_password_not_allowed_has_hint():
    summary, hint = ssh_client.explain_error(ssh_client.PasswordNotAllowed())
    assert summary == "Kayıtlı şifre bu sunucu için onaylanmamış" and "Bağlantıyı test et" in hint


async def test_connect_key_path_takes_precedence(tmp_path, monkeypatch):
    from app import credentials
    monkeypatch.setattr(ssh_client, "KNOWN_HOSTS", tmp_path / "known_hosts")
    credentials.set_password("s3cret", ["10.0.0.1:22"])
    seen = _capture_connect(monkeypatch)
    async with ssh_client.connect({**SERVER, "key_path": r"C:\k\id_ed25519"}):
        pass
    assert seen["client_keys"] == [r"C:\k\id_ed25519"]
    assert "password" not in seen


async def test_connect_without_password_or_key_uses_defaults(tmp_path, monkeypatch):
    monkeypatch.setattr(ssh_client, "KNOWN_HOSTS", tmp_path / "known_hosts")
    seen = _capture_connect(monkeypatch)
    async with ssh_client.connect(SERVER):
        pass
    assert "password" not in seen and "client_keys" not in seen
