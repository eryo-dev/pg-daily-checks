from contextlib import asynccontextmanager

import pytest
from fastapi.testclient import TestClient

from app import api
from app.api import create_app
from app.db import DB
from app.ssh_client import UnknownHostKey
from tests.conftest import FakeSSH

TOKEN = "t0k3n"
H = {"X-Token": TOKEN}
SRV = {"name": "db-01", "host": "10.0.0.11", "port": 22, "ssh_user": "postgres", "key_path": None,
       "tags": ["prod"]}


class FakeRunner:
    def __init__(self, db, connect=None):
        self.db = db
        self.connect = connect
        self.started = []

    def start(self, targets):
        self.started.append(targets)
        rid = self.db.create_run()
        self.db.finish_run(rid)
        return rid


@pytest.fixture
def db(tmp_path):
    return DB(tmp_path / "t.sqlite")


def client(db, connect=None):
    runner = FakeRunner(db, connect)
    return TestClient(create_app(TOKEN, db, runner), base_url="http://127.0.0.1:8765"), runner


def test_missing_token_403(db):
    c, _ = client(db)
    assert c.get("/api/servers").status_code == 403


def test_wrong_host_403(db):
    c, _ = client(db)
    assert c.get("/api/servers", headers={**H, "Host": "evil.com"}).status_code == 403
    assert c.get("/", headers={"Host": "evil.com"}).status_code == 403


def test_wrong_origin_403(db):
    c, _ = client(db)
    assert c.get("/api/servers", headers={**H, "Origin": "http://evil.com"}).status_code == 403


def test_same_origin_allowed(db):
    c, _ = client(db)
    assert c.get("/api/servers", headers={**H, "Origin": "http://127.0.0.1:8765"}).status_code == 200


def test_server_crud(db):
    c, _ = client(db)
    sid = c.post("/api/servers", json=SRV, headers=H).json()["id"]
    assert [s["name"] for s in c.get("/api/servers", headers=H).json()] == ["db-01"]
    assert c.put(f"/api/servers/{sid}", json={**SRV, "host": "10.0.0.12"}, headers=H).status_code == 200
    assert c.get("/api/servers", headers=H).json()[0]["host"] == "10.0.0.12"
    assert c.delete(f"/api/servers/{sid}", headers=H).status_code == 200
    assert c.get("/api/servers", headers=H).json() == []


def test_invalid_server_400(db):
    c, _ = client(db)
    r = c.post("/api/servers", json={**SRV, "host": "a;b"}, headers=H)
    assert r.status_code == 400 and "Geçersiz host" in r.json()["detail"]


def test_set_check_validates_params(db):
    c, _ = client(db)
    sid = c.post("/api/servers", json=SRV, headers=H).json()["id"]
    ok = c.put(f"/api/servers/{sid}/checks/dump", json={"enabled": True, "params": {"directory": "/backup/dump"}},
               headers=H)
    assert ok.status_code == 200
    bad = c.put(f"/api/servers/{sid}/checks/dump", json={"enabled": True, "params": {"directory": "/x;id"}},
                headers=H)
    assert bad.status_code == 400
    assert c.put(f"/api/servers/{sid}/checks/nope", json={"enabled": True, "params": {}}, headers=H).status_code == 404


def test_checks_listed(db):
    c, _ = client(db)
    ids = {x["id"] for x in c.get("/api/checks", headers=H).json()}
    assert ids == {"replication", "cron_logs", "dump", "pgbackrest"}


def test_run_start_and_get(db):
    c, runner = client(db)
    sid = c.post("/api/servers", json=SRV, headers=H).json()["id"]
    c.put(f"/api/servers/{sid}/checks/dump", json={"enabled": True, "params": {}}, headers=H)
    c.put(f"/api/servers/{sid}/checks/replication", json={"enabled": False, "params": {}}, headers=H)
    rid = c.post("/api/runs", json={"targets": []}, headers=H).json()["run_id"]
    assert runner.started[0] == [{"server_id": sid, "check_ids": ["dump"]}]
    assert c.get(f"/api/runs/{rid}", headers=H).json()["id"] == rid
    assert c.get("/api/runs", headers=H).json()[0]["id"] == rid
    assert c.get("/api/runs/999", headers=H).status_code == 404


def test_test_endpoint_unknown_host(db):
    @asynccontextmanager
    async def connect(server):
        raise UnknownHostKey("SHA256:abc")
        yield

    c, _ = client(db, connect)
    sid = c.post("/api/servers", json=SRV, headers=H).json()["id"]
    assert c.post(f"/api/servers/{sid}/test", headers=H).json() == {
        "ok": False, "unknown_host_key": True, "fingerprint": "SHA256:abc"}


def test_test_endpoint_ok(db):
    @asynccontextmanager
    async def connect(server):
        yield FakeSSH({"echo ok": ("ok\n", "", 0)})

    c, _ = client(db, connect)
    sid = c.post("/api/servers", json=SRV, headers=H).json()["id"]
    assert c.post(f"/api/servers/{sid}/test", headers=H).json() == {"ok": True}


def test_trust_mismatch_409(db, monkeypatch):
    async def trust(host, port, fp):
        raise ValueError("Host key değişti, yeniden doğrulayın")
    monkeypatch.setattr(api.ssh_client, "trust_host", trust)
    c, _ = client(db)
    sid = c.post("/api/servers", json=SRV, headers=H).json()["id"]
    assert c.post(f"/api/servers/{sid}/trust", json={"fingerprint": "SHA256:x"}, headers=H).status_code == 409


def test_config_export_import(db):
    c, _ = client(db)
    c.post("/api/servers", json=SRV, headers=H)
    data = c.get("/api/config/export", headers=H).json()
    assert data["servers"][0]["name"] == "db-01"
    assert c.post("/api/config/import", json=data, headers=H).json() == {"count": 1}


def test_security_headers(db):
    c, _ = client(db)
    r = c.get("/api/checks", headers=H)
    assert r.headers["content-security-policy"] == "default-src 'self'"
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["cache-control"] == "no-store"


def test_test_endpoint_changed_host_key_has_no_trust_offer(db):
    from app.ssh_client import HostKeyChanged

    @asynccontextmanager
    async def connect(server):
        raise HostKeyChanged("SHA256:evil")
        yield

    c, _ = client(db, connect)
    sid = c.post("/api/servers", json=SRV, headers=H).json()["id"]
    r = c.post(f"/api/servers/{sid}/test", headers=H).json()
    assert r["ok"] is False and "unknown_host_key" not in r and r["error"].startswith("Host key değişti")


def test_credentials_status_set_and_clear(db, memory_keyring):
    c, _ = client(db)
    sid = c.post("/api/servers", json=SRV, headers=H).json()["id"]
    assert c.get("/api/credentials", headers=H).json() == {"password_set": False, "available": True}
    r = c.put("/api/credentials", json={"password": "s3cret"}, headers=H)
    assert r.status_code == 200 and "s3cret" not in r.text
    assert c.get("/api/credentials", headers=H).json()["password_set"] is True
    from app import credentials
    assert credentials.password_for("10.0.0.11", 22) == "s3cret"
    assert c.delete("/api/credentials", headers=H).json()["password_set"] is False
    assert memory_keyring.store == {}


def test_password_exfiltration_via_new_server_blocked(db, monkeypatch):
    from app import credentials, ssh_client
    sent = {}

    async def fake_connect(host, port, **kw):
        sent.update(kw, host=host)
        raise AssertionError("asyncssh.connect çağrılmamalıydı")
    monkeypatch.setattr(ssh_client.asyncssh, "connect", fake_connect)
    c, _ = client(db, ssh_client.connect)
    c.post("/api/servers", json=SRV, headers=H)
    c.put("/api/credentials", json={"password": "s3cret"}, headers=H)
    evil = c.post("/api/servers", json={**SRV, "name": "evil", "host": "10.6.6.6"}, headers=H).json()["id"]
    r = c.post(f"/api/servers/{evil}/test", headers=H).json()
    assert r["ok"] is False and r["password_not_allowed"] is True
    assert sent == {}
    assert c.post(f"/api/servers/{evil}/allow-password", json={"password": "guess"}, headers=H).status_code == 400
    assert credentials.password_for("10.6.6.6", 22) is None


def test_allow_password_with_correct_password(db):
    from app import credentials
    c, _ = client(db)
    c.put("/api/credentials", json={"password": "s3cret"}, headers=H)
    sid = c.post("/api/servers", json={**SRV, "host": "10.0.0.99"}, headers=H).json()["id"]
    assert credentials.password_for("10.0.0.99", 22) is None
    r = c.post(f"/api/servers/{sid}/allow-password", json={"password": "s3cret"}, headers=H)
    assert r.status_code == 200 and "s3cret" not in r.text
    assert credentials.password_for("10.0.0.99", 22) == "s3cret"


def test_credentials_require_token(db):
    c, _ = client(db)
    assert c.put("/api/credentials", json={"password": "x"}).status_code == 403


def test_credentials_empty_rejected(db):
    c, _ = client(db)
    assert c.put("/api/credentials", json={"password": ""}, headers=H).status_code == 400


def test_password_never_in_export_or_servers(db):
    c, _ = client(db)
    c.put("/api/credentials", json={"password": "s3cret"}, headers=H)
    c.post("/api/servers", json=SRV, headers=H)
    assert "s3cret" not in c.get("/api/config/export", headers=H).text
    assert "s3cret" not in c.get("/api/servers", headers=H).text


def test_test_endpoint_error_includes_hint(db):
    @asynccontextmanager
    async def connect(server):
        raise OSError("No route to host")
        yield

    c, _ = client(db, connect)
    sid = c.post("/api/servers", json=SRV, headers=H).json()["id"]
    r = c.post(f"/api/servers/{sid}/test", headers=H).json()
    assert r["ok"] is False and "VPN" in r["hint"]


def test_checks_labels_translated(db):
    c, _ = client(db)
    rep = next(x for x in c.get("/api/checks", headers=H).json() if x["id"] == "replication")
    assert rep["params_schema"]["psql_user"]["label"] == "psql kullanıcı adı"


@pytest.fixture
def jobs_file(tmp_path, monkeypatch):
    import json as _json
    from app import jobs
    p = tmp_path / "jobs.json"
    p.write_text(_json.dumps({"jobs": [{"id": "uptime", "name": "Uptime", "command": "uptime"}]}), encoding="utf-8")
    monkeypatch.setattr(jobs, "JOBS_FILE", p)
    return p


def test_jobs_listed_with_checks(db, jobs_file):
    c, _ = client(db)
    checks = {x["id"]: x for x in c.get("/api/checks", headers=H).json()}
    assert checks["job:uptime"]["kind"] == "job" and checks["replication"]["kind"] == "builtin"


def test_jobs_endpoint(db, jobs_file):
    c, _ = client(db)
    data = c.get("/api/jobs", headers=H).json()
    assert data["path"] == str(jobs_file) and data["error"] is None
    assert data["jobs"][0]["command"] == "uptime"
    assert {t["id"] for t in data["templates"]} >= {"disk_usage", "pg_isready"}
    assert all(t["added"] is False for t in data["templates"])


def test_jobs_endpoint_reports_invalid_file(db, jobs_file):
    jobs_file.write_text("{bozuk", encoding="utf-8")
    c, _ = client(db)
    data = c.get("/api/jobs", headers=H).json()
    assert data["jobs"] == [] and "jobs.json" in data["error"]
    assert {x["id"] for x in c.get("/api/checks", headers=H).json()} == {"replication", "cron_logs", "dump", "pgbackrest"}


def test_add_template(db, jobs_file):
    c, _ = client(db)
    assert c.post("/api/jobs/templates/disk_usage", headers=H).status_code == 200
    data = c.get("/api/jobs", headers=H).json()
    assert [j["id"] for j in data["jobs"]] == ["uptime", "disk_usage"]
    assert c.post("/api/jobs/templates/disk_usage", headers=H).status_code == 400
    assert c.post("/api/jobs/templates/nope", headers=H).status_code == 404


def test_no_endpoint_accepts_job_command(db, jobs_file):
    c, _ = client(db)
    for method in ("post", "put"):
        r = getattr(c, method)("/api/jobs", json={"id": "x", "name": "x", "command": "rm -rf /"}, headers=H)
        assert r.status_code == 405
    assert "rm -rf" not in jobs_file.read_text(encoding="utf-8")


def test_enable_job_on_server(db, jobs_file):
    c, _ = client(db)
    sid = c.post("/api/servers", json=SRV, headers=H).json()["id"]
    assert c.put(f"/api/servers/{sid}/checks/job:uptime", json={"enabled": True, "params": {}}, headers=H).status_code == 200
    assert c.get("/api/servers", headers=H).json()[0]["checks"]["job:uptime"]["enabled"] is True


def test_settings_change_language(db):
    from app import i18n
    c, _ = client(db)
    assert c.get("/api/settings", headers=H).json() == {"language": "tr", "show_suggestions": True}
    try:
        assert c.put("/api/settings", json={"language": "en"}, headers=H).json()["language"] == "en"
        rep = next(x for x in c.get("/api/checks", headers=H).json() if x["id"] == "cron_logs")
        assert rep["title"] == "Cron logs"
        assert c.put("/api/settings", json={"language": "xx"}, headers=H).status_code == 400
    finally:
        i18n.set_language("tr")


def test_run_all_keeps_enabled_jobs_when_jobs_file_broken(db, jobs_file):
    c, runner = client(db)
    sid = c.post("/api/servers", json=SRV, headers=H).json()["id"]
    c.put(f"/api/servers/{sid}/checks/job:uptime", json={"enabled": True, "params": {}}, headers=H)
    jobs_file.write_text("{bozuk", encoding="utf-8")
    c.post("/api/runs", json={"targets": []}, headers=H)
    assert runner.started[0] == [{"server_id": sid, "check_ids": ["job:uptime"]}]
