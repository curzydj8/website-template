"""samples/common.py — 三套全栈样板共享的小框架（纯 Python 标准库，零第三方依赖）。

企业官网 / 内容社区 / 作品资源库三套样板共用这一份，避免三份复制粘贴：

- sqlite 连接、建表、种子数据辅助（seed_if_empty）
- JSON / HTML / 文件下载响应，统一安全响应头
- pbkdf2 密码哈希与校验
- session cookie 登录（服务端 sessions 表，HttpOnly + SameSite=Lax）
- 极简路由分发（/api/posts/{id} 形式路径参数）
- 内存限速器、字段校验辅助
- 注册 / 登录 / 登出 / 当前用户四个通用接口处理函数

用法见各样板 server.py 与 samples/README.md。
"""
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import sys
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

SESSION_COOKIE = 'sample_session'
SESSION_TTL = 7 * 24 * 3600          # session 有效期 7 天
PBKDF2_ITERATIONS = 200_000
MAX_BODY_BYTES = 64 * 1024           # 请求体上限，防大包打爆内存

# 前端共用的 HTML 转义函数（各样板页面用 __ESC_JS__ 占位替换注入）
ESC_JS = (
    "function esc(s){return String(s==null?'':s).replace(/[&<>\"']/g,"
    "function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',\"'\":'&#39;'}[c];});}"
)


class ApiError(Exception):
    """业务错误：带 HTTP 状态码，路由层统一转成 JSON 错误响应。"""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


# ---------------------------------------------------------------- 数据库

def connect(db_path):
    """打开 sqlite 连接（自动建父目录、开 WAL 与外键）。每请求一条连接。"""
    parent = os.path.dirname(os.path.abspath(db_path))
    os.makedirs(parent, exist_ok=True)
    conn = sqlite3.connect(db_path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA journal_mode=WAL')
    conn.execute('PRAGMA foreign_keys=ON')
    conn.execute('PRAGMA busy_timeout=5000')
    return conn


def init_db(db_path, schema_sql):
    """执行建表语句（全部 IF NOT EXISTS，可重复运行）。"""
    conn = connect(db_path)
    try:
        conn.executescript(schema_sql)
        conn.commit()
    finally:
        conn.close()


def seed_if_empty(conn, table, columns, rows):
    """表为空时批量插入种子行，返回插入条数；已有数据则不动（重启不重复种）。"""
    count = conn.execute('SELECT COUNT(*) FROM %s' % table).fetchone()[0]
    if count:
        return 0
    placeholders = ','.join('?' * len(columns))
    conn.executemany(
        'INSERT INTO %s(%s) VALUES(%s)' % (table, ','.join(columns), placeholders), rows)
    conn.commit()
    return len(rows)


def rows_to_dicts(rows):
    return [dict(r) for r in rows]


def sample_db_path(server_file):
    """样板数据库路径：优先环境变量 SAMPLE_DB，默认样板目录下 data.db（运行时生成）。"""
    return os.environ.get('SAMPLE_DB') or os.path.join(
        os.path.dirname(os.path.abspath(server_file)), 'data.db')


def now_ts():
    return int(time.time())


def now_iso():
    return time.strftime('%Y-%m-%d %H:%M:%S', time.localtime())


# ---------------------------------------------------------------- 密码与用户

def hash_password(password, iterations=PBKDF2_ITERATIONS):
    """pbkdf2-hmac-sha256 + 随机盐，存成 pbkdf2$迭代次数$盐hex$哈希hex。"""
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, iterations)
    return 'pbkdf2$%d$%s$%s' % (iterations, salt.hex(), digest.hex())


def verify_password(password, stored):
    try:
        algo, iterations, salt_hex, hash_hex = stored.split('$')
        if algo != 'pbkdf2':
            return False
        digest = hashlib.pbkdf2_hmac(
            'sha256', password.encode('utf-8'), bytes.fromhex(salt_hex), int(iterations))
        return hmac.compare_digest(digest.hex(), hash_hex)
    except (ValueError, AttributeError):
        return False


# 用户不存在时也跑一次校验，抹平响应时间差（防用户名枚举的时序侧信道）
_DUMMY_HASH = hash_password('dummy-password-for-timing')

USERS_SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  username TEXT UNIQUE NOT NULL,
  password_hash TEXT NOT NULL,
  role TEXT NOT NULL DEFAULT 'user',
  created_at TEXT NOT NULL
);
"""

SESSIONS_SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions(
  token TEXT PRIMARY KEY,
  user_id INTEGER NOT NULL DEFAULT 0,
  role TEXT NOT NULL DEFAULT 'user',
  created_at INTEGER NOT NULL
);
"""

USERNAME_RE = re.compile(r'^[\w\u4e00-\u9fff]{3,20}$')


def validate_credentials(username, password):
    if not isinstance(username, str) or not USERNAME_RE.match(username.strip()):
        raise ApiError(400, '用户名须为 3-20 位字母、数字、下划线或中文')
    if not isinstance(password, str) or len(password) < 6 or len(password) > 128:
        raise ApiError(400, '密码须为 6-128 位')


def create_user(conn, username, password, role='user'):
    """注册用户，返回用户 dict；用户名冲突抛 ApiError(409)。"""
    validate_credentials(username, password)
    username = username.strip()
    exists = conn.execute('SELECT id FROM users WHERE username=?', (username,)).fetchone()
    if exists:
        raise ApiError(409, '用户名已存在')
    cur = conn.execute(
        'INSERT INTO users(username, password_hash, role, created_at) VALUES(?,?,?,?)',
        (username, hash_password(password), role, now_iso()))
    conn.commit()
    return {'id': cur.lastrowid, 'username': username, 'role': role}


def authenticate(conn, username, password):
    """校验用户名密码，成功返回用户 dict，失败返回 None。"""
    if not isinstance(username, str) or not isinstance(password, str):
        return None
    row = conn.execute(
        'SELECT id, username, password_hash, role FROM users WHERE username=?',
        (username.strip(),)).fetchone()
    stored = row['password_hash'] if row else _DUMMY_HASH
    if row and verify_password(password, stored):
        return {'id': row['id'], 'username': row['username'], 'role': row['role']}
    verify_password(password, stored)  # 用户不存在时也消耗同样时间
    return None


def ensure_admin_user(conn):
    """确保存在 admin 账号（社区/资源库用）。密码取环境变量 ADMIN_PASSWORD，
    默认 admin123 —— 仅供本地演示，上线前必须改，见各样板 README。"""
    row = conn.execute("SELECT id FROM users WHERE username='admin'").fetchone()
    if row:
        return row['id']
    user = create_user(conn, 'admin', admin_password(), role='admin')
    return user['id']


def ensure_demo_user(conn, username='demo', password='demo1234'):
    """确保存在演示账号，返回其 id。"""
    row = conn.execute('SELECT id FROM users WHERE username=?', (username,)).fetchone()
    if row:
        return row['id']
    return create_user(conn, username, password)['id']


def admin_password():
    return os.environ.get('ADMIN_PASSWORD', 'admin123')


def check_admin_password(candidate):
    """企业官网的单密码管理员登录校验（常数时间比较）。"""
    if not isinstance(candidate, str):
        return False
    return hmac.compare_digest(candidate, admin_password())


def public_user(user):
    if not user:
        return None
    return {'id': user['id'], 'username': user['username'], 'role': user['role']}


# ---------------------------------------------------------------- Session

def create_session(conn, user_id, role):
    token = secrets.token_urlsafe(32)
    conn.execute(
        'INSERT INTO sessions(token, user_id, role, created_at) VALUES(?,?,?,?)',
        (token, user_id, role, now_ts()))
    conn.commit()
    return token


def get_session(conn, token):
    if not token:
        return None
    row = conn.execute('SELECT * FROM sessions WHERE token=?', (token,)).fetchone()
    if not row:
        return None
    if now_ts() - row['created_at'] > SESSION_TTL:
        conn.execute('DELETE FROM sessions WHERE token=?', (token,))
        conn.commit()
        return None
    return dict(row)


def delete_session(conn, token):
    if token:
        conn.execute('DELETE FROM sessions WHERE token=?', (token,))
        conn.commit()


def session_cookie_header(token):
    parts = ['%s=%s' % (SESSION_COOKIE, token), 'Path=/', 'HttpOnly',
             'SameSite=Lax', 'Max-Age=%d' % SESSION_TTL]
    if os.environ.get('COOKIE_SECURE') == '1':   # HTTPS 部署时打开
        parts.append('Secure')
    return '; '.join(parts)


def clear_cookie_header():
    parts = ['%s=' % SESSION_COOKIE, 'Path=/', 'HttpOnly', 'SameSite=Lax', 'Max-Age=0']
    if os.environ.get('COOKIE_SECURE') == '1':
        parts.append('Secure')
    return '; '.join(parts)


def parse_cookies(header):
    cookies = {}
    for part in (header or '').split(';'):
        if '=' in part:
            name, value = part.strip().split('=', 1)
            cookies[name] = value
    return cookies


def current_user(conn, handler):
    """从 session cookie 解析当前用户；未登录返回 None。
    user_id=0 是企业官网的单密码管理员（无 users 表行）。"""
    session = get_session(conn, handler.cookie_token())
    if not session:
        return None
    if session['user_id'] == 0:
        return {'id': 0, 'username': 'admin', 'role': session['role']}
    row = conn.execute('SELECT id, username, role FROM users WHERE id=?',
                       (session['user_id'],)).fetchone()
    return dict(row) if row else None


# ---------------------------------------------------------------- 限速与校验

class RateLimiter:
    """内存滑动窗口限速器：allow() 记录一次尝试，超限返回 False。
    单进程样板够用；多进程部署需换 Redis 等共享存储。"""

    def __init__(self):
        self._hits = {}
        self._lock = threading.Lock()

    def allow(self, key, limit, window_seconds):
        now = time.time()
        with self._lock:
            hits = [t for t in self._hits.get(key, []) if now - t < window_seconds]
            if len(hits) >= limit:
                self._hits[key] = hits
                return False
            hits.append(now)
            self._hits[key] = hits
            return True


def clean_str(value, field, min_len=1, max_len=200, required=True):
    """取字符串字段并校验长度，返回 strip 后的值。"""
    if value is None:
        value = ''
    if not isinstance(value, str):
        raise ApiError(400, '%s 必须是文本' % field)
    value = value.strip()
    if required and len(value) < min_len:
        raise ApiError(400, '%s 至少 %d 个字符' % (field, min_len))
    if len(value) > max_len:
        raise ApiError(400, '%s 最多 %d 个字符' % (field, max_len))
    return value


EMAIL_RE = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')
PHONE_RE = re.compile(r'^[0-9+\-\s()]{7,20}$')


def valid_email(value):
    return bool(EMAIL_RE.match(value or ''))


def valid_phone(value):
    return bool(PHONE_RE.match(value or ''))


def like_pattern(keyword):
    """把搜索词转成 LIKE 模式并转义通配符，配合 ESCAPE '\\' 使用。"""
    escaped = keyword.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
    return '%' + escaped + '%'


# ---------------------------------------------------------------- 路由

class Router:
    """极简路由：pattern 形如 /api/posts/{id}，处理函数签名 fn(handler)，
    路径参数在 handler.params，查询参数在 handler.query。"""

    def __init__(self):
        self.routes = []

    def add(self, method, pattern, fn):
        regex = re.sub(r'\{(\w+)\}', r'(?P<\1>[^/]+)', pattern)
        self.routes.append((method, re.compile('^' + regex + '$'), fn))
        return fn

    def get(self, pattern, fn):
        return self.add('GET', pattern, fn)

    def post(self, pattern, fn):
        return self.add('POST', pattern, fn)

    def patch(self, pattern, fn):
        return self.add('PATCH', pattern, fn)

    def delete(self, pattern, fn):
        return self.add('DELETE', pattern, fn)

    def dispatch(self, handler):
        allowed = []
        for method, regex, fn in self.routes:
            match = regex.match(handler.path_only)
            if match:
                if method == handler.command:
                    handler.params = match.groupdict()
                    fn(handler)
                    return
                allowed.append(method)
        if allowed:
            raise ApiError(405, '方法不允许')
        raise ApiError(404, '接口不存在')


# ---------------------------------------------------------------- HTTP 处理基类

SECURITY_HEADERS = {
    'X-Content-Type-Options': 'nosniff',
    'X-Frame-Options': 'DENY',
    'Referrer-Policy': 'no-referrer',
    # 页面脚本/样式全部内联且无外部资源，CSP 按此收紧
    'Content-Security-Policy': (
        "default-src 'self'; script-src 'self' 'unsafe-inline'; "
        "style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
        "base-uri 'none'; form-action 'self'"),
    'Cache-Control': 'no-store',
}


class BaseHandler(BaseHTTPRequestHandler):
    """样板处理基类：子类设置 router 与 db_path 两个类属性即可。"""

    router = None
    db_path = None
    server_version = 'SampleServer/1.0'
    sys_version = ''

    # -- 入口分发
    def do_GET(self):
        self._dispatch()

    def do_POST(self):
        self._dispatch()

    def do_PATCH(self):
        self._dispatch()

    def do_PUT(self):
        self._dispatch()

    def do_DELETE(self):
        self._dispatch()

    def _dispatch(self):
        parsed = urlparse(self.path)
        self.path_only = parsed.path.rstrip('/') or '/'
        self.query = {k: v[0] for k, v in parse_qs(parsed.query).items()}
        self.params = {}
        self._body = None
        self._user = False    # False=未解析，None=未登录
        self.conn = connect(self.db_path)
        try:
            self.router.dispatch(self)
        except ApiError as exc:
            self.send_json({'error': exc.message}, exc.status)
        except BrokenPipeError:
            pass
        except Exception:
            traceback.print_exc()
            try:
                self.send_json({'error': '服务器内部错误'}, 500)
            except Exception:
                pass
        finally:
            self.conn.close()

    # -- 请求辅助
    @property
    def client_ip(self):
        return self.client_address[0] if self.client_address else 'unknown'

    def json_body(self):
        if self._body is None:
            length = int(self.headers.get('Content-Length') or 0)
            if length > MAX_BODY_BYTES:
                raise ApiError(413, '请求体过大')
            raw = self.rfile.read(length) if length else b'{}'
            try:
                data = json.loads(raw.decode('utf-8') or '{}')
            except (ValueError, UnicodeDecodeError):
                raise ApiError(400, '请求体不是合法 JSON')
            if not isinstance(data, dict):
                raise ApiError(400, '请求体必须是 JSON 对象')
            self._body = data
        return self._body

    def int_param(self, name='id'):
        try:
            return int(self.params[name])
        except (KeyError, ValueError):
            raise ApiError(404, '资源不存在')

    def cookie_token(self):
        return parse_cookies(self.headers.get('Cookie', '')).get(SESSION_COOKIE)

    # -- 登录态
    def user(self):
        if self._user is False:
            self._user = current_user(self.conn, self)
        return self._user

    def require_user(self):
        user = self.user()
        if not user:
            raise ApiError(401, '请先登录')
        return user

    def require_admin(self):
        user = self.user()
        if not user:
            raise ApiError(401, '请先登录')
        if user['role'] != 'admin':
            raise ApiError(403, '需要管理员权限')
        return user

    def login_headers(self, user_id, role):
        token = create_session(self.conn, user_id, role)
        return {'Set-Cookie': session_cookie_header(token)}

    # -- 响应
    def _send(self, body, content_type, status=200, headers=None):
        self.send_response(status)
        for name, value in SECURITY_HEADERS.items():
            self.send_header(name, value)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(body)

    def send_json(self, obj, status=200, headers=None):
        body = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self._send(body, 'application/json; charset=utf-8', status, headers)

    def send_html(self, html, status=200):
        self._send(html.encode('utf-8'), 'text/html; charset=utf-8', status)

    def send_download(self, filename, text):
        """以附件形式下载文本文件（filename 请用 ASCII，避免编码问题）。"""
        headers = {'Content-Disposition': 'attachment; filename="%s"' % filename}
        self._send(text.encode('utf-8'), 'text/plain; charset=utf-8', 200, headers)

    def log_message(self, fmt, *args):
        if os.environ.get('SAMPLE_DEBUG') == '1':
            sys.stderr.write('%s - %s\n' % (self.client_ip, fmt % args))


# ---------------------------------------------------------------- 通用账号接口
# 内容社区与作品资源库共用；企业官网用单密码管理员登录，单独实现。

def handle_register(handler):
    body = handler.json_body()
    user = create_user(handler.conn, body.get('username'), body.get('password'))
    handler.send_json({'user': public_user(user)}, 201,
                      headers=handler.login_headers(user['id'], user['role']))


def make_login_handler(limiter, limit=20, window=600):
    def handle_login(handler):
        if not limiter.allow('login:' + handler.client_ip, limit, window):
            raise ApiError(429, '登录尝试过于频繁，请稍后再试')
        body = handler.json_body()
        user = authenticate(handler.conn, body.get('username'), body.get('password'))
        if not user:
            raise ApiError(401, '用户名或密码错误')
        handler.send_json({'user': public_user(user)},
                          headers=handler.login_headers(user['id'], user['role']))
    return handle_login


def handle_logout(handler):
    delete_session(handler.conn, handler.cookie_token())
    handler.send_json({'ok': True}, headers={'Set-Cookie': clear_cookie_header()})


def handle_me(handler):
    handler.send_json({'user': public_user(handler.user())})


# ---------------------------------------------------------------- 启动

def serve(handler_cls, default_port, name):
    """按环境变量 HOST/PORT 启动服务（默认只监听本机，部署时见 README）。"""
    host = os.environ.get('HOST', '127.0.0.1')
    port = int(os.environ.get('PORT', str(default_port)))
    httpd = ThreadingHTTPServer((host, port), handler_cls)
    httpd.daemon_threads = True
    print('%s listening on http://%s:%d (db=%s)' % (name, host, port, handler_cls.db_path),
          flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
