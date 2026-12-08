import re
from dataclasses import dataclass
from datetime import datetime

from croniter import CroniterError, croniter

from app.i18n import t
from app import validation
from app.checks.base import CheckResult, SSHRunner, Status, Table, worst
from app.checks.remote import scan_log, stat_file, tail

_ENV = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*\s*=")
_REDIRECT = re.compile(r"(?<![\d&>])1?>>?(?!&)\s*([^\s;&|]+)")
_MACROS = {"@yearly", "@annually", "@monthly", "@weekly", "@daily", "@midnight", "@hourly"}
_ORDER: list[Status] = ["OK", "WARN", "FAIL", "ERROR"]
COLUMN_KEYS = ["cron.col.schedule", "cron.col.log", "cron.col.expected", "cron.col.mtime", "cron.col.status",
               "cron.col.note"]


@dataclass
class CronJob:
    schedule: str
    command: str
    log_path: str | None


def parse_crontab(text: str) -> list[CronJob]:
    jobs = []
    for raw in text.replace("\r\n", "\n").split("\n"):
        line = raw.strip()
        if not line or line.startswith("#") or _ENV.match(line):
            continue
        parts = line.split()
        if parts[0].startswith("@"):
            if parts[0] not in _MACROS or len(parts) < 2:
                continue
            schedule, command = parts[0], line[len(parts[0]):].strip()
        else:
            if len(parts) < 6:
                continue
            schedule, command = " ".join(parts[:5]), line.split(None, 5)[5]
        m = _REDIRECT.search(command)
        log_path = m[1] if m and not m[1].startswith("/dev/") else None
        jobs.append(CronJob(schedule, command, log_path))
    return jobs


def _fmt(d: datetime, tz) -> str:
    return d.astimezone(tz).strftime("%Y-%m-%d %H:%M")


class CronLogsCheck:
    id = "cron_logs"

    @property
    def title(self) -> str:
        return t("check.cron_logs")

    params_schema = {
        "error_keywords": {"type": "list", "default": ["ERROR", "FATAL", "PANIC", "could not"],
                           "label": "param.error_keywords"},
        "exclude_jobs": {"type": "list", "default": [], "label": "param.exclude_jobs"},
    }

    async def run(self, ssh: SSHRunner, params: dict, now: datetime) -> CheckResult:
        out, err, code = await ssh.run("crontab -l")
        if code != 0:
            if "no crontab" in err.lower():
                return CheckResult("WARN", t("cron.empty"), err)
            return CheckResult("ERROR", (err.strip().splitlines() or [t("cmd.failed", cmd="crontab -l")])[0], err)

        jobs = [j for j in parse_crontab(out)
                if not any(x in j.command for x in params["exclude_jobs"])]
        rows, statuses, details = [], [], []
        for job in jobs:
            if job.log_path is None:
                rows.append([job.schedule, "", "", "", "—", t("cron.no_redirect")])
                continue
            try:
                expected = croniter(job.schedule, now).get_prev(datetime)
            except (CroniterError, ValueError):
                statuses.append("ERROR")
                rows.append([job.schedule, job.log_path, "", "", "ERROR", t("cron.bad_schedule")])
                continue
            status, note, hits = await self._check_job(ssh, job, params, now, expected)
            statuses.append(status)
            rows.append([job.schedule, job.log_path, _fmt(expected, now.tzinfo), note[1], status, note[0]])
            if hits:
                details.append(f"== {job.log_path} ==\n" + "\n".join(hits))

        counts = {s: statuses.count(s) for s in _ORDER if statuses.count(s)}
        summary = t("cron.summary", n=len(statuses), counts=", ".join(f"{n} {s}" for s, n in counts.items()))
        if not statuses:
            summary = t("cron.no_jobs")
        return CheckResult(worst(statuses), summary, "\n\n".join(details), [Table(t("cron.table"), [t(k) for k in COLUMN_KEYS], rows)])

    async def _check_job(self, ssh, job: CronJob, params: dict, now: datetime, expected: datetime):
        try:
            validation.remote_path(job.log_path)
        except ValueError:
            return "ERROR", (t("cron.bad_path"), ""), []
        try:
            st = await stat_file(ssh, job.log_path)
        except RuntimeError as e:
            return "ERROR", (str(e), ""), []
        if st is None:
            return "FAIL", (t("cron.no_log"), ""), []
        mtime = _fmt(st[0], now.tzinfo)
        if st[0] < expected:
            return "FAIL", (t("cron.not_run"), mtime), []
        try:
            text = await tail(ssh, job.log_path)
        except RuntimeError as e:
            return "ERROR", (str(e), mtime), []
        hits = scan_log(text, params["error_keywords"], now.date())
        if hits:
            return "FAIL", (t("cron.error_lines", n=len(hits)), mtime), hits
        return "OK", ("", mtime), []
