import json
import shlex
from datetime import datetime, timedelta, timezone

from app.i18n import t
from app.checks.base import CheckResult, SSHRunner, Table, worst
from app.checks.remote import scan_log, stat_file, tail


def human_size(n: int) -> str:
    size = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    return f"{size:.1f} TB"


class PgBackRestCheck:
    id = "pgbackrest"

    @property
    def title(self) -> str:
        return t("check.pgbackrest")

    params_schema = {
        "stanza": {"type": "str", "default": "", "label": "param.stanza", "validate": "ident",
                   "optional": True},
        "expected_type": {"type": "str", "default": "full", "label": "param.expected_type",
                          "choices": ["full", "diff", "incr", "any"]},
        "max_age_hours": {"type": "int", "default": 24, "label": "param.max_age_hours", "min": 1, "max": 720},
        "log_path": {"type": "str", "default": "/var/log/pgbackrest/main-backup.log", "label": "param.log_path", "validate": "path"},
        "error_keywords": {"type": "list", "default": ["ERROR", "FATAL"], "label": "param.error_keywords"},
    }

    async def run(self, ssh: SSHRunner, params: dict, now: datetime) -> CheckResult:
        cmd = "pgbackrest info --output=json"
        if params["stanza"]:
            cmd += f" --stanza={shlex.quote(params['stanza'])}"
        out, err, code = await ssh.run(cmd)
        if code != 0:
            return CheckResult("ERROR", (err.strip().splitlines() or [t("cmd.failed", cmd="pgbackrest info")])[0], err)
        try:
            stanzas = json.loads(out)
        except json.JSONDecodeError:
            return CheckResult("ERROR", t("pgbr.bad_json"), out)

        if not stanzas:
            return CheckResult("FAIL", t("pgbr.no_stanza"), out)
        kind, max_age = params["expected_type"], params["max_age_hours"]
        label = t("pgbr.backup_any") if kind == "any" else t("pgbr.backup_kind", kind=kind)
        cutoff = now - timedelta(hours=max_age)
        rows, statuses, notes = [], [], []
        for st in stanzas:
            name = st.get("name", "?")
            status_obj = st.get("status", {})
            candidates = [b for b in st.get("backup", []) if kind == "any" or b.get("type") == kind]
            last = max(candidates, key=lambda b: b["timestamp"]["stop"], default=None)
            stop = datetime.fromtimestamp(last["timestamp"]["stop"], timezone.utc).astimezone(now.tzinfo) if last else None
            size = human_size(last.get("info", {}).get("size", 0)) if last else ""
            stop_s = stop.strftime("%Y-%m-%d %H:%M") if stop else ""
            if status_obj.get("code", 0) != 0:
                status, note = "FAIL", status_obj.get("message", "")
            elif stop is None or stop < cutoff:
                status, note = "FAIL", t("pgbr.none_recent", hours=max_age, label=label)
            else:
                status, note = "OK", ""
            statuses.append(status)
            rows.append([name, status, last.get("label", "") if last else "", stop_s, size, note])
            if status != "OK":
                notes.append(f"{name}: {note or t('pgbr.error')}")
            else:
                notes.append(f"{name}: {last['type']} {stop_s}, {size}")

        log_status, log_note, hits = await self._check_log(ssh, params, now)
        statuses.append(log_status)
        rows.append([params["log_path"], log_status, "", "", "", log_note])
        if log_note:
            notes.append(log_note)

        details = "\n".join(hits) + ("\n\n" if hits else "") + out
        columns = [t("pgbr.col.stanza"), t("pgbr.col.status"), t("pgbr.col.last", label=label),
                   t("pgbr.col.stop"), t("pgbr.col.size"), t("pgbr.col.note")]
        return CheckResult(worst(statuses), "; ".join(notes), details, [Table(t("pgbr.table"), columns, rows)])

    async def _check_log(self, ssh, params, now):
        path = params["log_path"]
        try:
            st = await stat_file(ssh, path)
        except RuntimeError as e:
            return "ERROR", str(e), []
        if st is None:
            return "WARN", t("pgbr.log_missing", name=path.rsplit("/", 1)[-1]), []
        try:
            text = await tail(ssh, path)
        except RuntimeError as e:
            return "ERROR", str(e), []
        hits = scan_log(text, params["error_keywords"], now.date())
        if hits:
            return "FAIL", t("pgbr.log_errors", n=len(hits)), hits
        return "OK", "", []
