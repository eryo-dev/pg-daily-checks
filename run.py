import secrets
import threading
import webbrowser

import uvicorn

from app.api import PORT, create_app
from app.db import DB, default_db_path
from app.runner import Runner


def main() -> None:
    token = secrets.token_urlsafe(32)
    db = DB(default_db_path())
    app = create_app(token, db, Runner(db))
    url = f"http://127.0.0.1:{PORT}/?t={token}"
    print(f"Uygulama: {url}")
    threading.Timer(1.0, webbrowser.open, args=[url]).start()
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")


if __name__ == "__main__":
    main()
