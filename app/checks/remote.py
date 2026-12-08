import re
import shlex
from datetime import date, datetime, timedelta, timezone

from app.i18n import t
from app.checks.base import SSHRunner

LOG_TAIL_LINES = 2000
_DATE = re.compile(r"(\d{4}-\d{2}-\d{2})")


def decode(s: str) -> str:
    return s.replace("\r\n", "\n").replace("\r", "\n")


async def server_now(ssh: SSHRunner) -> datetime:
    out, err, code = await ssh.run("date +%s%z")
    if code != 0:
        raise RuntimeError(err.strip() or t("remote.date_failed"))
    m = re.fullmatch(r"(\d+)([+-])(\d{2})(\d{2})", out.strip())
    if not m:
        raise RuntimeError(t("remote.date_bad", out=out.strip()))
    sign = 1 if m[2] == "+" else -1
    offset = sign * (int(m[3]) * 3600 + int(m[4]) * 60)
    tz = timezone(timedelta(seconds=offset))
    return datetime.fromtimestamp(int(m[1]), tz)


async def stat_file(ssh: SSHRunner, path: str) -> tuple[datetime, int] | None:
    out, err, code = await ssh.run(f"stat -c '%Y %s' -- {shlex.quote(path)} || echo MISSING")
    out = out.strip()
    if "Permission denied" in err:
        raise RuntimeError(t("remote.no_permission", err=err.strip()))
    if out.endswith("MISSING") or not out:
        return None
    mtime, size = out.split()
    return datetime.fromtimestamp(int(mtime), timezone.utc), int(size)


async def tail(ssh: SSHRunner, path: str, n: int = LOG_TAIL_LINES) -> str:
    out, err, code = await ssh.run(f"tail -n {int(n)} -- {shlex.quote(path)}")
    if code != 0:
        raise RuntimeError(err.strip() or t("remote.unreadable", path=path))
    return decode(out)


def scan_log(text: str, keywords: list[str], today: date) -> list[str]:
    lines = decode(text).split("\n")
    dated = any(_DATE.search(line) for line in lines)
    lowered = [k.lower() for k in keywords]
    current = None
    hits = []
    for line in lines:
        m = _DATE.search(line)
        if m:
            try:
                current = date.fromisoformat(m[1])
            except ValueError:
                pass
        in_scope = (current == today) if dated else True
        if in_scope and any(k in line.lower() for k in lowered):
            hits.append(line)
    return hits
