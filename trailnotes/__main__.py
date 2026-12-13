import json
import logging
import os
import signal
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

DATABASE = os.getenv("SQLITE_PATH", "/data/trailnotes.sqlite3")
INDEX = Path(__file__).with_name("index.html")
MAX_BODY_SIZE = 8 * 1024


def initialize():
    with closing(sqlite3.connect(DATABASE)) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS notes (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                details TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)


def read_notes():
    with closing(sqlite3.connect(DATABASE)) as conn:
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
            elif path == "/api/notes":
                self.respond(200, read_notes())
            else:
                self.respond(404, {"error": "Страница не найдена"})
        except sqlite3.Error:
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
            with closing(sqlite3.connect(DATABASE)) as conn, conn:
                conn.execute(
                    "INSERT INTO notes (id, title, details, created_at) VALUES (:id, :title, :details, :created_at)",
                    note,
                )
        except sqlite3.Error:
            return self.storage_error()
        self.respond(201, note)


def stop(_signum, _frame):
    raise SystemExit(0)


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    initialize()
    signal.signal(signal.SIGTERM, stop)
    with ThreadingHTTPServer(("0.0.0.0", 8080), TrailNotesHandler) as server:
        logging.info("TrailNotes is listening on port 8080")
        server.serve_forever()


if __name__ == "__main__":
    main()
