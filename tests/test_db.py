from datetime import datetime, timedelta, timezone

import pytest

from app.checks.base import CheckResult, Table
from app.db import DB

SRV = {"name": "db-01", "host": "10.0.0.11", "port": 22, "ssh_user": "postgres",
       "key_path": None, "tags": ["prod", "pg"]}


@pytest.fixture
def db(tmp_path):
    return DB(tmp_path / "t.sqlite")


def test_server_crud_roundtrip(db):
    sid = db.add_server(SRV)
    got = db.get_server(sid)
    assert {k: got[k] for k in SRV} == SRV and got["checks"] == {}
    db.update_server(sid, {**SRV, "host": "10.0.0.12"})
    assert db.get_server(sid)["host"] == "10.0.0.12"
    db.delete_server(sid)
    assert db.get_server(sid) is None


def test_duplicate_name_rejected(db):
    db.add_server(SRV)
    with pytest.raises(ValueError):
        db.add_server(SRV)


@pytest.mark.parametrize("bad", [{"host": "10.0.0.1; id"}, {"port": 0}, {"name": ""}, {"ssh_user": "a b"}])
def test_invalid_server_rejected(db, bad):
    with pytest.raises(ValueError):
        db.add_server({**SRV, **bad})


def test_set_check_and_list(db):
    sid = db.add_server(SRV)
    db.set_server_check(sid, "dump", True, {"pattern": "db_{YYYYMMDD}.sql.gz"})
    assert db.list_servers()[0]["checks"]["dump"] == {"enabled": True, "params": {"pattern": "db_{YYYYMMDD}.sql.gz"}}


def test_run_results_roundtrip_with_tables(db):
    sid = db.add_server(SRV)
    rid = db.create_run()
    db.add_result(rid, sid, "replication", CheckResult("OK", "s", "d", [Table("T", ["a"], [["1"]])]), 12)
    db.finish_run(rid)
    run = db.get_run(rid)
    assert run["finished_at"] is not None
    assert run["results"][0]["tables"][0]["columns"] == ["a"]
    assert run["results"][0]["status"] == "OK" and run["results"][0]["duration_ms"] == 12
    assert db.list_runs()[0]["id"] == rid


def test_delete_server_removes_results(db):
    sid = db.add_server(SRV)
    rid = db.create_run()
    db.add_result(rid, sid, "dump", CheckResult("OK", "s"), 1)
    db.delete_server(sid)
    assert db.get_run(rid)["results"] == []


def test_purge_old_runs(db):
    old = db.create_run(started_at=datetime.now(timezone.utc) - timedelta(days=31))
    new = db.create_run(started_at=datetime.now(timezone.utc) - timedelta(days=1))
    db.purge_old(30)
    assert db.get_run(old) is None and db.get_run(new) is not None


def test_export_import_roundtrip(db, tmp_path):
    sid = db.add_server(SRV)
    db.set_server_check(sid, "dump", True, {"directory": "/backup/dump"})
    data = db.export_config()
    other = DB(tmp_path / "o.sqlite")
    assert other.import_config(data) == 1
    strip = lambda rows: [{k: v for k, v in r.items() if k != "id"} for r in rows]
    assert strip(other.list_servers()) == strip(db.list_servers())
    assert other.import_config(data) == 1
    assert len(other.list_servers()) == 1


def test_settings_defaults_and_set(db):
    assert db.get_settings() == {"language": "tr", "show_suggestions": True}
    db.set_settings({"language": "en", "show_suggestions": False})
    assert db.get_settings() == {"language": "en", "show_suggestions": False}


def test_settings_reject_bad_language(db):
    with pytest.raises(ValueError):
        db.set_settings({"language": "de"})
