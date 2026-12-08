import json
from datetime import datetime, timedelta, timezone

import pytest

from app import i18n
from app.job_templates import TEMPLATES
from app.jobs import Job, JobCheck, add_template, evaluate, load_jobs
from tests.conftest import FakeSSH

NOW = datetime(2026, 10, 21, 9, 0, tzinfo=timezone(timedelta(hours=3)))


@pytest.fixture(autouse=True)
def restore_language():
    yield
    i18n.set_language("tr")


def write(tmp_path, jobs):
    p = tmp_path / "jobs.json"
    p.write_text(json.dumps({"jobs": jobs}), encoding="utf-8")
    return p


def test_missing_file_is_empty(tmp_path):
    assert load_jobs(tmp_path / "yok.json") == []


def test_load_defaults(tmp_path):
    jobs = load_jobs(write(tmp_path, [{"id": "disk", "name": "Disk", "command": "df -h"}]))
    assert jobs == [Job(id="disk", name="Disk", command="df -h")]
    assert jobs[0].timeout == 30 and jobs[0].fail_if == []


@pytest.mark.parametrize("bad", [
    [{"id": "a b", "name": "x", "command": "ls"}],
    [{"id": "a", "name": "x", "command": ""}],
    [{"id": "a", "name": "x", "command": "ls", "timeout": 0}],
    [{"id": "a", "name": "x", "command": "ls", "fail_if": "ERROR"}],
    [{"id": "a", "name": "x", "command": "ls"}, {"id": "a", "name": "y", "command": "ls"}],
])
def test_invalid_file_rejected(tmp_path, bad):
    with pytest.raises(ValueError, match="jobs.json"):
        load_jobs(write(tmp_path, bad))


def test_broken_json_rejected(tmp_path):
    p = tmp_path / "jobs.json"
    p.write_text("{not json", encoding="utf-8")
    with pytest.raises(ValueError, match="jobs.json"):
        load_jobs(p)


def test_localized_name(tmp_path):
    job = load_jobs(write(tmp_path, [{"id": "d", "name": {"tr": "Disk doluluğu", "en": "Disk usage"},
                                      "command": "df"}]))[0]
    check = JobCheck(job)
    assert check.id == "job:d" and check.title == "Disk doluluğu"
    i18n.set_language("en")
    assert check.title == "Disk usage"


def job(**kw):
    return Job(id="j", name="J", command="cmd", **kw)


def test_exit_code_nonzero_fail():
    r = evaluate(job(), "", "ls: cannot access\n", 2)
    assert r.status == "FAIL" and r.summary == "Komut 2 çıkış koduyla bitti"
    assert "cannot access" in r.details


def test_fail_if_keyword_case_insensitive():
    r = evaluate(job(fail_if=["disk_full"]), "ok /\nDISK_FULL /data 93%\n", "", 0)
    assert r.status == "FAIL" and "DISK_FULL /data 93%" in r.summary


def test_warn_if_regex_any_output():
    r = evaluate(job(warn_if=["re:\\S"]), "slot_a\n", "", 0)
    assert r.status == "WARN"
    assert evaluate(job(warn_if=["re:\\S"]), "\n", "", 0).status == "OK"


def test_fail_beats_warn():
    assert evaluate(job(fail_if=["X"], warn_if=["Y"]), "X\nY\n", "", 0).status == "FAIL"


def test_ok_if_missing_fail():
    r = evaluate(job(ok_if=["accepting connections"]), "/tmp:5432 - no response\n", "", 0)
    assert r.status == "FAIL" and "accepting connections" in r.summary


def test_ok():
    r = evaluate(job(ok_if=["accepting"]), "/tmp:5432 - accepting connections\n", "", 0)
    assert r.status == "OK" and r.details == "/tmp:5432 - accepting connections\n"


def test_bad_regex_is_plain_text():
    assert evaluate(job(fail_if=["re:["]), "re:[ here\n", "", 0).status == "FAIL"


async def test_jobcheck_renders_date_and_timeout():
    ssh = FakeSSH({"ls /backup/db20261021.sql.gz": ("x\n", "", 0)})
    check = JobCheck(Job(id="d", name="D", command="ls /backup/db{YYYYMMDD}.sql.gz", timeout=90))
    r = await check.run(ssh, {}, NOW)
    assert r.status == "OK" and ssh.timeouts == [90]


def test_templates_are_valid_jobs(tmp_path):
    p = write(tmp_path, TEMPLATES)
    assert len(load_jobs(p)) == len(TEMPLATES) >= 5


def test_add_template_appends(tmp_path):
    p = write(tmp_path, [{"id": "mine", "name": "Mine", "command": "uptime"}])
    added = add_template(TEMPLATES[0]["id"], p)
    assert added.id == TEMPLATES[0]["id"]
    assert [j.id for j in load_jobs(p)] == ["mine", TEMPLATES[0]["id"]]


def test_add_template_creates_file(tmp_path):
    p = tmp_path / "jobs.json"
    add_template(TEMPLATES[0]["id"], p)
    assert len(load_jobs(p)) == 1


def test_add_template_twice_rejected(tmp_path):
    p = tmp_path / "jobs.json"
    add_template(TEMPLATES[0]["id"], p)
    with pytest.raises(ValueError):
        add_template(TEMPLATES[0]["id"], p)


def test_add_unknown_template_rejected(tmp_path):
    with pytest.raises(KeyError):
        add_template("rm_rf", tmp_path / "jobs.json")


def test_utf8_bom_accepted(tmp_path):
    p = tmp_path / "jobs.json"
    p.write_bytes(b"\xef\xbb\xbf" + json.dumps({"jobs": [{"id": "a", "name": "A", "command": "ls"}]}).encode())
    assert [j.id for j in load_jobs(p)] == ["a"]


async def test_job_timeout_reports_job_timeout():
    import asyncssh

    class SlowSSH:
        async def run(self, cmd, timeout=None):
            raise asyncssh.TimeoutError(None, None, None, None, None, None, None, None)

    r = await JobCheck(Job(id="s", name="S", command="sleep 999", timeout=300)).run(SlowSSH(), {}, NOW)
    assert r.status == "ERROR" and "300" in r.summary and r.details


def test_add_template_write_error_is_value_error(tmp_path, monkeypatch):
    from pathlib import Path
    def boom(*a, **k):
        raise PermissionError("locked")
    monkeypatch.setattr(Path, "write_text", boom)
    monkeypatch.setattr("app.jobs.os.replace", boom)
    with pytest.raises(ValueError, match="jobs.json"):
        add_template(TEMPLATES[0]["id"], tmp_path / "jobs.json")


def test_add_template_atomic_keeps_old_file_on_failure(tmp_path, monkeypatch):
    p = write(tmp_path, [{"id": "mine", "name": "Mine", "command": "uptime"}])
    before = p.read_text(encoding="utf-8")
    def boom(*a, **k):
        raise PermissionError("locked")
    monkeypatch.setattr("app.jobs.os.replace", boom)
    with pytest.raises(ValueError):
        add_template(TEMPLATES[0]["id"], p)
    assert p.read_text(encoding="utf-8") == before
    assert list(tmp_path.glob("*.tmp")) == []


def test_failed_services_template_fails_without_systemctl():
    from app.job_templates import BY_ID
    assert "|| true" not in BY_ID["failed_services"]["command"]


DF_SAMPLE = (
    "Filesystem Size Used Avail Use% Mounted on\n"
    "/dev/sda1 50G 30G 20G 60% /\n"
    "/dev/sda2 1014M 950M 64M 94% /boot\n"
    "/dev/sda3 200M 190M 10M 95% /boot/efi\n"
    "/dev/sdb1 100G 10G 90G 10% /bootstrap\n"
)


@pytest.mark.skipif(not __import__("shutil").which("awk"), reason="awk yok")
def test_disk_usage_template_ignores_boot():
    import shlex
    import shutil
    import subprocess
    from app.job_templates import BY_ID
    prog, script = shlex.split(BY_ID["disk_usage"]["command"].split("|", 1)[1])
    assert prog == "awk"
    out = subprocess.run([shutil.which("awk"), script], input=DF_SAMPLE, capture_output=True, text=True).stdout
    assert "/boot " not in out and "/boot/efi" not in out
    assert "/bootstrap" in out and "DISK_FULL" not in out
