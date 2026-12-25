#!/usr/bin/env python3
"""analytics 服务骨架（零依赖）：事件采集 + 聚合统计，SQLite。
接口: POST /api/analytics/events {type,path,meta}
      GET  /api/analytics/stats   总数/按类型/按路径 Top10
      GET  /api/health
环境变量: PORT（默认 9003，0=随机） HOST DB_PATH（默认同目录 analytics.db）
"""
import json
import os
import sqlite3
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DB_PATH", os.path.join(HERE, "analytics.db"))


def connect():
    os.makedirs(os.path.dirname(os.path.abspath(DB_PATH)), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db():
    conn = connect()
    conn.execute("""CREATE TABLE IF NOT EXISTS events(
        id INTEGER PRIMARY KEY AUTOINCREMENT, type TEXT NOT NULL,
        path TEXT DEFAULT '', meta TEXT DEFAULT '{}',
        created TEXT DEFAULT '')""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_events_type ON events(type)")
    conn.commit()
    conn.close()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def send_json(self, status, obj):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlparse(self.path).path.rstrip("/") or "/"
        if path == "/api/health":
            return self.send_json(200, {"ok": True, "service": "analytics"})
        if path == "/api/analytics/stats":
            conn = connect()
            total = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
            by_type = [dict(r) for r in conn.execute(
                "SELECT type, COUNT(*) AS n FROM events "
                "GROUP BY type ORDER BY n DESC")]
            by_path = [dict(r) for r in conn.execute(
                "SELECT path, COUNT(*) AS n FROM events "
                "GROUP BY path ORDER BY n DESC LIMIT 10")]
            conn.close()
            return self.send_json(200, {"ok": True, "total": total,
                                        "byType": by_type, "byPath": by_path})
        return self.send_json(404, {"ok": False, "error": "not found"})

    def do_POST(self):
        path = urlparse(self.path).path.rstrip("/") or "/"
        if path != "/api/analytics/events":
            return self.send_json(404, {"ok": False, "error": "not found"})
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if length > 64 * 1024:
                raise ValueError("请求体过大")
            data = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(data, dict):
                raise ValueError("请求体须为 JSON 对象")
            etype = str(data.get("type", "")).strip()
            if not etype:
                raise ValueError("type 必填")
        except ValueError as e:
            return self.send_json(400, {"ok": False, "error": str(e)})
        conn = connect()
        cur = conn.execute(
            "INSERT INTO events(type,path,meta,created) VALUES (?,?,?,?)",
            (etype[:100], str(data.get("path", ""))[:500],
             json.dumps(data.get("meta", {}), ensure_ascii=False)[:4000],
             time.strftime("%Y-%m-%d %H:%M:%S")))
        conn.commit()
        conn.close()
        return self.send_json(201, {"ok": True, "id": cur.lastrowid})


def main():
    init_db()
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "9003"))
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"analytics listening on http://{host}:{server.server_address[1]}",
          flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
