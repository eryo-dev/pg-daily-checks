import shlex
from datetime import datetime

from app.i18n import t
from app.checks.base import CheckResult, SSHRunner, Table, worst

REPLICA_COLUMNS = ["client_addr", "application_name", "state", "reply_time"]


def parse_psql(out: str) -> tuple[list[str], list[list[str]]]:
    lines = [line for line in out.replace("\r\n", "\n").split("\n") if line]
    if not lines:
        return [], []
    return lines[0].split("|"), [line.split("|") for line in lines[1:]]


def _ts(v: str) -> datetime | None:
    try:
        return datetime.fromisoformat(v) if v else None
    except ValueError:
        return None


class ReplicationCheck:
    id = "replication"

    @property
    def title(self) -> str:
        return t("check.replication")

    params_schema = {
        "psql_user": {"type": "str", "default": "postgres", "label": "param.psql_user", "validate": "ident"},
        "database": {"type": "str", "default": "postgres", "label": "param.database", "validate": "ident"},
    }

    def _cmd(self, params: dict, view: str) -> str:
        return (f"psql -U {shlex.quote(params['psql_user'])} -d {shlex.quote(params['database'])} "
                f"-X -A -F '|' -P footer=off -c \"table {view};\"")

    async def run(self, ssh: SSHRunner, params: dict, now: datetime) -> CheckResult:
        raw = {}
        for view in ("pg_stat_replication", "pg_stat_archiver"):
            out, err, code = await ssh.run(self._cmd(params, view))
            if code != 0:
                first = (err.strip().splitlines() or [t("cmd.exit", code=code)])[0]
                return CheckResult("ERROR", first, err)
            raw[view] = out

        details = "\n".join(f"== {v} ==\n{o}" for v, o in raw.items())
        rcols, rrows = parse_psql(raw["pg_stat_replication"])
        replicas = [dict(zip(rcols, r)) for r in rrows]
        acols, arows = parse_psql(raw["pg_stat_archiver"])
        archiver = dict(zip(acols, arows[0])) if arows else {}

        tables = [
            Table(t("repl.title_replicas"), REPLICA_COLUMNS, [[r.get(c, "") for c in REPLICA_COLUMNS] for r in replicas]),
            Table("pg_stat_archiver", acols, arows),
        ]

        statuses, notes = [], []
        if not replicas:
            statuses.append("FAIL")
            notes.append(t("repl.none"))
        else:
            not_streaming = [r.get("application_name", "?") for r in replicas if r.get("state") != "streaming"]
            if not_streaming:
                statuses.append("WARN")
                notes.append(t("repl.not_streaming", names=", ".join(not_streaming)))
            addrs = ", ".join(r.get("client_addr") or "local" for r in replicas)
            notes.insert(0, t("repl.count", n=len(replicas), addrs=addrs))

        last_ok, last_fail = _ts(archiver.get("last_archived_time", "")), _ts(archiver.get("last_failed_time", ""))
        if last_fail and (not last_ok or last_fail > last_ok):
            statuses.append("FAIL")
            notes.append(t("repl.archive_failed", wal=archiver.get("last_failed_wal", "")))
        elif archiver.get("failed_count", "0") not in ("", "0"):
            statuses.append("WARN")
            notes.append(t("repl.archive_old_failures", n=archiver["failed_count"]))

        return CheckResult(worst(statuses), "; ".join(notes), details, tables)
