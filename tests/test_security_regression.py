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

if __name__ == "__main__":
    unittest.main()
