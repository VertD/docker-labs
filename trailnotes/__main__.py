import argparse
import json
import logging
import os
import signal
import time
from contextlib import closing
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

POSTGRES_HOST = os.getenv("POSTGRES_HOST")
INDEX = Path(__file__).with_name("index.html")
MAX_BODY_SIZE = 8 * 1024

if POSTGRES_HOST:
    import psycopg as db

    SQL_PLACEHOLDERS = "(%(id)s, %(title)s, %(details)s, %(created_at)s)"
else:
    import sqlite3 as db

    SQL_PLACEHOLDERS = "(:id, :title, :details, :created_at)"


def connect():
    if not POSTGRES_HOST:
        return db.connect(os.getenv("SQLITE_PATH", "/data/trailnotes.sqlite3"))
    return db.connect(
        host=POSTGRES_HOST,
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        connect_timeout=3,
    )


def initialize():
    for attempt in range(1, 31):
        try:
            with closing(connect()) as conn, conn:
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS notes (
                        id TEXT PRIMARY KEY,
                        title TEXT NOT NULL,
                        details TEXT NOT NULL,
                        created_at TEXT NOT NULL
                    )
                """)
            logging.info("Notes schema is ready")
            return
        except db.OperationalError:
            if not POSTGRES_HOST or attempt == 30:
                raise
            logging.info("Waiting for PostgreSQL (%s/30)", attempt)
            time.sleep(2)


def read_notes():
    with closing(connect()) as conn:
        rows = conn.execute(
            "SELECT id, title, details, created_at FROM notes ORDER BY created_at DESC, id LIMIT 100"
        )
        return [
            dict(id=note_id, title=title, details=details, created_at=created)
            for note_id, title, details, created in rows
        ]


def new_note(body):
    if not isinstance(body, dict):
        raise ValueError
    title = body.get("title")
    details = body.get("details", "")
    if not isinstance(title, str) or not isinstance(details, str):
        raise ValueError
    title, details = title.strip(), details.strip()
    if not 1 <= len(title) <= 100 or len(details) > 500:
        raise ValueError
    if b"\x00" in (title + details).encode("utf-8"):
        raise ValueError
    return {
        "id": uuid4().hex,
        "title": title,
        "details": details,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="microseconds"),
    }


class TrailNotesHandler(BaseHTTPRequestHandler):
    def respond(self, status, data, content_type="application/json"):
        if content_type == "application/json":
            data = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def storage_error(self):
        logging.exception("Storage unavailable")
        self.respond(503, {"error": "Хранилище недоступно"})

    def do_GET(self):
        path = urlsplit(self.path).path
        try:
            if path == "/":
                self.respond(200, INDEX.read_bytes(), "text/html")
            elif path == "/livez":
                self.respond(200, {"status": "alive"})
            elif path == "/readyz":
                with closing(connect()) as conn:
                    conn.execute("SELECT 1 FROM notes LIMIT 1")
                storage = "PostgreSQL" if POSTGRES_HOST else "SQLite"
                self.respond(200, {"status": "ready", "storage": storage})
            elif path == "/api/notes":
                self.respond(200, read_notes())
            else:
                self.respond(404, {"error": "Страница не найдена"})
        except db.Error:
            self.storage_error()

    def do_POST(self):
        if urlsplit(self.path).path != "/api/notes":
            return self.respond(404, {"error": "Страница не найдена"})
        if self.headers.get_content_type() != "application/json":
            return self.respond(415, {"error": "Ожидается application/json"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= MAX_BODY_SIZE:
                raise ValueError
            note = new_note(json.loads(self.rfile.read(length)))
        except ValueError:
            return self.respond(400, {"error": "Укажите название (1–100 символов) и описание (до 500 символов)"})

        try:
            with closing(connect()) as conn, conn:
                conn.execute(
                    f"INSERT INTO notes (id, title, details, created_at) VALUES {SQL_PLACEHOLDERS}",
                    note,
                )
        except db.Error:
            return self.storage_error()
        self.respond(201, note)


def stop(_signum, _frame):
    raise SystemExit(0)


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="TrailNotes")
    parser.add_argument("command", nargs="?", choices=("serve", "init"), default="serve")
    command = parser.parse_args().command
    if command == "init" or not POSTGRES_HOST:
        initialize()
    if command == "serve":
        signal.signal(signal.SIGTERM, stop)
        with ThreadingHTTPServer(("0.0.0.0", 8080), TrailNotesHandler) as server:
            logging.info("TrailNotes is listening on port 8080")
            server.serve_forever()


if __name__ == "__main__":
    main()
