import asyncio
import time
from contextlib import asynccontextmanager

import pytest

from app.checks.base import CheckResult
from app.db import DB
from app.runner import Runner
from tests.conftest import FakeSSH


class OkCheck:
    id = "ok"
    title = "Ok"
    params_schema = {"user": {"type": "str", "default": "postgres", "label": "U", "validate": "ident"}}

    async def run(self, ssh, params, now):
        await ssh.run("echo ok")
        return CheckResult("OK", f"{params['user']} {now.utcoffset()}")


class BoomCheck:
    id = "boom"
    title = "Boom"
    params_schema = {}

    async def run(self, ssh, params, now):
        return 1 / 0


REGISTRY = {"ok": OkCheck(), "boom": BoomCheck()}


def make_connect(fail_hosts=(), delay=0.0):
    @asynccontextmanager
    async def connect(server):
        await asyncio.sleep(delay)
        if server["host"] in fail_hosts:
            raise OSError("No route to host")
        yield FakeSSH({"date +%s%z": ("1792900800+0300\n", "", 0), "echo ok": ("ok\n", "", 0)})
    return connect


@pytest.fixture
def db(tmp_path):
    return DB(tmp_path / "t.sqlite")


def add(db, name, host):
    return db.add_server({"name": name, "host": host, "port": 22, "ssh_user": "postgres", "tags": []})


async def test_runs_all_targets_and_finishes(db):
    a, b = add(db, "a", "10.0.0.1"), add(db, "b", "10.0.0.2")
    runner = Runner(db, make_connect(), REGISTRY)
    rid = db.create_run()
    await runner.execute(rid, [{"server_id": a, "check_ids": ["ok", "ok"]}, {"server_id": b, "check_ids": ["ok"]}])
    run = db.get_run(rid)
    assert len(run["results"]) == 3 and run["finished_at"]
    assert run["results"][0]["summary"] == "postgres 3:00:00"


async def test_unreachable_server_isolated(db):
    a, b = add(db, "a", "10.0.0.1"), add(db, "b", "10.0.0.2")
    rid = db.create_run()
    await Runner(db, make_connect(fail_hosts={"10.0.0.1"}), REGISTRY).execute(
        rid, [{"server_id": a, "check_ids": ["ok", "boom"]}, {"server_id": b, "check_ids": ["ok"]}])
    by = {(r["server_id"], r["check_id"]): r for r in db.get_run(rid)["results"]}
    assert by[(a, "ok")]["status"] == "ERROR" and by[(a, "boom")]["status"] == "ERROR"
    assert by[(a, "ok")]["summary"] == "Sunucuya ulaşılamadı: No route to host"
    assert by[(b, "ok")]["status"] == "OK"


async def test_check_exception_becomes_error(db):
    a = add(db, "a", "10.0.0.1")
    rid = db.create_run()
    await Runner(db, make_connect(), REGISTRY).execute(rid, [{"server_id": a, "check_ids": ["boom", "ok"]}])
    res = db.get_run(rid)["results"]
    assert res[0]["status"] == "ERROR" and "ZeroDivisionError" in res[0]["details"]
    assert res[1]["status"] == "OK"


async def test_invalid_params_error(db):
    a = add(db, "a", "10.0.0.1")
    db.set_server_check(a, "ok", True, {"user": "x;id"})
    rid = db.create_run()
    await Runner(db, make_connect(), REGISTRY).execute(rid, [{"server_id": a, "check_ids": ["ok"]}])
    r = db.get_run(rid)["results"][0]
    assert r["status"] == "ERROR" and r["summary"].startswith("Geçersiz parametre")


async def test_unknown_check_error(db):
    a = add(db, "a", "10.0.0.1")
    rid = db.create_run()
    await Runner(db, make_connect(), REGISTRY).execute(rid, [{"server_id": a, "check_ids": ["nope"]}])
    assert db.get_run(rid)["results"][0]["summary"] == "Bilinmeyen kontrol"


async def test_servers_run_in_parallel(db):
    ids = [add(db, f"s{i}", f"10.0.0.{i}") for i in range(1, 4)]
    rid = db.create_run()
    t0 = time.perf_counter()
    await Runner(db, make_connect(delay=0.2), REGISTRY).execute(
        rid, [{"server_id": i, "check_ids": ["ok"]} for i in ids])
    assert time.perf_counter() - t0 < 0.5


async def test_start_returns_run_id_and_completes(db):
    a = add(db, "a", "10.0.0.1")
    runner = Runner(db, make_connect(), REGISTRY)
    rid = runner.start([{"server_id": a, "check_ids": ["ok"]}])
    await asyncio.wait_for(runner.tasks[rid], 2)
    assert db.get_run(rid)["finished_at"]


async def test_connection_error_includes_hint(db):
    a = add(db, "a", "10.0.0.1")
    rid = db.create_run()
    await Runner(db, make_connect(fail_hosts={"10.0.0.1"}), REGISTRY).execute(rid, [{"server_id": a, "check_ids": ["ok"]}])
    r = db.get_run(rid)["results"][0]
    assert r["details"].startswith("Ne demek:") and "VPN" in r["details"]


async def test_missing_job_reports_error(db):
    a = add(db, "a", "10.0.0.1")
    rid = db.create_run()
    await Runner(db, make_connect(), REGISTRY).execute(rid, [{"server_id": a, "check_ids": ["job:gone"]}])
    r = db.get_run(rid)["results"][0]
    assert r["status"] == "ERROR" and r["summary"].startswith("Job tanımlı değil")
