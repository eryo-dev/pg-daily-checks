from datetime import datetime, timedelta, timezone

import pytest

from app.checks.base import resolve_params
from app.checks.replication import ReplicationCheck
from tests.conftest import FakeSSH

NOW = datetime(2026, 10, 21, 9, 0, tzinfo=timezone(timedelta(hours=3)))
HDR = ("pid|usesysid|usename|application_name|client_addr|client_hostname|client_port|backend_start|"
       "backend_xmin|state|sent_lsn|write_lsn|flush_lsn|replay_lsn|write_lag|flush_lag|replay_lag|"
       "sync_priority|sync_state|reply_time\n")


def row(app, addr, state="streaming", reply="2026-10-21 09:00:00.1+03"):
    return f"101|10|repl|{app}|{addr}||5432|2026-10-01 00:00:00+03||{state}|0/1|0/1|0/1|0/1|||||async|{reply}\n"


REPL_2 = HDR + row("node2", "10.0.0.12") + row("node3", "10.0.0.13", reply="2026-10-21 09:00:01.2+03")
ARCH_HDR = "archived_count|last_archived_wal|last_archived_time|failed_count|last_failed_wal|last_failed_time|stats_reset\n"
ARCH_OK = ARCH_HDR + "500|0000000100000000000000AA|2026-10-21 08:59:00+03|0|||2026-01-01 00:00:00+03\n"


def ssh(repl=REPL_2, arch=ARCH_OK):
    return FakeSSH({
        "pg_stat_replication": (repl, "", 0),
        "pg_stat_archiver": (arch, "", 0),
    })


async def run(s, params=None):
    c = ReplicationCheck()
    return await c.run(s, resolve_params(c, params or {}), NOW)


async def test_ok_shows_client_addr_and_reply_time():
    r = await run(ssh())
    assert r.status == "OK"
    assert r.summary == "2 replica: 10.0.0.12, 10.0.0.13"
    assert r.tables[0].columns == ["client_addr", "application_name", "state", "reply_time"]
    assert r.tables[0].rows == [
        ["10.0.0.12", "node2", "streaming", "2026-10-21 09:00:00.1+03"],
        ["10.0.0.13", "node3", "streaming", "2026-10-21 09:00:01.2+03"],
    ]


async def test_archiver_table_has_all_columns():
    r = await run(ssh())
    assert r.tables[1].title == "pg_stat_archiver"
    assert r.tables[1].columns == ["archived_count", "last_archived_wal", "last_archived_time",
                                   "failed_count", "last_failed_wal", "last_failed_time", "stats_reset"]
    assert r.tables[1].rows[0][0] == "500"


async def test_command_uses_params():
    s = ssh()
    await run(s, {"psql_user": "dbadmin"})
    assert s.calls[0] == ("psql -U dbadmin -d postgres -X -A -F '|' -P footer=off "
                          "-c \"table pg_stat_replication;\"")


async def test_null_client_addr_shown_as_local():
    r = await run(ssh(repl=HDR + row("node2", "")))
    assert r.summary == "1 replica: local"


async def test_no_replica_is_fail():
    r = await run(ssh(repl=HDR))
    assert r.status == "FAIL" and r.summary == "Replica bağlı değil"


async def test_not_streaming_is_warn():
    r = await run(ssh(repl=HDR + row("node2", "10.0.0.12", state="catchup")))
    assert r.status == "WARN"


async def test_last_archive_failed_is_fail():
    arch = ARCH_HDR + "500|AA|2026-10-21 08:00:00+03|3|AB|2026-10-21 08:30:00+03|2026-01-01 00:00:00+03\n"
    r = await run(ssh(arch=arch))
    assert r.status == "FAIL" and "Son archive başarısız" in r.summary


async def test_old_failures_is_warn():
    arch = ARCH_HDR + "500|AA|2026-10-21 08:59:00+03|3|AB|2026-10-20 08:30:00+03|2026-01-01 00:00:00+03\n"
    r = await run(ssh(arch=arch))
    assert r.status == "WARN"


async def test_psql_error_is_error():
    s = FakeSSH({"pg_stat_replication": ("", "psql: error: connection to server failed\nmore", 2)})
    r = await run(s)
    assert r.status == "ERROR" and r.summary == "psql: error: connection to server failed"


def test_invalid_user_rejected():
    with pytest.raises(ValueError):
        resolve_params(ReplicationCheck(), {"psql_user": "x;id"})
