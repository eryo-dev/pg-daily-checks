import shlex
from datetime import date, datetime

from app.i18n import t
from app.checks.base import CheckResult, SSHRunner


def render_pattern(pattern: str, d: date) -> str:
    return (pattern.replace("{YYYYMMDD}", d.strftime("%Y%m%d"))
            .replace("{YYYY}", d.strftime("%Y"))
            .replace("{MM}", d.strftime("%m"))
            .replace("{DD}", d.strftime("%d")))


class DumpCheck:
    id = "dump"

    @property
    def title(self) -> str:
        return t("check.dump")

    params_schema = {
        "directory": {"type": "str", "default": "/backup/dump", "label": "param.directory", "validate": "path"},
        "pattern": {"type": "str", "default": "db_{YYYYMMDD}.sql.gz", "label": "param.pattern",
                    "validate": "pattern"},
    }

    async def run(self, ssh: SSHRunner, params: dict, now: datetime) -> CheckResult:
        directory = params["directory"].rstrip("/") or "/"
        name = render_pattern(params["pattern"], now.date())
        out, err, code = await ssh.run(f"test -f {shlex.quote(directory + '/' + name)} && echo 1 || echo 0")
        listing, lerr, _ = await ssh.run(f"ls -lt {shlex.quote(directory)} | head -n 10")
        details = listing + lerr
        if out.strip() == "1":
            return CheckResult("OK", t("dump.exists", name=name), details)
        if out.strip() == "0":
            return CheckResult("FAIL", t("dump.missing", name=name), details)
        return CheckResult("ERROR", (err.strip().splitlines() or [t("cmd.failed", cmd="test -f")])[0], details)
