import json
import os
import re
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.i18n import LANGUAGES, t
from app import validation
from app.checks.base import CheckResult

SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS servers(
    id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, host TEXT NOT NULL, port INTEGER NOT NULL,
    ssh_user TEXT NOT NULL, key_path TEXT, tags TEXT NOT NULL DEFAULT '[]', created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS server_checks(
    server_id INTEGER NOT NULL REFERENCES servers(id) ON DELETE CASCADE, check_id TEXT NOT NULL,
    enabled INTEGER NOT NULL, params TEXT NOT NULL DEFAULT '{}', PRIMARY KEY(server_id, check_id));
CREATE TABLE IF NOT EXISTS runs(id INTEGER PRIMARY KEY, started_at TEXT NOT NULL, finished_at TEXT);
CREATE TABLE IF NOT EXISTS results(
    id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    server_id INTEGER NOT NULL REFERENCES servers(id) ON DELETE CASCADE, check_id TEXT NOT NULL,
    status TEXT NOT NULL, summary TEXT NOT NULL, details TEXT NOT NULL, tables TEXT NOT NULL DEFAULT '[]',
    duration_ms INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""
DEFAULT_SETTINGS = {"language": "tr", "show_suggestions": True}
_HOST = re.compile(r"^[A-Za-z0-9.\-:]+$")


def default_db_path() -> Path:
    base = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "dbchecks"
    base.mkdir(parents=True, exist_ok=True)
    return base / "dbchecks.sqlite"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _clean_server(data: dict) -> dict:
    name = str(data.get("name", "")).strip()
    if not name:
        raise ValueError(t("v.server_name"))
    host = str(data.get("host", "")).strip()
    if not _HOST.match(host):
        raise ValueError(t("v.host", host=host))
    try:
        port = int(data.get("port", 22))
    except (TypeError, ValueError):
        raise ValueError(t("v.port_int"))
    if not 1 <= port <= 65535:
        raise ValueError(t("v.port_range"))
    ssh_user = validation.ident(str(data.get("ssh_user", "")).strip())
    key_path = data.get("key_path") or None
    tags = data.get("tags") or []
    if isinstance(tags, str):
        tags = tags.split(",")
    tags = [str(t).strip() for t in tags if str(t).strip()]
    return {"name": name, "host": host, "port": port, "ssh_user": ssh_user,
            "key_path": str(key_path).strip() if key_path else None, "tags": tags}


class DB:
    def __init__(self, path: Path):
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        with self._lock:
            self._conn.executescript(SCHEMA)
        self.purge_old(30)

    def _write(self, sql: str, args=()) -> sqlite3.Cursor:
        with self._lock, self._conn:
            return self._conn.execute(sql, args)

    def _read(self, sql: str, args=()) -> list[sqlite3.Row]:
        with self._lock:
            return self._conn.execute(sql, args).fetchall()

    def add_server(self, data: dict) -> int:
        s = _clean_server(data)
        try:
            cur = self._write(
                "INSERT INTO servers(name, host, port, ssh_user, key_path, tags, created_at) VALUES(?,?,?,?,?,?,?)",
                (s["name"], s["host"], s["port"], s["ssh_user"], s["key_path"], json.dumps(s["tags"]), _now()))
        except sqlite3.IntegrityError:
            raise ValueError(t("v.server_dup", name=s["name"]))
        return cur.lastrowid

    def update_server(self, server_id: int, data: dict) -> None:
        s = _clean_server(data)
        try:
            self._write("UPDATE servers SET name=?, host=?, port=?, ssh_user=?, key_path=?, tags=? WHERE id=?",
                        (s["name"], s["host"], s["port"], s["ssh_user"], s["key_path"], json.dumps(s["tags"]),
                         server_id))
        except sqlite3.IntegrityError:
            raise ValueError(t("v.server_dup", name=s["name"]))

    def delete_server(self, server_id: int) -> None:
        self._write("DELETE FROM servers WHERE id=?", (server_id,))

    def _server_dict(self, row: sqlite3.Row) -> dict:
        checks = {
            r["check_id"]: {"enabled": bool(r["enabled"]), "params": json.loads(r["params"])}
            for r in self._read("SELECT * FROM server_checks WHERE server_id=? ORDER BY check_id", (row["id"],))
        }
        return {"id": row["id"], "name": row["name"], "host": row["host"], "port": row["port"],
                "ssh_user": row["ssh_user"], "key_path": row["key_path"], "tags": json.loads(row["tags"]),
                "checks": checks}

    def get_server(self, server_id: int) -> dict | None:
        rows = self._read("SELECT * FROM servers WHERE id=?", (server_id,))
        return self._server_dict(rows[0]) if rows else None

    def list_servers(self) -> list[dict]:
        return [self._server_dict(r) for r in self._read("SELECT * FROM servers ORDER BY name")]

    def set_server_check(self, server_id: int, check_id: str, enabled: bool, params: dict) -> None:
        self._write(
            "INSERT INTO server_checks(server_id, check_id, enabled, params) VALUES(?,?,?,?) "
            "ON CONFLICT(server_id, check_id) DO UPDATE SET enabled=excluded.enabled, params=excluded.params",
            (server_id, check_id, int(enabled), json.dumps(params)))

    def create_run(self, started_at: datetime | None = None) -> int:
        started = (started_at or datetime.now(timezone.utc)).isoformat()
        return self._write("INSERT INTO runs(started_at) VALUES(?)", (started,)).lastrowid

    def finish_run(self, run_id: int) -> None:
        self._write("UPDATE runs SET finished_at=? WHERE id=?", (_now(), run_id))

    def add_result(self, run_id: int, server_id: int, check_id: str, result: CheckResult, duration_ms: int) -> None:
        d = result.to_dict()
        self._write(
            "INSERT INTO results(run_id, server_id, check_id, status, summary, details, tables, duration_ms) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (run_id, server_id, check_id, d["status"], d["summary"], d["details"], json.dumps(d["tables"]),
             duration_ms))

    def get_run(self, run_id: int) -> dict | None:
        runs = self._read("SELECT * FROM runs WHERE id=?", (run_id,))
        if not runs:
            return None
        results = [
            {"server_id": r["server_id"], "check_id": r["check_id"], "status": r["status"],
             "summary": r["summary"], "details": r["details"], "tables": json.loads(r["tables"]),
             "duration_ms": r["duration_ms"]}
            for r in self._read("SELECT * FROM results WHERE run_id=? ORDER BY id", (run_id,))
        ]
        run = runs[0]
        return {"id": run["id"], "started_at": run["started_at"], "finished_at": run["finished_at"],
                "results": results}

    def list_runs(self, limit: int = 50) -> list[dict]:
        rows = self._read(
            "SELECT r.id, r.started_at, r.finished_at, "
            "COALESCE(SUM(x.status='OK'), 0) ok, COALESCE(SUM(x.status='WARN'), 0) warn, "
            "COALESCE(SUM(x.status='FAIL'), 0) fail, COALESCE(SUM(x.status='ERROR'), 0) error "
            "FROM runs r LEFT JOIN results x ON x.run_id=r.id GROUP BY r.id ORDER BY r.id DESC LIMIT ?", (limit,))
        return [dict(r) for r in rows]

    def purge_old(self, days: int) -> None:
        cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        self._write("DELETE FROM runs WHERE started_at < ?", (cutoff,))

    def get_settings(self) -> dict:
        stored = {r["key"]: json.loads(r["value"]) for r in self._read("SELECT key, value FROM settings")}
        return {**DEFAULT_SETTINGS, **{k: v for k, v in stored.items() if k in DEFAULT_SETTINGS}}

    def set_settings(self, data: dict) -> dict:
        if "language" in data and data["language"] not in LANGUAGES:
            raise ValueError(f"language: {', '.join(LANGUAGES)}")
        for key in DEFAULT_SETTINGS:
            if key in data:
                value = bool(data[key]) if key == "show_suggestions" else data[key]
                self._write("INSERT INTO settings(key, value) VALUES(?, ?) "
                            "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, json.dumps(value)))
        return self.get_settings()

    def export_config(self) -> dict:
        servers = [{k: v for k, v in s.items() if k != "id"} for s in self.list_servers()]
        return {"version": 1, "servers": servers}

    def import_config(self, data: dict) -> int:
        if not isinstance(data, dict) or data.get("version") != 1 or not isinstance(data.get("servers"), list):
            raise ValueError(t("v.config"))
        count = 0
        for s in data["servers"]:
            existing = self._read("SELECT id FROM servers WHERE name=?", (str(s.get("name", "")).strip(),))
            if existing:
                sid = existing[0]["id"]
                self.update_server(sid, s)
            else:
                sid = self.add_server(s)
            for check_id, cfg in (s.get("checks") or {}).items():
                self.set_server_check(sid, str(check_id), bool(cfg.get("enabled")), dict(cfg.get("params") or {}))
            count += 1
        return count
