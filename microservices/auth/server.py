#!/usr/bin/env python3
"""auth 服务骨架（零依赖）：注册/登录/当前用户/登出，SQLite + pbkdf2 + session。
接口: POST /api/auth/register /api/auth/login /api/auth/logout
      GET  /api/auth/me /api/health
环境变量: PORT（默认 9001，0=随机） HOST DB_PATH（默认同目录 auth.db）
"""
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DB_PATH", os.path.join(HERE, "auth.db"))
SESSION_TTL = 7 * 24 * 3600


def connect():
    os.makedirs(os.path.dirname(os.path.abspath(DB_PATH)), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db():
    conn = connect()
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE NOT NULL,
        salt TEXT NOT NULL, hash TEXT NOT NULL,
        role TEXT DEFAULT 'user', created TEXT DEFAULT '');
    CREATE TABLE IF NOT EXISTS sessions(
        token TEXT PRIMARY KEY, user_id INTEGER NOT NULL, expires INTEGER);
    """)
    conn.commit()
    conn.close()


def hashpw(pw, salt=None):
    salt = salt or secrets.token_hex(16)
    return salt, hashlib.pbkdf2_hmac(
        "sha256", pw.encode(), bytes.fromhex(salt), 200_000).hex()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def send_json(self, status, obj, cookie=None):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(body)

    def read_json(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length > 64 * 1024:
            raise ValueError("请求体过大")
        data = json.loads(self.rfile.read(length) or b"{}")
        if not isinstance(data, dict):
            raise ValueError("请求体须为 JSON 对象")
        return data

    def token(self):
        auth = self.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            return auth[7:]
        for part in self.headers.get("Cookie", "").split(";"):
            part = part.strip()
            if part.startswith("session="):
                return part[8:]
        return ""

    def do_GET(self):
        path = urlparse(self.path).path.rstrip("/") or "/"
        if path == "/api/health":
            return self.send_json(200, {"ok": True, "service": "auth"})
        if path == "/api/auth/me":
            conn = connect()
            row = conn.execute(
                "SELECT u.id,u.name,u.role FROM sessions s JOIN users u "
                "ON u.id=s.user_id WHERE s.token=? AND s.expires>?",
                (self.token(), int(time.time()))).fetchone()
            conn.close()
            if not row:
                return self.send_json(401, {"ok": False, "error": "未登录"})
            return self.send_json(200, {"ok": True, "user": dict(row)})
        return self.send_json(404, {"ok": False, "error": "not found"})

    def do_POST(self):
        path = urlparse(self.path).path.rstrip("/") or "/"
        try:
            data = self.read_json() if path != "/api/auth/logout" else {}
            if path == "/api/auth/register":
                name = str(data.get("name", "")).strip()
                pw = str(data.get("password", ""))
                if len(name) < 2 or len(pw) < 8:
                    raise ValueError("用户名至少 2 字，密码至少 8 位")
                salt, digest = hashpw(pw)
                conn = connect()
                try:
                    cur = conn.execute(
                        "INSERT INTO users(name,salt,hash,created) "
                        "VALUES (?,?,?,?)",
                        (name, salt, digest,
                         time.strftime("%Y-%m-%d %H:%M:%S")))
                    conn.commit()
                except sqlite3.IntegrityError:
                    conn.close()
                    return self.send_json(409, {"ok": False,
                                                "error": "用户名已存在"})
                uid = cur.lastrowid
                conn.close()
                return self._session(uid, name)
            if path == "/api/auth/login":
                name = str(data.get("name", "")).strip()
                conn = connect()
                row = conn.execute("SELECT * FROM users WHERE name=?",
                                   (name,)).fetchone()
                conn.close()
                if not row:
                    return self.send_json(401, {"ok": False,
                                                "error": "用户名或密码错误"})
                _, digest = hashpw(str(data.get("password", "")), row["salt"])
                if not hmac.compare_digest(digest, row["hash"]):
                    return self.send_json(401, {"ok": False,
                                                "error": "用户名或密码错误"})
                return self._session(row["id"], name)
            if path == "/api/auth/logout":
                conn = connect()
                conn.execute("DELETE FROM sessions WHERE token=?",
                             (self.token(),))
                conn.commit()
                conn.close()
                return self.send_json(200, {"ok": True})
            return self.send_json(404, {"ok": False, "error": "not found"})
        except ValueError as e:
            return self.send_json(400, {"ok": False, "error": str(e)})

    def _session(self, uid, name):
        token = secrets.token_urlsafe(32)
        conn = connect()
        conn.execute("INSERT INTO sessions(token,user_id,expires) "
                     "VALUES (?,?,?)",
                     (token, uid, int(time.time()) + SESSION_TTL))
        conn.commit()
        conn.close()
        self.send_json(200, {"ok": True, "user": {"id": uid, "name": name},
                             "token": token},
                       cookie=f"session={token}; HttpOnly; SameSite=Lax; "
                              f"Path=/; Max-Age={SESSION_TTL}")


def main():
    init_db()
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "9001"))
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"auth listening on http://{host}:{server.server_address[1]}",
          flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
