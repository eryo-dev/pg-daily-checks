import hmac
import json

import keyring
from keyring.errors import KeyringError, PasswordDeleteError

from app.i18n import t

SERVICE = "dbchecks"
USERNAME = "ssh-password"


def host_key(host: str, port: int) -> str:
    return f"{host.lower()}:{int(port)}"


def _load() -> dict | None:
    try:
        raw = keyring.get_password(SERVICE, USERNAME)
    except KeyringError:
        return None
    if raw is None:
        return None
    try:
        data = json.loads(raw)
        if isinstance(data, dict) and isinstance(data.get("password"), str):
            return {"password": data["password"], "hosts": list(data.get("hosts") or []), "legacy": False}
    except json.JSONDecodeError:
        pass
    return {"password": raw, "hosts": [], "legacy": True}


def _store(password: str, hosts: list[str]) -> None:
    try:
        keyring.set_password(SERVICE, USERNAME, json.dumps({"password": password, "hosts": sorted(set(hosts))}))
    except KeyringError as e:
        raise ValueError(t("cred.unavailable", e=e))


def available() -> bool:
    try:
        keyring.get_password(SERVICE, USERNAME)
        return True
    except KeyringError:
        return False


def status() -> dict:
    return {"password_set": _load() is not None, "available": available()}


def set_password(password: str, hosts: list[str]) -> None:
    if not isinstance(password, str) or not password:
        raise ValueError(t("v.password"))
    _store(password, hosts)


def migrate_legacy(hosts: list[str]) -> None:
    data = _load()
    if data and data["legacy"]:
        _store(data["password"], hosts)


def allow_host(password: str, host: str, port: int) -> None:
    data = _load()
    if data is None:
        raise ValueError(t("cred.not_set"))
    if not isinstance(password, str) or not hmac.compare_digest(password.encode(), data["password"].encode()):
        raise ValueError(t("cred.mismatch"))
    _store(data["password"], data["hosts"] + [host_key(host, port)])


def password_set() -> bool:
    return _load() is not None


def password_for(host: str, port: int) -> str | None:
    data = _load()
    if data and host_key(host, port) in data["hosts"]:
        return data["password"]
    return None


def get_password() -> str | None:
    data = _load()
    return data["password"] if data else None


def clear_password() -> None:
    try:
        keyring.delete_password(SERVICE, USERNAME)
    except (PasswordDeleteError, KeyringError):
        pass
