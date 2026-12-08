import asyncio
import time
import traceback

from app import ssh_client
from app.checks.base import CheckResult, resolve_params
from app.checks.remote import server_now
from app.db import DB
from app.i18n import t
from app.registry import all_checks


class Runner:
    def __init__(self, db: DB, connect=ssh_client.connect, registry=None):
        self.db = db
        self.connect = connect
        self.registry = registry
        self.tasks: dict[int, asyncio.Task] = {}

    def start(self, targets: list[dict]) -> int:
        run_id = self.db.create_run()
        self.tasks[run_id] = asyncio.create_task(self.execute(run_id, targets))
        self.tasks[run_id].add_done_callback(lambda _: self.tasks.pop(run_id, None))
        return run_id

    async def execute(self, run_id: int, targets: list[dict]) -> None:
        try:
            registry = self.registry if self.registry is not None else all_checks()
            await asyncio.gather(*(self._run_server(run_id, tgt, registry) for tgt in targets))
        finally:
            self.db.finish_run(run_id)

    async def _run_server(self, run_id: int, target: dict, registry: dict) -> None:
        server = self.db.get_server(target["server_id"])
        if server is None:
            return
        check_ids = list(target["check_ids"])
        started = time.perf_counter()
        try:
            async with self.connect(server) as ssh:
                now = await server_now(ssh)
                for check_id in check_ids:
                    await self._run_check(run_id, server, check_id, ssh, now, registry)
                    check_ids = check_ids[1:]
        except Exception as e:
            ms = int((time.perf_counter() - started) * 1000)
            summary, hint = ssh_client.explain_error(e)
            for check_id in check_ids:
                self.db.add_result(run_id, server["id"], check_id, CheckResult("ERROR", summary, hint), ms)

    async def _run_check(self, run_id, server, check_id, ssh, now, registry) -> None:
        started = time.perf_counter()
        check = registry.get(check_id)
        if check is None:
            result = CheckResult("ERROR", t("job.no_longer") if check_id.startswith("job:") else t("run.unknown_check"))
        else:
            try:
                params = resolve_params(check, server["checks"].get(check_id, {}).get("params", {}))
            except ValueError as e:
                result = CheckResult("ERROR", t("run.bad_params", e=e))
            else:
                try:
                    result = await check.run(ssh, params, now)
                except Exception as e:
                    summary, hint = ssh_client.explain_error(e)
                    result = CheckResult("ERROR", t("run.check_error", e=summary),
                                         (hint + "\n\n" if hint else "") + traceback.format_exc())
        self.db.add_result(run_id, server["id"], check_id, result, int((time.perf_counter() - started) * 1000))
