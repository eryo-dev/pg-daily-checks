import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

import asyncssh

from app import credentials
from app.i18n import t
from app.checks.remote import decode

KNOWN_HOSTS = Path.home() / ".ssh" / "known_hosts"
COMMAND_TIMEOUT = 30
CONNECT_TIMEOUT = 15


class UnknownHostKey(Exception):
    def __init__(self, fingerprint: str):
        super().__init__(fingerprint)
        self.fingerprint = fingerprint


class HostKeyChanged(Exception):

    def __init__(self, fingerprint: str):
        super().__init__(fingerprint)
        self.fingerprint = fingerprint


class PasswordNotAllowed(Exception):
    pass


class AsyncSSHRunner:
    def __init__(self, conn):
        self._conn = conn

    async def run(self, cmd: str, timeout: int | None = None) -> tuple[str, str, int]:
        res = await self._conn.run(cmd, timeout=timeout or COMMAND_TIMEOUT, encoding=None)
        out = decode((res.stdout or b"").decode("utf-8", errors="replace"))
        err = decode((res.stderr or b"").decode("utf-8", errors="replace"))
        return out, err, res.exit_status if res.exit_status is not None else -1


def has_known_key(host: str, port: int, known_hosts: Path = KNOWN_HOSTS) -> bool:
    if not known_hosts.exists():
        return False
    trusted = asyncssh.match_known_hosts(known_hosts.read_bytes(), host, "", int(port))[0]
    return bool(trusted)


def _ensure_known_hosts() -> None:
    if not KNOWN_HOSTS.exists():
        KNOWN_HOSTS.parent.mkdir(parents=True, exist_ok=True)
        KNOWN_HOSTS.touch()


@asynccontextmanager
async def connect(server: dict) -> AsyncIterator[AsyncSSHRunner]:
    host, port = server["host"], int(server["port"])
    kwargs = dict(
        username=server["ssh_user"],
        known_hosts=str(KNOWN_HOSTS),
        connect_timeout=CONNECT_TIMEOUT,
    )
    if server.get("key_path"):
        kwargs["client_keys"] = [server["key_path"]]
    elif credentials.password_set():
        password = credentials.password_for(host, port)
        if password is None:
            raise PasswordNotAllowed()
        kwargs["client_keys"] = None
        kwargs["password"] = password
    _ensure_known_hosts()
    try:
        conn = await asyncssh.connect(host, port, **kwargs)
    except asyncssh.HostKeyNotVerifiable:
        fingerprint = await fetch_fingerprint(host, port)
        if has_known_key(host, port, KNOWN_HOSTS):
            raise HostKeyChanged(fingerprint)
        raise UnknownHostKey(fingerprint)
    async with conn:
        yield AsyncSSHRunner(conn)


async def fetch_fingerprint(host: str, port: int) -> str:
    key = await asyncssh.get_server_host_key(host, port)
    if key is None:
        raise OSError(t("ssh.no_host_key"))
    return key.get_fingerprint()


async def trust_host(host: str, port: int, expected_fingerprint: str, known_hosts: Path = KNOWN_HOSTS) -> None:
    if has_known_key(host, port, known_hosts):
        raise ValueError(t("ssh.trust_existing"))
    key = await asyncssh.get_server_host_key(host, port)
    if key is None or key.get_fingerprint() != expected_fingerprint:
        raise ValueError(t("ssh.trust_mismatch"))
    name = host if int(port) == 22 else f"[{host}]:{port}"
    known_hosts.parent.mkdir(parents=True, exist_ok=True)
    existing = known_hosts.read_text() if known_hosts.exists() else ""
    prefix = "" if not existing or existing.endswith("\n") else "\n"
    with known_hosts.open("a", encoding="utf-8") as f:
        f.write(f"{prefix}{name} {key.export_public_key().decode().strip()}\n")


def explain_error(exc: Exception) -> tuple[str, str]:
    if isinstance(exc, UnknownHostKey):
        return t("ssh.unknown_key", fp=exc.fingerprint), t("hint.unknown_key")
    if isinstance(exc, HostKeyChanged):
        return t("ssh.key_changed", fp=exc.fingerprint), t("hint.key_changed")
    if isinstance(exc, PasswordNotAllowed):
        return t("ssh.pw_not_allowed"), t("hint.pw_not_allowed")
    if isinstance(exc, asyncssh.TimeoutError):
        return t("ssh.cmd_timeout", s=COMMAND_TIMEOUT), t("hint.cmd_timeout")
    if isinstance(exc, asyncio.TimeoutError):
        return t("ssh.conn_timeout"), t("hint.conn_timeout")
    if isinstance(exc, asyncssh.PermissionDenied):
        return t("ssh.auth"), t("hint.auth")
    if isinstance(exc, asyncssh.Error):
        return t("ssh.error", reason=exc.reason), t("hint.ssh_error")
    if isinstance(exc, OSError):
        return t("ssh.unreachable", msg=exc.strerror or exc), t("hint.unreachable")
    return str(exc) or type(exc).__name__, ""


def friendly_error(exc: Exception) -> str:
    return explain_error(exc)[0]
