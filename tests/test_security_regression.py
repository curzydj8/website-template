"""2026-12-29 Day1 安全回归: 会话生命周期四路径一致性 (隔离副本+临时库+mock IdP)。
覆盖: OAuth 回调查 status / user_row 纵深防御 / 管理员 upsert 吊销旧会话 / 草稿直读权限。"""
import json, os, shutil, sqlite3, subprocess, sys, tempfile, time, unittest
import urllib.request, urllib.error

SRC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = "http://127.0.0.1:18898"

def req(method, path, body=None, cookie="", csrf=None):
    r = urllib.request.Request(B + path, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json",
                 **({"Cookie": cookie} if cookie else {}),
                 **({"X-CSRF-Token": csrf} if csrf else {})})
    try:
        with urllib.request.urlopen(r, timeout=5) as resp:
            return resp.status, resp.read().decode(), resp.headers.get("Set-Cookie", "")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(), (e.headers.get("Set-Cookie", "") if e.headers else "")

class TestSessionLifecycle20261229(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = tempfile.mkdtemp(prefix="wt-sec-")
        shutil.copytree(SRC, cls.work, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("__pycache__", "data", "uploads",
                                                      "backups", "dist", ".git", "templates"))
        with open(os.path.join(cls.work, "app/oauth.py"), "a") as f:
            f.write("""
# --- test harness mock (isolated copy only) ---
def get_provider(name, env=None): return {"name": name}
def verify_state(a, b): return True
def exchange_code(prov, code, code_verifier=""): return {"access_token": "mock"}
def fetch_userinfo(prov, access): return {"subject": "banned-subject-1", "login": "banneduser"}
""")
        for slug in ("auth-roles", "blog-tech", "blog-personal"):  # 真实模板目录 (slug 校验)
            os.makedirs(os.path.join(cls.work, "templates", slug), exist_ok=True)
        os.makedirs(os.path.join(cls.work, "data"), exist_ok=True)
        os.makedirs(os.path.join(cls.work, "uploads"), exist_ok=True)
        env = dict(os.environ, SITE_DB=os.path.join(cls.work, "data/site.db"),
                   PORT="18898", ADMIN_PASSWORD="AdminPass123")
        cls.proc = subprocess.Popen([sys.executable, "server.py"], cwd=cls.work, env=env,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(50):
            try:
                if req("GET", "/api/me")[0] == 200: break
            except Exception: time.sleep(0.2)
        s, _, sc = req("POST", "/api/login", {"name": "admin", "password": "AdminPass123"})
        assert s == 200, s
        admin = sc.split(";")[0]
        _, body, _ = req("GET", "/api/csrf", cookie=admin)
        cls.csrf = json.loads(body)["csrf"]; cls.admin_c = admin + "; csrf=" + cls.csrf

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate(); shutil.rmtree(cls.work, ignore_errors=True)

    def write(self, path, body, cookie=None):
        return req("POST", path, body, cookie or self.admin_c, self.csrf)

    def test_admin_upsert_revokes_old_session(self):
        self.assertEqual(self.write("/api/users",
            {"name": "victim", "password": "VictimPass123", "role": "editor"})[0], 200)
        s, _, sc = req("POST", "/api/login", {"name": "victim", "password": "VictimPass123"})
        self.assertEqual(s, 200); victim = sc.split(";")[0]
        self.assertIn('"victim"', req("GET", "/api/me", cookie=victim)[1])
        s, body, _ = self.write("/api/users",
            {"name": "victim", "password": "NewPass456", "role": "user"})
        self.assertEqual(s, 200)
        self.assertGreaterEqual(json.loads(body)["revokedSessions"], 1)
        s, body, _ = req("GET", "/api/me", cookie=victim)
        self.assertNotIn('"victim"', body)  # 旧会话已吊销, 回到 guest

    def test_draft_post_not_publicly_readable(self):
        s, body, _ = self.write("/api/posts",
            {"title": "draft-secret", "body": "DRAFT-BODY-XYZ", "status": "draft"})
        pid = json.loads(body)["id"]
        s, body, _ = req("GET", f"/api/posts/{pid}")
        self.assertIn(s, (401, 403)); self.assertNotIn("DRAFT-BODY-XYZ", body)
        s, body, _ = req("GET", f"/api/posts/{pid}", cookie=self.admin_c)
        self.assertEqual(s, 200); self.assertIn("DRAFT-BODY-XYZ", body)

    def test_oauth_callback_rejects_banned_and_user_row_defense(self):
        db = sqlite3.connect(os.path.join(self.work, "data/site.db"))
        db.execute("insert or ignore into users(name,salt,hash,role,status) "
                   "values('banneduser','00','00','editor','banned')")
        db.execute("create table if not exists oauth_identities(provider text, subject text, "
                   "user text, email text, created_at text, unique(provider,subject))")
        db.execute("insert or replace into oauth_identities values"
                   "('github','banned-subject-1','banneduser','',datetime('now'))")
        # 纵深防御: 预置残留 session, user_row 应不认
        db.execute("insert or replace into sessions values('stalegoodtoken123','banneduser',"
                   "strftime('%s','now')+86400)")
        db.commit(); db.close()
        s, body, _ = req("GET", "/api/me", cookie="session=stalegoodtoken123")
        self.assertNotIn('"banneduser"', body)
        class NoRedir(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *a, **k): return None
        opener = urllib.request.build_opener(NoRedir)
        try:
            resp = opener.open(B + "/auth/github/callback?code=x&state=y", timeout=5)
            code, sc = resp.status, resp.headers.get("Set-Cookie", "")
        except urllib.error.HTTPError as e:
            code, sc = e.code, (e.headers.get("Set-Cookie", "") if e.headers else "")
        self.assertEqual(code, 403)
        self.assertNotIn("session=", sc)

    # ---- 2026-12-30 Day2 竞态回归 ----
    def make_user(self, name, role="user"):
        self.assertEqual(self.write("/api/users",
            {"name": name, "password": "UserPass123", "role": role})[0], 200)
        s, _, sc = req("POST", "/api/login", {"name": name, "password": "UserPass123"})
        self.assertEqual(s, 200)
        sess = sc.split(";")[0]
        _, body, _ = req("GET", "/api/csrf", cookie=sess)
        csrf = json.loads(body)["csrf"]
        return sess + "; csrf=" + csrf, csrf

    def points_of(self, name):
        db = sqlite3.connect(os.path.join(self.work, "data/site.db"))
        v = db.execute("select coalesce(points,0) from users where name=?", (name,)).fetchone()[0]
        db.close(); return v

    def burst(self, n, fn):
        import threading
        from concurrent.futures import ThreadPoolExecutor
        bar = threading.Barrier(n)
        def run(i):
            bar.wait(timeout=10); return fn(i)
        with ThreadPoolExecutor(max_workers=n) as ex:
            return list(ex.map(run, range(n)))

    def test_fake_slug_no_points(self):
        ck, cf = self.make_user("fakeuser")
        for i in range(20):
            s, _, _ = req("POST", "/api/ratings", {"slug": f"nonexistent-{i}", "score": 5}, ck, cf)
            self.assertEqual(s, 400)
            s, _, _ = req("POST", "/api/favorites", {"slug": f"nonexistent-{i}"}, ck, cf)
            self.assertEqual(s, 400)
        self.assertEqual(self.points_of("fakeuser"), 0)

    def test_concurrent_rating_awards_once(self):
        ck, cf = self.make_user("raceuser")
        res = self.burst(16, lambda i: req("POST", "/api/ratings",
                                           {"slug": "auth-roles", "score": 5}, ck, cf)[0])
        self.assertTrue(all(s == 200 for s in res), res)
        self.assertEqual(self.points_of("raceuser"), 5)

    def test_concurrent_favorite_no_disconnect(self):
        ck, cf = self.make_user("favrace")
        res = self.burst(16, lambda i: req("POST", "/api/favorites",
                                           {"slug": "blog-tech"}, ck, cf)[0])
        self.assertTrue(all(s == 200 for s in res), res)  # 无连接断开/500
        db = sqlite3.connect(os.path.join(self.work, "data/site.db"))
        n = db.execute("select count(*) from favorites where user='favrace'").fetchone()[0]
        db.close()
        # toggle 语义: 积分与收藏态一致 (收藏=+2, 未收藏=0)
        self.assertEqual(self.points_of("favrace"), 2 if n else 0)

    def test_concurrent_review_awards_once(self):
        ack, acf = self.make_user("author1", "member")
        s, body, _ = req("POST", "/api/submissions",
                         {"title": "t", "slug": "author1-tpl"}, ack, acf)
        self.assertEqual(s, 200); sid = json.loads(body)["id"]
        res = self.burst(16, lambda i: req("POST", f"/api/submissions/{sid}/review",
                                           {"approve": True}, self.admin_c, self.csrf)[0])
        self.assertEqual(res.count(200), 1, res)
        self.assertEqual(self.points_of("author1"), 50)

if __name__ == "__main__":
    unittest.main()

class TestDay3Protocol20261231(unittest.TestCase):
    # 复用上一类的服务 (同端口, 类按字母序? unittest 按定义序) — 独立起服务更稳
    @classmethod
    def setUpClass(cls):
        import socket as _s
        cls.sock_mod = _s
        # 若上一类服务已停, 本类自起
        cls.work = tempfile.mkdtemp(prefix="wt-day3-")
        shutil.copytree(SRC, cls.work, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("__pycache__","data","uploads","backups","dist",".git","templates"))
        for slug in ("auth-roles","blog-tech"):
            os.makedirs(os.path.join(cls.work,"templates",slug), exist_ok=True)
        os.makedirs(os.path.join(cls.work,"data"), exist_ok=True)
        os.makedirs(os.path.join(cls.work,"uploads"), exist_ok=True)
        env = dict(os.environ, SITE_DB=os.path.join(cls.work,"data/site.db"), PORT="18897", ADMIN_PASSWORD="AdminPass123")
        cls.proc = subprocess.Popen([sys.executable,"server.py"], cwd=cls.work, env=env,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(50):
            try:
                r=urllib.request.Request("http://127.0.0.1:18897/api/me")
                with urllib.request.urlopen(r, timeout=5) as resp:
                    if resp.status==200: break
            except Exception: time.sleep(0.2)
        # login admin
        r=urllib.request.Request("http://127.0.0.1:18897/api/login", method="POST",
            data=json.dumps({"name":"admin","password":"AdminPass123"}).encode(),
            headers={"Content-Type":"application/json"})
        with urllib.request.urlopen(r, timeout=5) as resp:
            cls.admin = resp.headers.get("Set-Cookie","").split(";")[0]
    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate(); shutil.rmtree(cls.work, ignore_errors=True)
    def raw(self, payload):
        s=self.sock_mod.create_connection(("127.0.0.1",18897), timeout=5)
        s.sendall(payload); s.settimeout(5); data=b""
        try:
            while b"\r\n\r\n" not in data or len(data)<200:
                chunk=s.recv(4096)
                if not chunk: break
                data+=chunk
                if b"\r\n\r\n" in data and len(data)>150: break
        except Exception: pass
        s.close(); return data.decode("utf-8","ignore")
    def me(self, cookie):
        r=urllib.request.Request("http://127.0.0.1:18897/api/me", headers={"Cookie":cookie})
        with urllib.request.urlopen(r, timeout=5) as resp: return resp.read().decode()
    def test_cookie_shadow_rejected(self):
        tok=self.admin.split("=",1)[1]
        self.assertIn('"admin"', self.me(self.admin))
        self.assertNotIn('"admin"', self.me(f"xsession={tok}"))
        self.assertNotIn('"admin"', self.me(f"foo=session={tok}"))
        self.assertIn('"admin"', self.me(f"xsession=deadbeef; session={tok}"))
    def test_bad_content_length(self):
        for payload in [b"POST /api/login HTTP/1.1\r\nHost: x\r\nContent-Length: 2\r\nContent-Length: 2\r\n\r\n{}",
                        b"POST /api/login HTTP/1.1\r\nHost: x\r\nContent-Length: -1\r\n\r\n",
                        b"POST /api/login HTTP/1.1\r\nHost: x\r\nContent-Length: abc\r\n\r\n",
                        b"POST /api/login HTTP/1.1\r\nHost: x\r\nContent-Length: +2\r\n\r\n{}",
                        b"POST /api/login HTTP/1.1\r\nHost: x\r\nContent-Length: 2\r\nTransfer-Encoding: chunked\r\n\r\n{}"]:
            self.assertIn(" 400", self.raw(payload).split("\r\n")[0], payload)
        big=b"POST /api/login HTTP/1.1\r\nHost: x\r\nContent-Length: 99999999\r\n\r\n"
        self.assertIn(" 413", self.raw(big).split("\r\n")[0])

    def post_raw(self, path, raw, cookie=None):
        h={"Content-Type":"application/json"}
        if cookie: h["Cookie"]=cookie
        r=urllib.request.Request("http://127.0.0.1:18897"+path, method="POST", data=raw, headers=h)
        try:
            with urllib.request.urlopen(r, timeout=5) as resp: return resp.status
        except urllib.error.HTTPError as e: return e.code
    def test_day4_body_guards(self):
        deep=('{"a":'*200+'1'+'}'*200).encode()
        self.assertEqual(self.post_raw("/api/login", deep), 400)
        self.assertEqual(self.post_raw("/api/login", b"[1,2]"), 400)
        self.assertEqual(self.post_raw("/api/login", b'{"name":NaN}'), 400)
        edges=json.dumps({"edges":[{"src":f"n{i}","dst":f"n{i+1}"} for i in range(6000)]}).encode()
        self.assertEqual(self.post_raw("/api/deps/check", edges), 400)
