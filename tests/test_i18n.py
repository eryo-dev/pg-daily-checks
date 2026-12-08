import asyncssh
import pytest

from app import i18n
from app.i18n import MESSAGES, set_language, t
from app.ssh_client import UnknownHostKey, explain_error


@pytest.fixture(autouse=True)
def restore_language():
    yield
    set_language("tr")


def test_every_message_has_both_languages():
    missing = [k for k, v in MESSAGES.items() if set(v) != {"tr", "en"}]
    assert missing == []


def test_english_switch():
    set_language("en")
    assert t("repl.none") == "No replica connected"
    assert t("dump.missing", name="x.gz") == "x.gz is missing"


def test_unknown_language_rejected():
    with pytest.raises(ValueError):
        set_language("de")


def test_explain_unknown_key_has_hint_in_both_languages():
    summary, hint = explain_error(UnknownHostKey("SHA256:abc"))
    assert summary == "Bilinmeyen host key: SHA256:abc" and "Güven ve ekle" in hint
    set_language("en")
    summary, hint = explain_error(UnknownHostKey("SHA256:abc"))
    assert summary == "Unknown host key: SHA256:abc" and "Trust and add" in hint


@pytest.mark.parametrize("exc", [
    asyncssh.PermissionDenied("x"), OSError("No route"), TimeoutError(),
    asyncssh.TimeoutError(None, None, None, None, None, None, None, None),
])
def test_every_ssh_error_has_hint(exc):
    assert explain_error(exc)[1]
