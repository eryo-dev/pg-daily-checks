from datetime import date, timedelta

from app.checks.remote import decode, scan_log, server_now, stat_file, tail
from tests.conftest import FakeSSH


async def test_server_now_parses_offset():
    ssh = FakeSSH({"date +%s%z": ("1792900800+0300\n", "", 0)})
    now = await server_now(ssh)
    assert now.utcoffset() == timedelta(hours=3)
    assert now.timestamp() == 1792900800


async def test_stat_missing_returns_none():
    ssh = FakeSSH({"stat -c": ("MISSING\n", "", 0)})
    assert await stat_file(ssh, "/tmp/x.log") is None


async def test_stat_quotes_path():
    ssh = FakeSSH({"stat -c": ("1792900800 42\n", "", 0)})
    mtime, size = await stat_file(ssh, "/tmp/x.log")
    assert size == 42 and mtime.timestamp() == 1792900800
    assert "-- /tmp/x.log" in ssh.calls[0]


async def test_tail_returns_text():
    ssh = FakeSSH({"tail -n 2000 -- /tmp/x.log": ("a\r\nb\r\n", "", 0)})
    assert await tail(ssh, "/tmp/x.log") == "a\nb\n"


async def test_tail_error_raises():
    ssh = FakeSSH({"tail": ("", "tail: cannot open", 1)})
    try:
        await tail(ssh, "/tmp/x.log")
    except RuntimeError as e:
        assert "cannot open" in str(e)
    else:
        raise AssertionError("RuntimeError bekleniyordu")


def test_scan_only_today_when_dated():
    text = "2026-10-20 ERROR old\n2026-10-21 start\nERROR: new\n"
    assert scan_log(text, ["ERROR"], date(2026, 10, 21)) == ["ERROR: new"]


def test_scan_all_when_undated():
    assert scan_log("ok\npsql: FATAL: x\n", ["FATAL"], date(2026, 10, 21)) == ["psql: FATAL: x"]


def test_scan_case_insensitive():
    assert scan_log("Could Not connect", ["could not"], date(2026, 10, 21)) == ["Could Not connect"]


def test_scan_crlf_and_replacement_chars():
    text = decode("2026-10-21 x\r\nERROR � bad\r\n")
    assert scan_log(text, ["ERROR"], date(2026, 10, 21)) == ["ERROR � bad"]


async def test_stat_permission_denied_raises():
    ssh = FakeSSH({"stat -c": ("", "stat: cannot stat '/root/x.log': Permission denied\n", 1)})
    try:
        await stat_file(ssh, "/root/x.log")
    except RuntimeError as e:
        assert "Permission denied" in str(e)
    else:
        raise AssertionError("RuntimeError bekleniyordu")


async def test_stat_no_such_file_returns_none():
    ssh = FakeSSH({"stat -c": ("", "stat: cannot stat '/tmp/x.log': No such file or directory\n", 1)})
    assert await stat_file(ssh, "/tmp/x.log") is None
