import json

import keyring.errors
import pytest

from app import credentials


def test_roundtrip_with_allowed_hosts(memory_keyring):
    assert credentials.status() == {"password_set": False, "available": True}
    credentials.set_password("s3cret", ["10.0.0.1:22"])
    assert credentials.password_for("10.0.0.1", 22) == "s3cret"
    assert credentials.password_for("10.0.0.1", 2222) is None
    assert credentials.password_for("10.6.6.6", 22) is None
    stored = json.loads(memory_keyring.store[("dbchecks", "ssh-password")])
    assert stored == {"password": "s3cret", "hosts": ["10.0.0.1:22"]}


def test_allow_host_requires_correct_password():
    credentials.set_password("s3cret", [])
    with pytest.raises(ValueError):
        credentials.allow_host("wrong", "10.0.0.2", 22)
    assert credentials.password_for("10.0.0.2", 22) is None
    credentials.allow_host("s3cret", "10.0.0.2", 22)
    assert credentials.password_for("10.0.0.2", 22) == "s3cret"


def test_allow_host_without_password_rejected():
    with pytest.raises(ValueError):
        credentials.allow_host("x", "10.0.0.2", 22)


def test_legacy_plain_password_migrated(memory_keyring):
    memory_keyring.store[("dbchecks", "ssh-password")] = "old-plain"
    assert credentials.password_for("10.0.0.1", 22) is None
    credentials.migrate_legacy(["10.0.0.1:22"])
    assert credentials.password_for("10.0.0.1", 22) == "old-plain"


def test_clear_is_idempotent():
    credentials.set_password("x", [])
    credentials.clear_password()
    credentials.clear_password()
    assert credentials.get_password() is None


@pytest.mark.parametrize("bad", ["", None, 123])
def test_rejects_empty(bad):
    with pytest.raises(ValueError):
        credentials.set_password(bad, [])


def test_no_keyring_backend_is_handled(monkeypatch):
    def boom(*a, **k):
        raise keyring.errors.NoKeyringError("no backend")
    monkeypatch.setattr(credentials.keyring, "get_password", boom)
    monkeypatch.setattr(credentials.keyring, "set_password", boom)
    assert credentials.status() == {"password_set": False, "available": False}
    assert credentials.password_for("10.0.0.1", 22) is None
    with pytest.raises(ValueError):
        credentials.set_password("x", [])
