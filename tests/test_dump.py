from datetime import date, datetime, timedelta, timezone

from app.checks.base import resolve_params
from app.checks.dump import DumpCheck, render_pattern
from tests.conftest import FakeSSH

TZ = timezone(timedelta(hours=3))


def test_render():
    assert render_pattern("db_{YYYYMMDD}.sql.gz", date(2026, 10, 10)) == "db_20261010.sql.gz"


def test_render_parts():
    assert render_pattern("{YYYY}-{MM}-{DD}.gz", date(2026, 1, 5)) == "2026-01-05.gz"


def ssh(flag):
    return FakeSSH({"test -f": (f"{flag}\n", "", 0), "ls -lt": ("total 0\n", "", 0)})


async def run(s, now, params=None):
    c = DumpCheck()
    return await c.run(s, resolve_params(c, params or {}), now)


async def test_exists_ok():
    s = ssh(1)
    r = await run(s, datetime(2026, 10, 10, 9, 0, tzinfo=TZ))
    assert r.status == "OK" and r.summary == "db_20261010.sql.gz mevcut"
    assert s.calls[0] == "test -f /backup/dump/db_20261010.sql.gz && echo 1 || echo 0"


async def test_missing_fail():
    r = await run(ssh(0), datetime(2026, 10, 11, 9, 0, tzinfo=TZ))
    assert r.status == "FAIL" and r.summary == "db_20261011.sql.gz yok"


async def test_uses_server_date():
    s = ssh(1)
    await run(s, datetime(2026, 10, 11, 0, 30, tzinfo=TZ))
    assert "db_20261011.sql.gz" in s.calls[0]


async def test_listing_in_details():
    r = await run(ssh(1), datetime(2026, 10, 10, 9, 0, tzinfo=TZ))
    assert "total 0" in r.details
