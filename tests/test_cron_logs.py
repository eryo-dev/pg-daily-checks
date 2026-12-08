from datetime import datetime, timedelta, timezone

from app.checks.base import resolve_params
from app.checks.cron_logs import CronLogsCheck, parse_crontab
from tests.conftest import FakeSSH

TZ = timezone(timedelta(hours=3))
NOW = datetime(2026, 10, 21, 9, 0, tzinfo=TZ)
LOG = "/tmp/cleanup_job.log"
JOB = f"0 6 * * * psql -d example_db -f /opt/scripts/cleanup.sql > {LOG} 2>&1\n"

CRON = f"""MAILTO=""
# yorum
{JOB}*/15 * * * * /usr/bin/foo >> /tmp/foo.log
@daily /bin/bar 1> /tmp/bar.log
@reboot /bin/boot > /tmp/boot.log
30 2 * * * /bin/noredirect 2>&1
"""


def ts(d: datetime) -> str:
    return str(int(d.timestamp()))


def make_ssh(crontab=JOB, files=None, crontab_err=("", 0)):
    resp = {"crontab -l": (crontab, crontab_err[0], crontab_err[1])}
    for path, (mtime, content) in (files or {}).items():
        resp[f"stat -c '%Y %s' -- {path}"] = (f"{ts(mtime)} 10\n" if mtime else "MISSING\n", "", 0)
        resp[f"tail -n 2000 -- {path}"] = (content, "", 0)
    return FakeSSH(resp)


async def run(ssh, now=NOW, params=None):
    c = CronLogsCheck()
    return await c.run(ssh, resolve_params(c, params or {}), now)


def test_parse_extracts_log_paths():
    jobs = parse_crontab(CRON)
    assert [j.log_path for j in jobs] == [LOG, "/tmp/foo.log", "/tmp/bar.log", None]
    assert jobs[0].schedule == "0 6 * * *"
    assert jobs[2].schedule == "@daily"


async def test_log_updated_today_no_errors_ok():
    r = await run(make_ssh(files={LOG: (NOW.replace(hour=6, second=5), "DELETE 12\n")}))
    assert r.status == "OK"
    assert r.tables[0].rows[0][4] == "OK"


async def test_log_older_than_expected_fail():
    r = await run(make_ssh(files={LOG: (NOW.replace(hour=6) - timedelta(days=1), "DELETE 1\n")}))
    assert r.status == "FAIL"
    assert "Job beklenen saatte çalışmamış" in r.tables[0].rows[0][5]


async def test_log_missing_fail():
    r = await run(make_ssh(files={LOG: (None, "")}))
    assert r.status == "FAIL"
    assert "Log dosyası yok" in r.tables[0].rows[0][5]


async def test_error_keyword_today_fail():
    content = "psql:/opt/scripts/cleanup.sql:3: ERROR: relation x does not exist\n"
    r = await run(make_ssh(files={LOG: (NOW.replace(hour=6, second=5), content)}))
    assert r.status == "FAIL"
    assert "relation x does not exist" in r.details


async def test_expected_uses_server_timezone():
    now = datetime(2026, 10, 21, 5, 30, tzinfo=TZ)
    r = await run(make_ssh(files={LOG: (datetime(2026, 10, 20, 6, 0, 5, tzinfo=TZ), "ok\n")}), now=now)
    assert r.status == "OK"


async def test_no_crontab_is_warn():
    r = await run(make_ssh(crontab="", crontab_err=("no crontab for postgres", 1)))
    assert r.status == "WARN" and r.summary == "Crontab boş"


async def test_crontab_other_error_is_error():
    r = await run(make_ssh(crontab="", crontab_err=("permission denied", 1)))
    assert r.status == "ERROR"


async def test_exclude_jobs_skips():
    s = make_ssh(crontab=JOB + "*/15 * * * * /usr/bin/foo >> /tmp/foo.log\n",
                 files={LOG: (NOW.replace(hour=6, second=5), "ok\n")})
    r = await run(s, params={"exclude_jobs": ["foo"]})
    assert [row[1] for row in r.tables[0].rows] == [LOG]


async def test_invalid_log_path_is_error_row():
    r = await run(make_ssh(crontab="0 6 * * * x > /tmp/$(id).log\n"))
    assert r.status == "ERROR"
    assert "Geçersiz log yolu" in r.tables[0].rows[0][5]


async def test_summary_counts():
    crontab = JOB + "0 7 * * * /bin/a > /tmp/a.log\n0 8 * * * /bin/b > /tmp/b.log\n30 2 * * * /bin/c\n"
    files = {
        LOG: (NOW.replace(hour=6, second=5), "ok\n"),
        "/tmp/a.log": (NOW.replace(hour=7, second=5), "ok\n"),
        "/tmp/b.log": (None, ""),
    }
    r = await run(make_ssh(crontab=crontab, files=files))
    assert r.summary == "3 job: 2 OK, 1 FAIL"


def test_parse_ignores_dev_null_and_stderr_only():
    jobs = parse_crontab("0 1 * * * /x.sh > /dev/null 2>&1\n0 2 * * * /y.sh 2>>/var/log/err.log\n"
                         "0 3 * * * /z.sh >>/tmp/z.log 2>>/tmp/z.err\n")
    assert [j.log_path for j in jobs] == [None, None, "/tmp/z.log"]


async def test_invalid_schedule_is_row_error_not_crash():
    crontab = "61 6 * * * /bin/a > /tmp/a.log\n" + JOB
    r = await run(make_ssh(crontab=crontab, files={LOG: (NOW.replace(hour=6, second=5), "ok\n")}))
    assert [row[4] for row in r.tables[0].rows] == ["ERROR", "OK"]
    assert r.tables[0].rows[0][5] == "Geçersiz zamanlama"
