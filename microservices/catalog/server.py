#!/usr/bin/env python3
"""catalog 服务骨架（零依赖）：模板目录条目 CRUD + 搜索，SQLite。
首次启动若 CATALOG_JSON（默认 ../../templates/catalog.json）存在，
把 82 个模板导入为条目；否则写入 3 条示例。
接口: GET /api/catalog/items?q=&category=  GET /api/catalog/items/<id>
      POST /api/catalog/items（X-Admin-Token） GET /api/health
环境变量: PORT（默认 9002，0=随机） HOST DB_PATH ADMIN_TOKEN CATALOG_JSON
"""
import hmac
import json
import os
import sqlite3
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DB_PATH", os.path.join(HERE, "catalog.db"))
ADMIN_TOKEN = os.environ.get("ADMIN_TOKEN", "")
CATALOG_JSON = os.environ.get(
    "CATALOG_JSON", os.path.join(HERE, "..", "..", "templates", "catalog.json"))


def connect():
    os.makedirs(os.path.dirname(os.path.abspath(DB_PATH)), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db():
    conn = connect()
    conn.execute("""CREATE TABLE IF NOT EXISTS items(
        id INTEGER PRIMARY KEY AUTOINCREMENT, slug TEXT UNIQUE,
        title TEXT NOT NULL, category TEXT DEFAULT '',
        summary TEXT DEFAULT '', created TEXT DEFAULT '')""")
    n = conn.execute("SELECT COUNT(*) FROM items").fetchone()[0]
    if n == 0:
        rows = []
        if os.path.isfile(CATALOG_JSON):
            with open(CATALOG_JSON, encoding="utf-8") as f:
                for t in json.load(f).get("templates", []):
                    rows.append((t["slug"], f"{t['brand']} · {t['name']}",
                                 t["category"]["primary"],
                                 t.get("description", "")))
        if not rows:
            rows = [(f"sample-{i}", f"示例条目 {i}", "示例", "")
                    for i in range(1, 4)]
        now = time.strftime("%Y-%m-%d %H:%M:%S")
        conn.executemany(
            "INSERT OR IGNORE INTO items(slug,title,category,summary,created) "
            "VALUES (?,?,?,?,?)", [r + (now,) for r in rows])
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
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        qs = parse_qs(parsed.query)
        if path == "/api/health":
            conn = connect()
            n = conn.execute("SELECT COUNT(*) FROM items").fetchone()[0]
            conn.close()
            return self.send_json(200, {"ok": True, "service": "catalog",
                                        "items": n})
        if path == "/api/catalog/items":
            q = (qs.get("q") or [""])[0]
            category = (qs.get("category") or [""])[0]
            limit = min(int((qs.get("limit") or ["50"])[0]), 200)
            where, params = ["1=1"], []
            if q:
                where.append("(title LIKE ? OR summary LIKE ? OR slug LIKE ?)")
                params += [f"%{q}%"] * 3
            if category:
                where.append("category=?")
                params.append(category)
            conn = connect()
            total = conn.execute(
                f"SELECT COUNT(*) FROM items WHERE {' AND '.join(where)}",
                params).fetchone()[0]
            rows = [dict(r) for r in conn.execute(
                f"SELECT * FROM items WHERE {' AND '.join(where)} "
                "ORDER BY id LIMIT ?", params + [limit])]
            conn.close()
            return self.send_json(200, {"ok": True, "total": total,
                                        "items": rows})
        if path.startswith("/api/catalog/items/"):
            key = path.rsplit("/", 1)[-1]
            conn = connect()
            row = conn.execute(
                "SELECT * FROM items WHERE id=? OR slug=?",
                (key, key)).fetchone()
            conn.close()
            if not row:
                return self.send_json(404, {"ok": False, "error": "不存在"})
            return self.send_json(200, {"ok": True, "item": dict(row)})
        return self.send_json(404, {"ok": False, "error": "not found"})

    def do_POST(self):
        path = urlparse(self.path).path.rstrip("/") or "/"
        if path != "/api/catalog/items":
            return self.send_json(404, {"ok": False, "error": "not found"})
        if not ADMIN_TOKEN:
            return self.send_json(403, {"ok": False, "error":
                "写接口未启用：设置 ADMIN_TOKEN 后带 X-Admin-Token"})
        if not hmac.compare_digest(self.headers.get("X-Admin-Token", ""),
                                   ADMIN_TOKEN):
            return self.send_json(401, {"ok": False,
                                        "error": "X-Admin-Token 不正确"})
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if length > 64 * 1024:
                raise ValueError("请求体过大")
            data = json.loads(self.rfile.read(length) or b"{}")
            title = str(data.get("title", "")).strip()
            if not title:
                raise ValueError("title 必填")
        except ValueError as e:
            return self.send_json(400, {"ok": False, "error": str(e)})
        conn = connect()
        cur = conn.execute(
            "INSERT INTO items(slug,title,category,summary,created) "
            "VALUES (?,?,?,?,?)",
            (str(data.get("slug", ""))[:100] or None, title[:200],
             str(data.get("category", ""))[:100],
             str(data.get("summary", ""))[:2000],
             time.strftime("%Y-%m-%d %H:%M:%S")))
        conn.commit()
        row = conn.execute("SELECT * FROM items WHERE id=?",
                           (cur.lastrowid,)).fetchone()
        conn.close()
        return self.send_json(201, {"ok": True, "item": dict(row)})


def main():
    init_db()
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "9002"))
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"catalog listening on http://{host}:{server.server_address[1]}",
          flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
