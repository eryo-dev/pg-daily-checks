# pg-daily-checks

[Türkçe](README.tr.md)

A small local web app that SSHes into your PostgreSQL servers, runs the daily DBA checks for you and shows the results on one screen.

| Built-in check | What it does |
|---|---|
| Replication | `pg_stat_replication` (client_addr, reply_time, state) and all columns of `pg_stat_archiver` |
| Cron logs | Reads `crontab -l`, finds jobs that redirect output to a log file, checks that the log was written at the expected time (from the cron schedule) and scans it for error keywords |
| Dump | Checks that today's dump file exists, e.g. `/backup/dump/db_20261021.sql.gz` |
| pgBackRest | `pgbackrest info`: a backup of the expected type (default `full`) finished within N hours; scans `pgbackrest.log` for errors |

On top of these you can define your own **jobs** (any shell command plus OK/WARN/FAIL rules) in `jobs.json`, or add one of the ready-made suggestions with one click.

Results are shown as ✅ ⚠️ ❌ ⛔ per server and check. Click a server to see every result in sections, including tables and raw output. Every connection error comes with a short "what it means / what to do" explanation. The UI is available in English and Turkish.

## Requirements

- Python 3.11+ (tested on 3.13, Windows 11)
- SSH access to the servers (password or key). No admin rights needed on your machine and nothing is installed on the servers.

## Install

```bash
python -m venv .venv
# Windows
.venv\Scripts\pip install -r requirements.txt
# macOS / Linux
.venv/bin/pip install -r requirements.txt
```

## Run

```bash
.venv\Scripts\python run.py        # Windows
.venv/bin/python run.py            # macOS / Linux
```

The browser opens `http://127.0.0.1:8765/?t=<token>` automatically. The token is per session; a new one is created every time the app starts.

## Usage

1. **Servers** tab → enter the SSH password once at the top (shared by all servers) and click **Save**. If you use SSH keys instead, leave the password empty and fill in **SSH key path** per server.
2. **Add server** → name, host, port, SSH user, tags (e.g. `prod, db1`).
3. Enable the checks and jobs you want on that server, adjust parameters, **Save**.
4. **Test connection**. If the server is not in your `known_hosts`, its fingerprint is shown; verify it and click **Trust and add**.
5. **Dashboard** → **Run all** (or select rows/cells with the checkbox / Ctrl+click and **Run selected**). Click a server to see all its results.

Use the tag filter to show only some servers. **Export / Import** saves and restores your server list as JSON (passwords are never included).

## Jobs (your own commands)

Jobs live in `jobs.json` next to `run.py` (or the path in the `DBCHECKS_JOBS` environment variable). The file is ignored by git. Copy `jobs.example.json` to start:

```json
{
  "jobs": [
    {
      "id": "nightly_backup_log",
      "name": {"en": "Nightly backup log", "tr": "Gece backup logu"},
      "description": "FAIL if the log contains an error keyword or lacks 'completed'.",
      "command": "tail -n 200 /var/log/backup.log",
      "timeout": 30,
      "fail_if": ["ERROR", "FATAL"],
      "warn_if": [],
      "ok_if": ["completed"]
    }
  ]
}
```

| Field | Meaning |
|---|---|
| `id` | Letters, digits, `_`, `-`; unique |
| `name`, `description` | Text, or `{"en": ..., "tr": ...}` |
| `command` | Runs as the SSH user. `{YYYYMMDD}`, `{YYYY}`, `{MM}`, `{DD}` are replaced with the **server's** date |
| `timeout` | Seconds, 1–600 (default 30) |
| `fail_if` / `warn_if` | If any line of the output matches → FAIL / WARN |
| `ok_if` | If set and **not** found in the output → FAIL |

Rules are case-insensitive substrings; prefix with `re:` for a regular expression (`"re:\\S"` = "any output"). A non-zero exit code is always FAIL. Precedence: exit code → `fail_if` → `ok_if` → `warn_if` → OK.

After editing the file, click **Reload** on the **Jobs** tab, then enable the job on the servers you want in the **Servers** tab.

**Suggestions:** the Jobs tab lists ready-made jobs (disk usage, `pg_isready`, failed systemd units, long-running queries, today's dump, inactive replication slots). **Add** copies one into `jobs.json`. You can hide the suggestions on the server edit screen with the checkbox on the Jobs tab.

## Security

- Listens on `127.0.0.1` only.
- Every request needs the per-session token; `Host` and `Origin` are checked (protects against other websites, CSRF and DNS rebinding).
- **Commands cannot be created from the UI.** Built-in checks use fixed command templates with validated, shell-quoted parameters. Jobs come only from `jobs.json`, which you edit yourself; the UI can only copy the fixed built-in suggestions into it.
- The shared SSH password is stored in the OS credential store (Windows Credential Manager / macOS Keychain / Secret Service) via `keyring`, under the name `dbchecks`. It is never written to the database, logs or exports, and the API never returns it.
- The password is **only sent to approved `host:port` pairs**: the servers that exist when you save it, plus any server you approve later by typing the password again (prompted by **Test connection**). Someone who obtains the session token therefore cannot add their own server and have the password sent there.
- Still, treat the session token like a credential: whoever has it can run the defined checks and jobs on your servers. It lives only in the browser tab's session storage and in the URL printed at startup.
- If a password is saved, servers without an SSH key path use the password only (agent/default keys are not tried for them).
- `known_hosts` verification is mandatory. A changed host key is refused (possible MITM) and must be fixed manually.
- No database password is used; `psql` on the server uses its own authentication (peer / `.pgpass`).
- Data (servers, results) is stored in `%LOCALAPPDATA%\dbchecks\dbchecks.sqlite` (or `~/dbchecks/` on other systems). Results older than 30 days are deleted.

## Development

```bash
.venv\Scripts\python -m pytest
```

Tests never touch the real credential store or your `jobs.json`.

## License

[MIT](LICENSE)
