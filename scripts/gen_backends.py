#!/usr/bin/env python3
"""scripts/gen_backends.py — 为 82 个模板各生成一套可运行后端（阶段2）。

读 templates/catalog.json，按每个模板的分类/行业生成 backends/<slug>/：
  server.py  零依赖（Python 标准库）独立后端：SQLite + REST API + 注册登录
             + 表单询盘 + 托管对应模板前端 index.html
  README.md  该套后端的启动方式、接口表、环境变量

每套后端的业务资源按行业区分（电商=products、餐厅=menu_items、
教育=courses、医疗=appointments…），种子数据来自该模板的
features/tags/brand，不是 82 份无区别复制。

用法:
    python3 scripts/gen_backends.py            # 生成全部 82 套
    python3 scripts/gen_backends.py --check    # 只校验已生成文件齐全/可编译
    python3 scripts/gen_backends.py --only shop-fashion,blog-tech
"""
import argparse
import json
import os
import py_compile
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CATALOG = os.path.join(ROOT, "templates", "catalog.json")
OUT = os.path.join(ROOT, "backends")

# slug 关键词 -> (资源表名, 资源中文名, 专属字段名, 专属字段中文名)
# 顺序即优先级：先匹配更具体的行业词。
DOMAIN_RULES = [
    (("shop", "marketplace"), ("products", "商品", "stock", "库存")),
    (("restaurant", "food-delivery", "catering"), ("menu_items", "菜品", "spicy_level", "辣度")),
    (("edu", "knowledge", "kids", "childcare"), ("courses", "课程", "lessons", "课时数")),
    (("medical", "pet-clinic", "elder"), ("appointments", "预约", "doctor", "医生/负责人")),
    (("estate",), ("listings", "房源", "area_sqm", "面积㎡")),
    (("travel-hotel", "travel-camp"), ("rooms", "房型/营位", "capacity", "可住人数")),
    (("travel",), ("tours", "线路", "days", "行程天数")),
    (("event", "exhibition"), ("events", "活动", "venue", "场地")),
    (("fitness", "sports"), ("classes", "课程/场次", "coach", "教练")),
    (("beauty", "pet-service"), ("services", "服务项目", "duration_min", "时长分钟")),
    (("jobs",), ("jobs", "职位", "city", "城市")),
    (("logistics",), ("shipments", "运单服务", "route", "线路")),
    (("auto",), ("vehicles", "车型", "mileage_km", "里程km")),
    (("community", "local-life"), ("posts", "帖子", "author", "作者")),
    (("blog", "news", "magazine", "podcast", "video", "creator"), ("articles", "文章", "author", "作者")),
    (("portfolio", "photo", "music", "game", "home-"), ("works", "作品", "year", "年份")),
    (("saas", "landing", "crypto"), ("plans", "套餐/方案", "billing", "计费周期")),
    (("admin",), ("records", "业务记录", "owner", "负责人")),
    (("docs",), ("documents", "文档", "version", "版本")),
    (("gov",), ("services", "政务服务", "department", "办理部门")),
    (("nonprofit",), ("projects", "公益项目", "goal_amount", "目标金额")),
    (("legal", "finance"), ("services", "服务项目", "advisor", "顾问")),
    (("auth", "utility"), ("notices", "公告", "level", "级别")),
    (("construction", "agriculture", "coworking", "corp", "marketing"),
     ("projects", "项目/案例", "client", "客户")),
]
DEFAULT_DOMAIN = ("items", "条目", "note", "备注")


def domain_for(slug):
    for keys, domain in DOMAIN_RULES:
        if any(k in slug for k in keys):
            return domain
    return DEFAULT_DOMAIN


def seed_rows(tpl, resource_label):
    """种子数据：用模板自身 features/tags 生成 4 条，带品牌与行业语境。"""
    feats = [f for f in tpl.get("features", [])
             if f not in ("responsive", "dark-mode", "i18n-zh-en", "seo-jsonld",
                          "wcag-focus", "print", "cookie-consent",
                          "form-honeypot", "auth-roles-7level")]
    tags = tpl.get("tags", [])
    titles = (feats + tags + [tpl["name"]])[:4]
    while len(titles) < 4:
        titles.append(f"{tpl['name']}示例{len(titles) + 1}")
    rows = []
    for i, title in enumerate(titles[:4]):
        rows.append({
            "title": title,
            "category": tpl["category"]["secondary"],
            "price": [0, 99, 299, 899][i],
            "status": "published",
            "summary": f"{tpl['brand']} · {title}（{resource_label}示例数据，可经 API 修改）",
            "extra": "",
        })
    return rows


BACKEND_TEMPLATE = r'''#!/usr/bin/env python3
"""@@BRAND@@（@@NAME@@ / @@SLUG@@）专属后端 — 由 scripts/gen_backends.py 生成。

零依赖：Python 3 标准库 + SQLite。启动: python3 server.py
环境变量: PORT（默认 8899，0=随机端口） HOST（默认 127.0.0.1）
          DB_PATH（默认同目录 data.db） ADMIN_TOKEN（写接口必填，未设则写接口 403）
接口见同目录 README.md。重新生成会覆盖本文件，手写改动请先备份。
"""
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

SLUG = "@@SLUG@@"
NAME = "@@NAME@@"
BRAND = "@@BRAND@@"
CATEGORY = "@@CATEGORY@@"
RESOURCE = "@@RESOURCE@@"          # 业务资源表/接口名，如 products
RESOURCE_LABEL = "@@RESOURCE_LABEL@@"
EXTRA_FIELD = "@@EXTRA_FIELD@@"    # 行业专属字段
EXTRA_LABEL = "@@EXTRA_LABEL@@"
SEED = @@SEED@@
HERE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DB_PATH", os.path.join(HERE, "data.db"))
ADMIN_TOKEN = os.environ.get("ADMIN_TOKEN", "")
TEMPLATE_INDEX = os.path.join(HERE, "..", "..", "templates", SLUG, "index.html")
MAX_BODY = 64 * 1024
SESSION_TTL = 7 * 24 * 3600


def connect():
    parent = os.path.dirname(os.path.abspath(DB_PATH))
    os.makedirs(parent, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    conn = connect()
    conn.executescript(f"""
    CREATE TABLE IF NOT EXISTS {RESOURCE}(
        id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,
        category TEXT DEFAULT '', price REAL DEFAULT 0,
        status TEXT DEFAULT 'published', summary TEXT DEFAULT '',
        {EXTRA_FIELD} TEXT DEFAULT '', created TEXT DEFAULT '');
    CREATE TABLE IF NOT EXISTS inquiries(
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
        contact TEXT NOT NULL, message TEXT NOT NULL,
        status TEXT DEFAULT 'new', created TEXT DEFAULT '');
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE NOT NULL,
        salt TEXT NOT NULL, hash TEXT NOT NULL,
        role TEXT DEFAULT 'user', created TEXT DEFAULT '');
    CREATE TABLE IF NOT EXISTS sessions(
        token TEXT PRIMARY KEY, user_id INTEGER NOT NULL, expires INTEGER);
    """)
    n = conn.execute(f"SELECT COUNT(*) FROM {RESOURCE}").fetchone()[0]
    if n == 0:
        now = time.strftime("%Y-%m-%d %H:%M:%S")
        conn.executemany(
            f"INSERT INTO {RESOURCE}(title,category,price,status,summary,"
            f"{EXTRA_FIELD},created) VALUES (?,?,?,?,?,?,?)",
            [(s["title"], s["category"], s["price"], s["status"],
              s["summary"], s["extra"], now) for s in SEED])
    conn.commit()
    conn.close()


def hashpw(pw, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", pw.encode(),
                                  bytes.fromhex(salt), 200_000).hex()
    return salt, digest


class Handler(BaseHTTPRequestHandler):
    server_version = "TemplateBackend/1.0"

    def log_message(self, fmt, *args):  # 安静：不刷屏
        pass

    # -- 响应辅助 -------------------------------------------------------
    def send_json(self, status, obj):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.end_headers()
        self.wfile.write(body)

    def read_json(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            raise ValueError("请求体过大（上限 64KB）")
        raw = self.rfile.read(length) if length else b"{}"
        try:
            data = json.loads(raw or b"{}")
        except ValueError:
            raise ValueError("请求体不是合法 JSON")
        if not isinstance(data, dict):
            raise ValueError("请求体须为 JSON 对象")
        return data

    def is_admin(self):
        token = self.headers.get("X-Admin-Token", "")
        return bool(ADMIN_TOKEN) and hmac.compare_digest(token, ADMIN_TOKEN)

    def require_admin(self):
        if not ADMIN_TOKEN:
            self.send_json(403, {"ok": False, "error":
                "写接口未启用：启动时设置环境变量 ADMIN_TOKEN 后，"
                "请求头带 X-Admin-Token 才能写入"})
            return False
        if not self.is_admin():
            self.send_json(401, {"ok": False, "error": "X-Admin-Token 不正确"})
            return False
        return True

    def current_user(self, conn):
        cookie = self.headers.get("Cookie", "")
        token = ""
        for part in cookie.split(";"):
            part = part.strip()
            if part.startswith("session="):
                token = part[len("session="):]
        if not token:
            auth = self.headers.get("Authorization", "")
            if auth.startswith("Bearer "):
                token = auth[7:]
        if not token:
            return None
        row = conn.execute(
            "SELECT u.id,u.name,u.role FROM sessions s JOIN users u "
            "ON u.id=s.user_id WHERE s.token=? AND s.expires>?",
            (token, int(time.time()))).fetchone()
        return dict(row) if row else None

    # -- 路由 ------------------------------------------------------------
    def do_GET(self):
        parsed = urlparse(self.path)
        path, qs = parsed.path.rstrip("/") or "/", parse_qs(parsed.query)
        try:
            if path == "/":
                return self.serve_frontend()
            if path == "/api/health":
                return self.send_json(200, {"ok": True, "slug": SLUG,
                                            "resource": RESOURCE})
            if path == "/api/info":
                return self.send_json(200, {
                    "ok": True, "slug": SLUG, "name": NAME, "brand": BRAND,
                    "category": CATEGORY, "resource": RESOURCE,
                    "resourceLabel": RESOURCE_LABEL,
                    "extraField": EXTRA_FIELD, "extraLabel": EXTRA_LABEL,
                    "endpoints": [f"/api/{RESOURCE}", "/api/items",
                                  "/api/inquiries", "/api/auth/register",
                                  "/api/auth/login", "/api/auth/me"]})
            if path in (f"/api/{RESOURCE}", "/api/items"):
                return self.list_resource(qs)
            if path.startswith(f"/api/{RESOURCE}/") or path.startswith("/api/items/"):
                return self.get_resource(path.rsplit("/", 1)[-1])
            if path == "/api/inquiries":
                if not self.require_admin():
                    return
                conn = connect()
                rows = [dict(r) for r in conn.execute(
                    "SELECT * FROM inquiries ORDER BY id DESC LIMIT 200")]
                conn.close()
                return self.send_json(200, {"ok": True, "items": rows})
            if path == "/api/auth/me":
                conn = connect()
                user = self.current_user(conn)
                conn.close()
                if not user:
                    return self.send_json(401, {"ok": False, "error": "未登录"})
                return self.send_json(200, {"ok": True, "user": user})
            return self.send_json(404, {"ok": False, "error": "not found"})
        except Exception as e:
            return self.send_json(500, {"ok": False, "error": str(e)})

    def do_POST(self):
        path = urlparse(self.path).path.rstrip("/") or "/"
        try:
            data = self.read_json()
            if path in (f"/api/{RESOURCE}", "/api/items"):
                if not self.require_admin():
                    return
                return self.create_resource(data)
            if path == "/api/inquiries":
                return self.create_inquiry(data)
            if path == "/api/auth/register":
                return self.register(data)
            if path == "/api/auth/login":
                return self.login(data)
            if path == "/api/auth/logout":
                return self.logout()
            return self.send_json(404, {"ok": False, "error": "not found"})
        except ValueError as e:
            return self.send_json(400, {"ok": False, "error": str(e)})
        except Exception as e:
            return self.send_json(500, {"ok": False, "error": str(e)})

    def do_PUT(self):
        path = urlparse(self.path).path.rstrip("/") or "/"
        try:
            if path.startswith(f"/api/{RESOURCE}/") or path.startswith("/api/items/"):
                if not self.require_admin():
                    return
                return self.update_resource(path.rsplit("/", 1)[-1],
                                            self.read_json())
            return self.send_json(404, {"ok": False, "error": "not found"})
        except ValueError as e:
            return self.send_json(400, {"ok": False, "error": str(e)})

    def do_DELETE(self):
        path = urlparse(self.path).path.rstrip("/") or "/"
        if path.startswith(f"/api/{RESOURCE}/") or path.startswith("/api/items/"):
            if not self.require_admin():
                return
            conn = connect()
            cur = conn.execute(f"DELETE FROM {RESOURCE} WHERE id=?",
                               (path.rsplit("/", 1)[-1],))
            conn.commit()
            conn.close()
            if cur.rowcount == 0:
                return self.send_json(404, {"ok": False, "error": "不存在"})
            return self.send_json(200, {"ok": True, "deleted": cur.rowcount})
        return self.send_json(404, {"ok": False, "error": "not found"})

    # -- 业务 ------------------------------------------------------------
    def serve_frontend(self):
        if os.path.isfile(TEMPLATE_INDEX):
            with open(TEMPLATE_INDEX, "rb") as f:
                body = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_json(200, {"ok": True, "slug": SLUG, "brand": BRAND,
                                 "note": "前端模板文件未找到，仅 API 可用",
                                 "api": f"/api/{RESOURCE}"})

    def list_resource(self, qs):
        q = (qs.get("q") or [""])[0]
        category = (qs.get("category") or [""])[0]
        limit = min(int((qs.get("limit") or ["50"])[0]), 200)
        offset = int((qs.get("offset") or ["0"])[0])
        where, params = ["status='published'"], []
        if q:
            where.append("(title LIKE ? OR summary LIKE ?)")
            params += [f"%{q}%", f"%{q}%"]
        if category:
            where.append("category=?")
            params.append(category)
        conn = connect()
        total = conn.execute(
            f"SELECT COUNT(*) FROM {RESOURCE} WHERE {' AND '.join(where)}",
            params).fetchone()[0]
        rows = [dict(r) for r in conn.execute(
            f"SELECT * FROM {RESOURCE} WHERE {' AND '.join(where)} "
            "ORDER BY id DESC LIMIT ? OFFSET ?",
            params + [limit, offset])]
        conn.close()
        self.send_json(200, {"ok": True, "resource": RESOURCE,
                             "total": total, "items": rows})

    def get_resource(self, rid):
        conn = connect()
        row = conn.execute(f"SELECT * FROM {RESOURCE} WHERE id=?",
                           (rid,)).fetchone()
        conn.close()
        if not row:
            return self.send_json(404, {"ok": False, "error": "不存在"})
        self.send_json(200, {"ok": True, "item": dict(row)})

    def _clean_resource(self, data, partial=False):
        fields = {}
        if "title" in data or not partial:
            title = str(data.get("title", "")).strip()
            if not title:
                raise ValueError("title 必填")
            fields["title"] = title[:200]
        for key, limit in (("category", 100), ("summary", 2000),
                           ("status", 20), (EXTRA_FIELD, 200)):
            if key in data:
                fields[key] = str(data[key])[:limit]
        if "price" in data:
            try:
                fields["price"] = float(data["price"])
            except (TypeError, ValueError):
                raise ValueError("price 须为数字")
        return fields

    def create_resource(self, data):
        fields = self._clean_resource(data)
        fields.setdefault("created", time.strftime("%Y-%m-%d %H:%M:%S"))
        cols = ",".join(fields)
        marks = ",".join("?" * len(fields))
        conn = connect()
        cur = conn.execute(
            f"INSERT INTO {RESOURCE}({cols}) VALUES ({marks})",
            list(fields.values()))
        conn.commit()
        row = conn.execute(f"SELECT * FROM {RESOURCE} WHERE id=?",
                           (cur.lastrowid,)).fetchone()
        conn.close()
        self.send_json(201, {"ok": True, "item": dict(row)})

    def update_resource(self, rid, data):
        fields = self._clean_resource(data, partial=True)
        if not fields:
            raise ValueError("没有可更新字段")
        sets = ",".join(f"{k}=?" for k in fields)
        conn = connect()
        cur = conn.execute(f"UPDATE {RESOURCE} SET {sets} WHERE id=?",
                           list(fields.values()) + [rid])
        conn.commit()
        if cur.rowcount == 0:
            conn.close()
            return self.send_json(404, {"ok": False, "error": "不存在"})
        row = conn.execute(f"SELECT * FROM {RESOURCE} WHERE id=?",
                           (rid,)).fetchone()
        conn.close()
        self.send_json(200, {"ok": True, "item": dict(row)})

    def create_inquiry(self, data):
        name = str(data.get("name", "")).strip()
        contact = str(data.get("contact", "")).strip()
        message = str(data.get("message", "")).strip()
        if not name or not contact or not message:
            raise ValueError("name/contact/message 均必填")
        if len(message) > 2000:
            raise ValueError("message 过长（上限 2000 字）")
        conn = connect()
        cur = conn.execute(
            "INSERT INTO inquiries(name,contact,message,created) "
            "VALUES (?,?,?,?)",
            (name[:100], contact[:200], message,
             time.strftime("%Y-%m-%d %H:%M:%S")))
        conn.commit()
        conn.close()
        self.send_json(201, {"ok": True, "id": cur.lastrowid,
                             "message": "已收到，我们会尽快联系"})

    def register(self, data):
        name = str(data.get("name", "")).strip()
        pw = str(data.get("password", ""))
        if len(name) < 2 or len(pw) < 8:
            raise ValueError("用户名至少 2 字，密码至少 8 位")
        salt, digest = hashpw(pw)
        conn = connect()
        try:
            cur = conn.execute(
                "INSERT INTO users(name,salt,hash,created) VALUES (?,?,?,?)",
                (name, salt, digest, time.strftime("%Y-%m-%d %H:%M:%S")))
            conn.commit()
        except sqlite3.IntegrityError:
            conn.close()
            return self.send_json(409, {"ok": False, "error": "用户名已存在"})
        user_id = cur.lastrowid
        conn.close()
        self._start_session(user_id, name)

    def login(self, data):
        name = str(data.get("name", "")).strip()
        pw = str(data.get("password", ""))
        conn = connect()
        row = conn.execute("SELECT * FROM users WHERE name=?",
                           (name,)).fetchone()
        conn.close()
        if not row:
            return self.send_json(401, {"ok": False, "error": "用户名或密码错误"})
        _, digest = hashpw(pw, row["salt"])
        if not hmac.compare_digest(digest, row["hash"]):
            return self.send_json(401, {"ok": False, "error": "用户名或密码错误"})
        self._start_session(row["id"], name)

    def _start_session(self, user_id, name):
        token = secrets.token_urlsafe(32)
        conn = connect()
        conn.execute("INSERT INTO sessions(token,user_id,expires) "
                     "VALUES (?,?,?)",
                     (token, user_id, int(time.time()) + SESSION_TTL))
        conn.commit()
        conn.close()
        body = json.dumps({"ok": True, "user": {"id": user_id, "name": name},
                           "token": token}, ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Set-Cookie",
                         f"session={token}; HttpOnly; SameSite=Lax; "
                         f"Path=/; Max-Age={SESSION_TTL}")
        self.end_headers()
        self.wfile.write(body)

    def logout(self):
        cookie = self.headers.get("Cookie", "")
        token = ""
        for part in cookie.split(";"):
            part = part.strip()
            if part.startswith("session="):
                token = part[len("session="):]
        if token:
            conn = connect()
            conn.execute("DELETE FROM sessions WHERE token=?", (token,))
            conn.commit()
            conn.close()
        self.send_json(200, {"ok": True})


def main():
    init_db()
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8899"))
    server = ThreadingHTTPServer((host, port), Handler)
    actual = server.server_address[1]
    print(f"{BRAND} backend ({SLUG}) listening on http://{host}:{actual} "
          f"resource=/api/{RESOURCE}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
'''

README_TEMPLATE = """# {brand}（{name}）专属后端

模板 `{slug}`（{category}）的可运行后端，由 `scripts/gen_backends.py` 生成。
零依赖：Python 3 标准库 + SQLite，不装任何包即可启动。

## 启动

```bash
cd backends/{slug}
ADMIN_TOKEN=请改成你自己的口令 python3 server.py   # http://127.0.0.1:8899
```

打开 `/` 即托管对应前端模板 `templates/{slug}/index.html`（同仓库内）；
把本目录单独拷走时前端文件不在，`/` 返回 API 说明 JSON，接口照常可用。

## 环境变量

| 变量 | 默认 | 说明 |
|---|---|---|
| `PORT` | 8899 | 监听端口，0=随机 |
| `HOST` | 127.0.0.1 | 监听地址，对外请走反代 |
| `DB_PATH` | 同目录 `data.db` | SQLite 文件 |
| `ADMIN_TOKEN` | 未设 | 写接口口令；未设时写接口返回 403（防裸奔） |

## 接口

| 方法 | 路径 | 说明 | 鉴权 |
|---|---|---|---|
| GET | `/api/health` | 健康检查 | 无 |
| GET | `/api/info` | 本套后端信息与接口清单 | 无 |
| GET | `/api/{resource}` | {resource_label}列表（`?q=&category=&limit=&offset=`） | 无 |
| GET | `/api/{resource}/<id>` | {resource_label}详情 | 无 |
| POST | `/api/{resource}` | 新增{resource_label} | `X-Admin-Token` |
| PUT | `/api/{resource}/<id>` | 修改{resource_label} | `X-Admin-Token` |
| DELETE | `/api/{resource}/<id>` | 删除{resource_label} | `X-Admin-Token` |
| POST | `/api/inquiries` | 提交询盘/联系表单（name/contact/message） | 无 |
| GET | `/api/inquiries` | 询盘列表 | `X-Admin-Token` |
| POST | `/api/auth/register` | 注册（name/password≥8 位） | 无 |
| POST | `/api/auth/login` | 登录，返回 token 并种 HttpOnly cookie | 无 |
| GET | `/api/auth/me` | 当前用户（cookie 或 Bearer token） | 登录 |
| POST | `/api/auth/logout` | 登出 | 登录 |

`/api/items` 是 `/api/{resource}` 的通用别名。{resource_label}字段：
`title/category/price/status/summary/{extra_field}`（{extra_label}，本行业专属字段）。
首次启动自动建表并写入 4 条种子数据（来自模板 features/tags）。

## 可选升级（不破坏零依赖默认）

- PostgreSQL / Redis / 重 ORM：见仓库 `app/pg.py`、`app/cache.py`、`app/orm.py`。
- 微服务拆分：见仓库 `microservices/`。
- 本文件由生成器产出，重新生成会覆盖 `server.py`，手写改动请先备份。
"""


def render_backend(tpl):
    resource, resource_label, extra_field, extra_label = domain_for(tpl["slug"])
    category = " / ".join(tpl["category"].values())
    code = (BACKEND_TEMPLATE
            .replace("@@SLUG@@", tpl["slug"])
            .replace("@@NAME@@", tpl["name"])
            .replace("@@BRAND@@", tpl["brand"])
            .replace("@@CATEGORY@@", category)
            .replace("@@RESOURCE_LABEL@@", resource_label)
            .replace("@@RESOURCE@@", resource)
            .replace("@@EXTRA_LABEL@@", extra_label)
            .replace("@@EXTRA_FIELD@@", extra_field)
            .replace("@@SEED@@", json.dumps(seed_rows(tpl, resource_label),
                                             ensure_ascii=False, indent=4)))
    readme = README_TEMPLATE.format(
        brand=tpl["brand"], name=tpl["name"], slug=tpl["slug"],
        category=category, resource=resource, resource_label=resource_label,
        extra_field=extra_field, extra_label=extra_label)
    return code, readme, resource


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true",
                    help="只校验已生成的 82 套齐全且 server.py 可编译")
    ap.add_argument("--only", default="", help="逗号分隔 slug，只生成这些")
    args = ap.parse_args()

    with open(CATALOG, encoding="utf-8") as f:
        templates = json.load(f)["templates"]
    if args.only:
        wanted = set(args.only.split(","))
        templates = [t for t in templates if t["slug"] in wanted]
        missing = wanted - {t["slug"] for t in templates}
        if missing:
            print(f"catalog 中不存在: {sorted(missing)}", file=sys.stderr)
            return 1

    if args.check:
        bad = []
        for tpl in templates:
            d = os.path.join(OUT, tpl["slug"])
            for fn in ("server.py", "README.md"):
                if not os.path.isfile(os.path.join(d, fn)):
                    bad.append(f"{tpl['slug']}/{fn} 缺失")
            sp = os.path.join(d, "server.py")
            if os.path.isfile(sp):
                try:
                    py_compile.compile(sp, doraise=True)
                except py_compile.PyCompileError as e:
                    bad.append(f"{tpl['slug']}/server.py 编译失败: {e}")
        if bad:
            print("\n".join(bad), file=sys.stderr)
            return 1
        print(f"OK: {len(templates)} 套后端齐全且可编译")
        return 0

    os.makedirs(OUT, exist_ok=True)
    index_rows = []
    for tpl in templates:
        code, readme, resource = render_backend(tpl)
        d = os.path.join(OUT, tpl["slug"])
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "server.py"), "w", encoding="utf-8") as f:
            f.write(code)
        with open(os.path.join(d, "README.md"), "w", encoding="utf-8") as f:
            f.write(readme)
        index_rows.append((tpl, resource))

    if not args.only:  # 全量生成时同步总索引
        lines = [
            "# 82 套模板专属后端",
            "",
            "由 `python3 scripts/gen_backends.py` 从 `templates/catalog.json` 生成。",
            "每套零依赖（Python 标准库 + SQLite），进目录设 `ADMIN_TOKEN` 即可启动，",
            "接口见各目录 README。`data.db` 为运行时文件，不入库。",
            "",
            "| 模板 | 品牌 | 分类 | 业务资源 |",
            "|---|---|---|---|",
        ]
        for tpl, resource in index_rows:
            cat = " / ".join(tpl["category"].values())
            lines.append(f"| [{tpl['slug']}]({tpl['slug']}/README.md) "
                         f"| {tpl['brand']} | {cat} | `/api/{resource}` |")
        with open(os.path.join(OUT, "README.md"), "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        with open(os.path.join(OUT, ".gitignore"), "w", encoding="utf-8") as f:
            f.write("*/data.db\n*/data.db-*\n__pycache__/\n")

    print(f"已生成 {len(index_rows)} 套后端 -> backends/<slug>/server.py + README.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
