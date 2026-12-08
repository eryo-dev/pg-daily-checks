import json
import os
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

import asyncssh

from app import validation
from app.checks.base import CheckResult, SSHRunner
from app.checks.dump import render_pattern
from app.checks.remote import decode
from app.i18n import get_language, t
from app.job_templates import BY_ID as TEMPLATES_BY_ID

JOBS_FILE = Path(os.environ.get("DBCHECKS_JOBS", Path(__file__).resolve().parent.parent / "jobs.json"))
MAX_OUTPUT_LINES = 2000


@dataclass
class Job:
    id: str
    name: str | dict
    command: str
    description: str | dict = ""
    timeout: int = 30
    fail_if: list[str] = field(default_factory=list)
    warn_if: list[str] = field(default_factory=list)
    ok_if: list[str] = field(default_factory=list)


def localized(v: str | dict) -> str:
    if isinstance(v, dict):
        return v.get(get_language()) or v.get("en") or next(iter(v.values()), "")
    return v


def _parse_job(raw: dict) -> Job:
    jid = raw.get("id")
    try:
        validation.ident(jid)
    except ValueError:
        raise ValueError(t("job.field", id=jid, field="id"))

    def bad(name):
        return ValueError(t("job.field", id=jid, field=name))

    def text_or_lang(v):
        return isinstance(v, str) or (isinstance(v, dict) and v and all(isinstance(x, str) for x in v.values()))

    if not text_or_lang(raw.get("name")):
        raise bad("name")
    if not isinstance(raw.get("command"), str) or not raw["command"].strip():
        raise bad("command")
    if "description" in raw and not text_or_lang(raw["description"]):
        raise bad("description")
    timeout = raw.get("timeout", 30)
    if not isinstance(timeout, int) or not 1 <= timeout <= 600:
        raise bad("timeout")
    rules = {}
    for k in ("fail_if", "warn_if", "ok_if"):
        v = raw.get(k, [])
        if not isinstance(v, list) or not all(isinstance(x, str) and x for x in v):
            raise bad(k)
        rules[k] = v
    return Job(id=jid, name=raw["name"], command=raw["command"], description=raw.get("description", ""),
               timeout=timeout, **rules)


def _read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ValueError(t("job.file_invalid", e=e))
    if not isinstance(data, dict) or not isinstance(data.get("jobs"), list):
        raise ValueError(t("job.file_invalid", e='{"jobs": [...]}'))
    return data["jobs"]


def load_jobs(path: Path = None) -> list[Job]:
    path = path or JOBS_FILE
    jobs, seen = [], set()
    for raw in _read(path):
        if not isinstance(raw, dict):
            raise ValueError(t("job.file_invalid", e=repr(raw)[:60]))
        try:
            job = _parse_job(raw)
        except ValueError as e:
            raise ValueError(t("job.file_invalid", e=e))
        if job.id in seen:
            raise ValueError(t("job.file_invalid", e=t("job.dup_id", id=job.id)))
        seen.add(job.id)
        jobs.append(job)
    return jobs


def add_template(template_id: str, path: Path = None) -> Job:
    path = path or JOBS_FILE
    template = TEMPLATES_BY_ID[template_id]
    raw = _read(path)
    load_jobs(path)
    if any(j.get("id") == template_id for j in raw):
        raise ValueError(t("job.dup_id", id=template_id))
    raw.append(dict(template))
    _atomic_write(path, json.dumps({"jobs": raw}, ensure_ascii=False, indent=2) + "\n")
    return _parse_job(template)


def _atomic_write(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)
    except OSError as e:
        tmp.unlink(missing_ok=True)
        raise ValueError(t("job.write_failed", e=e))


def _matches(rule: str, text: str) -> list[str]:
    if rule.startswith("re:"):
        try:
            rx = re.compile(rule[3:], re.IGNORECASE)
            return [line for line in text.split("\n") if rx.search(line)]
        except re.error:
            pass
    needle = rule.lower()
    return [line for line in text.split("\n") if needle in line.lower()]


def evaluate(job: Job, out: str, err: str, code: int) -> CheckResult:
    out = "\n".join(decode(out).split("\n")[-MAX_OUTPUT_LINES:])
    details = out + (("\n--- stderr ---\n" + err) if err.strip() else "")
    if code != 0:
        return CheckResult("FAIL", t("job.exit", code=code), details)
    for rule in job.fail_if:
        if hits := _matches(rule, out):
            return CheckResult("FAIL", t("job.fail_if", m=hits[0].strip()[:120]), details)
    for rule in job.ok_if:
        if not _matches(rule, out):
            return CheckResult("FAIL", t("job.ok_missing", m=rule), details)
    for rule in job.warn_if:
        if hits := _matches(rule, out):
            return CheckResult("WARN", t("job.warn_if", m=hits[0].strip()[:120]), details)
    return CheckResult("OK", t("job.ok"), details)


class JobCheck:
    params_schema: dict = {}

    def __init__(self, job: Job):
        self.job = job
        self.id = f"job:{job.id}"

    @property
    def title(self) -> str:
        return localized(self.job.name)

    async def run(self, ssh: SSHRunner, params: dict, now: datetime) -> CheckResult:
        cmd = render_pattern(self.job.command, now.date())
        try:
            out, err, code = await ssh.run(cmd, timeout=self.job.timeout)
        except asyncssh.TimeoutError:
            return CheckResult("ERROR", t("ssh.cmd_timeout", s=self.job.timeout), t("hint.cmd_timeout"))
        return evaluate(self.job, out, err, code)

    def to_dict(self) -> dict:
        return {**asdict(self.job), "name": self.title, "description": localized(self.job.description)}
