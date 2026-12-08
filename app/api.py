import secrets
from pathlib import Path

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app import credentials, i18n, jobs, ssh_client
from app.checks.base import resolve_params
from app.db import DB
from app.i18n import MESSAGES, t
from app.job_templates import TEMPLATES
from app.registry import all_checks

PORT = 8765
ALLOWED_HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
ALLOWED_ORIGINS = {f"http://{h}" for h in ALLOWED_HOSTS}
WEB_DIR = Path(__file__).parent / "web"
SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'self'",
    "X-Content-Type-Options": "nosniff",
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer",
}


def create_app(token: str, db: DB, runner) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    i18n.set_language(db.get_settings()["language"])
    credentials.migrate_legacy([credentials.host_key(s["host"], s["port"]) for s in db.list_servers()])

    @app.middleware("http")
    async def guard(request: Request, call_next):
        origin = request.headers.get("origin")
        forbidden = (
            request.headers.get("host") not in ALLOWED_HOSTS
            or (origin is not None and origin not in ALLOWED_ORIGINS)
            or (request.url.path.startswith("/api/")
                and not secrets.compare_digest(request.headers.get("x-token", ""), token))
        )
        response = JSONResponse({"detail": "Forbidden"}, status_code=403) if forbidden else await call_next(request)
        response.headers.update(SECURITY_HEADERS)
        return response

    @app.exception_handler(ValueError)
    async def value_error(request: Request, exc: ValueError):
        return JSONResponse({"detail": str(exc)}, status_code=400)

    def server_or_404(server_id: int) -> dict:
        server = db.get_server(server_id)
        if server is None:
            raise HTTPException(404, t("api.server_404"))
        return server

    @app.get("/")
    async def index():
        return FileResponse(WEB_DIR / "index.html")

    app.mount("/static", StaticFiles(directory=WEB_DIR, check_dir=False), name="static")

    @app.get("/api/checks")
    async def list_checks():
        return [
            {"id": c.id, "title": c.title, "kind": "job" if cid.startswith("job:") else "builtin",
             "params_schema": {k: {**v, "label": t(v["label"]) if v["label"] in MESSAGES else v["label"]}
                               for k, v in c.params_schema.items()}}
            for cid, c in all_checks().items()
        ]

    @app.get("/api/servers")
    async def list_servers():
        return db.list_servers()

    @app.post("/api/servers")
    async def add_server(data: dict = Body(...)):
        return {"id": db.add_server(data)}

    @app.put("/api/servers/{server_id}")
    async def update_server(server_id: int, data: dict = Body(...)):
        server_or_404(server_id)
        db.update_server(server_id, data)
        return {"ok": True}

    @app.delete("/api/servers/{server_id}")
    async def delete_server(server_id: int):
        db.delete_server(server_id)
        return {"ok": True}

    @app.put("/api/servers/{server_id}/checks/{check_id}")
    async def set_check(server_id: int, check_id: str, data: dict = Body(...)):
        server_or_404(server_id)
        check = all_checks().get(check_id)
        if check is None:
            raise HTTPException(404, t("api.check_404"))
        params = resolve_params(check, data.get("params") or {})
        db.set_server_check(server_id, check_id, bool(data.get("enabled")), params)
        return {"ok": True}

    @app.post("/api/servers/{server_id}/test")
    async def test_server(server_id: int):
        server = server_or_404(server_id)
        try:
            async with runner.connect(server) as ssh:
                out, err, code = await ssh.run("echo ok")
        except ssh_client.UnknownHostKey as e:
            return {"ok": False, "unknown_host_key": True, "fingerprint": e.fingerprint}
        except ssh_client.PasswordNotAllowed as e:
            summary, hint = ssh_client.explain_error(e)
            return {"ok": False, "password_not_allowed": True, "error": summary, "hint": hint}
        except Exception as e:
            summary, hint = ssh_client.explain_error(e)
            return {"ok": False, "error": summary, "hint": hint}
        if code != 0 or out.strip() != "ok":
            return {"ok": False, "error": err.strip() or t("api.unexpected")}
        return {"ok": True}

    @app.post("/api/servers/{server_id}/trust")
    async def trust_server(server_id: int, data: dict = Body(...)):
        server = server_or_404(server_id)
        try:
            await ssh_client.trust_host(server["host"], server["port"], str(data.get("fingerprint", "")))
        except ValueError as e:
            raise HTTPException(409, str(e))
        return {"ok": True}

    @app.post("/api/runs")
    async def start_run(data: dict = Body(...)):
        targets = data.get("targets") or []
        if not targets:
            checks = all_checks()
            targets = [
                {"server_id": s["id"], "check_ids": [c for c, cfg in s["checks"].items()
                                                     if cfg.get("enabled") and (c in checks or c.startswith("job:"))]}
                for s in db.list_servers()
            ]
        targets = [{"server_id": int(t["server_id"]), "check_ids": [str(c) for c in t["check_ids"]]}
                   for t in targets if t.get("check_ids")]
        return {"run_id": runner.start(targets)}

    @app.get("/api/runs")
    async def list_runs():
        return db.list_runs()

    @app.get("/api/runs/{run_id}")
    async def get_run(run_id: int):
        run = db.get_run(run_id)
        if run is None:
            raise HTTPException(404, t("api.run_404"))
        return run

    @app.get("/api/credentials")
    async def credentials_status():
        return credentials.status()

    @app.put("/api/credentials")
    async def credentials_set(data: dict = Body(...)):
        hosts = [credentials.host_key(s["host"], s["port"]) for s in db.list_servers()]
        credentials.set_password(data.get("password"), hosts)
        return credentials.status()

    @app.delete("/api/credentials")
    async def credentials_clear():
        credentials.clear_password()
        return credentials.status()

    @app.post("/api/servers/{server_id}/allow-password")
    async def allow_password(server_id: int, data: dict = Body(...)):
        server = server_or_404(server_id)
        credentials.allow_host(data.get("password"), server["host"], server["port"])
        return {"ok": True}

    @app.get("/api/jobs")
    async def list_jobs():
        try:
            loaded, error = jobs.load_jobs(), None
        except ValueError as e:
            loaded, error = [], str(e)
        ids = {j.id for j in loaded}
        return {
            "path": str(jobs.JOBS_FILE),
            "error": error,
            "jobs": [jobs.JobCheck(j).to_dict() for j in loaded],
            "templates": [{**jobs.JobCheck(jobs._parse_job(tpl)).to_dict(), "added": tpl["id"] in ids}
                          for tpl in TEMPLATES],
        }

    @app.post("/api/jobs/templates/{template_id}")
    async def add_job_template(template_id: str):
        try:
            job = jobs.add_template(template_id)
        except KeyError:
            raise HTTPException(404, t("api.template_404"))
        return jobs.JobCheck(job).to_dict()

    @app.get("/api/settings")
    async def get_settings():
        return db.get_settings()

    @app.put("/api/settings")
    async def set_settings(data: dict = Body(...)):
        settings = db.set_settings(data)
        i18n.set_language(settings["language"])
        return settings

    @app.get("/api/config/export")
    async def export_config():
        return db.export_config()

    @app.post("/api/config/import")
    async def import_config(data: dict = Body(...)):
        return {"count": db.import_config(data)}

    return app
