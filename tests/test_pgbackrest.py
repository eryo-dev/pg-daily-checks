import json
from datetime import datetime, timedelta, timezone

import pytest

from app.checks.base import resolve_params
from app.checks.pgbackrest import PgBackRestCheck
from tests.conftest import FakeSSH

NOW = datetime(2026, 10, 21, 9, 0, tzinfo=timezone(timedelta(hours=3)))
T = int(NOW.timestamp())
LOG = "/var/log/pgbackrest/main-backup.log"


def info(backups, code=0, message="ok"):
    return json.dumps([{"name": "main", "status": {"code": code, "message": message}, "backup": backups}])


def backup(kind="full", hours_ago=8):
    stop = T - hours_ago * 3600
    return {"label": "20261021-010000F", "type": kind, "timestamp": {"start": stop - 1000, "stop": stop},
            "info": {"size": 13207024435}}


def ssh(info_json, log=("2026-10-21 01:00:00.000 P00   INFO: backup command end: completed successfully\n", True)):
    content, exists = log
    return FakeSSH({
        "pgbackrest info --output=json": (info_json, "", 0),
        f"stat -c '%Y %s' -- {LOG}": (f"{T} 100\n" if exists else "MISSING\n", "", 0),
        f"tail -n 2000 -- {LOG}": (content, "", 0),
    })


async def run(s, params=None):
    c = PgBackRestCheck()
    return await c.run(s, resolve_params(c, params or {}), NOW)


async def test_full_within_24h_ok():
    r = await run(ssh(info([backup()])))
    assert r.status == "OK"
    assert r.summary == "main: full 2026-10-21 01:00, 12.3 GB"


async def test_only_incr_when_full_expected_fail():
    r = await run(ssh(info([backup("incr")])))
    assert r.status == "FAIL" and "Son 24 saatte full backup yok" in r.summary


async def test_expected_any_accepts_incr():
    r = await run(ssh(info([backup("incr")])), {"expected_type": "any"})
    assert r.status == "OK"


async def test_full_too_old_fail():
    r = await run(ssh(info([backup(hours_ago=30)])))
    assert r.status == "FAIL"


async def test_no_backups_fail():
    r = await run(ssh(info([])))
    assert r.status == "FAIL"


async def test_status_code_nonzero_fail():
    r = await run(ssh(info([], code=1, message="missing stanza path")))
    assert r.status == "FAIL"
    assert "missing stanza path" in r.tables[0].rows[0][5]


async def test_log_error_today_fail():
    log = ("2026-10-21 01:00:00.000 P00  ERROR: [082]: WAL segment was not archived\n", True)
    r = await run(ssh(info([backup()]), log=log))
    assert r.status == "FAIL" and "WAL segment" in r.details


async def test_log_missing_warn():
    r = await run(ssh(info([backup()]), log=("", False)))
    assert r.status == "WARN"


async def test_stanza_param_in_command():
    s = ssh(info([backup()]))
    await run(s, {"stanza": "main"})
    assert s.calls[0] == "pgbackrest info --output=json --stanza=main"


async def test_bad_json_is_error():
    r = await run(ssh("not json"))
    assert r.status == "ERROR"


def test_bad_expected_type_rejected():
    with pytest.raises(ValueError):
        resolve_params(PgBackRestCheck(), {"expected_type": "weekly"})


async def test_no_stanzas_fail():
    r = await run(ssh("[]"))
    assert r.status == "FAIL" and "Stanza bulunamadı" in r.summary
