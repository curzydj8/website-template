"""Stage 11: unittest 分层 — unit(domain) + integration(http, temp DB)."""
import os, sys, json, tempfile, threading, time, urllib.request, urllib.error
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ['SITE_DB'] = os.path.join(tempfile.mkdtemp(), 'test.db')
os.environ['PORT'] = '8897'
from app.db import seed, db, migrate
from app.domain import validate_page, prop_diff, find_cycle, resolve_tokens, impact
seed()

class Unit:
    pass
import unittest
class TestDomain(unittest.TestCase):
    def test_validate_ok_and_nested_constraint(self):
        good = {'blocks': [{'id': 'b1', 'type': 'hero', 'props': {'title': 'x', 'color': '#fff', 'fontSize': 40},
                            'children': [{'id': 'c1', 'type': 'button', 'props': {'text': 'go'}}]}]}
        self.assertEqual(validate_page(good), [])
        bad = {'blocks': [{'id': 'b1', 'type': 'button', 'props': {}, 'children': []}]}
        self.assertTrue(any('cannot be placed' in e for e in validate_page(bad)))
        dup = {'blocks': [{'id': 'b1', 'type': 'text', 'props': {}, 'children': []},
                          {'id': 'b1', 'type': 'text', 'props': {}, 'children': []}]}
        self.assertTrue(any('duplicate' in e for e in validate_page(dup)))
    def test_prop_diff_paths(self):
        d = prop_diff({'a': {'b': 1}}, {'a': {'b': 2}})
        self.assertEqual(d[0]['path'], 'a.b')
    def test_cycle(self):
        self.assertIsNotNone(find_cycle([('a', 'b', 'r'), ('b', 'a', 'r')]))
        self.assertIsNone(find_cycle([('a', 'b', 'r'), ('b', 'c', 'r')]))
    def test_tokens_three_layers(self):
        c = db(); resolved, errors = resolve_tokens(c); c.close()
        self.assertEqual(errors, {})
        self.assertEqual(resolved['button.bg'], '#2563eb')  # component->semantic->primitive
    def test_impact_transitive(self):
        c = db(); r = impact(c, 'token:color.blue.600'); c.close()
        self.assertIn('home', r['affectedPages'])
    def test_migrations_idempotent(self):
        c = db(); self.assertEqual(migrate(c), [1, 2, 3, 4, 5, 6, 7]); self.assertEqual(migrate(c), [1, 2, 3, 4, 5, 6, 7]); c.close()

BASE = 'http://127.0.0.1:8897'
def req(method, path, body=None, cookie='', csrf=None):
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(BASE + path, data=data, method=method,
        headers={'Content-Type': 'application/json', 'Cookie': cookie, **({'X-CSRF-Token': csrf} if csrf else {})})
    try:
        with urllib.request.urlopen(r) as resp:
            return resp.status, json.loads(resp.read() or b'{}'), resp.headers
    except urllib.error.HTTPError as e:
        raw = e.read()
        try: return e.code, json.loads(raw or b'{}'), e.headers
        except Exception: return e.code, {'raw': raw.decode('utf-8', 'ignore')}, e.headers

def login_as(name, pw):
    code, b, h = req('POST', '/api/login', {'name': name, 'password': pw})
    assert code == 200, (name, b)
    cookie = h.get('Set-Cookie').split(';')[0]
    _, b, _ = req('GET', '/api/csrf', cookie=cookie)
    return cookie + '; csrf=' + b['csrf'], b['csrf']

def upsert_user(admin_cookie, admin_csrf, name, pw, role):
    code, b, _ = req('POST', '/api/users', {'name': name, 'password': pw, 'role': role}, admin_cookie, admin_csrf)
    assert code == 200, (name, b)

class TestHTTP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import server
        from http.server import ThreadingHTTPServer
        cls.srv = ThreadingHTTPServer(('127.0.0.1', 8897), server.H)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start(); time.sleep(0.3)
        code, b, h = req('POST', '/api/login', {'name': 'admin', 'password': 'admin123'})
        assert b.get('mustChangePassword') is True, '默认 admin 首次登录必须强制改密'
        cls.cookie = h.get('Set-Cookie').split(';')[0]
        _, b, h = req('GET', '/api/csrf', cookie=cls.cookie)
        cls.csrf = b['csrf']; cls.cookie += '; csrf=' + cls.csrf
        # 未改密不能进后台: 先改密, 之后 admin cookie 才可用于写操作
        code, b, _ = req('POST', '/api/password', {'oldPassword': 'admin123', 'password': 'admin-pass-2026'}, cls.cookie, cls.csrf)
        assert code == 200 and b['mustChangePassword'] is False, b
    @classmethod
    def tearDownClass(cls): cls.srv.shutdown()
    def test_health_selfcheck(self):
        self.assertEqual(req('GET', '/api/health')[1]['migrations'], [1, 2, 3, 4, 5, 6, 7])
        self.assertTrue(req('GET', '/api/selfcheck')[1]['ok'])
    def test_security_headers_and_privacy(self):
        _, _, h = req('GET', '/api/health')
        self.assertIn("default-src 'self'", h.get('Content-Security-Policy'))
        self.assertEqual(h.get('X-Content-Type-Options'), 'nosniff')
        self.assertEqual(h.get('X-Frame-Options'), 'DENY')
        import urllib.request as u
        html = u.urlopen(BASE + '/privacy').read().decode()
        self.assertIn('隐私说明', html)
    def test_csrf_required(self):
        code, _, _ = req('PUT', '/api/settings', {}, cookie=self.cookie)  # no csrf header
        self.assertEqual(code, 403)
    def test_optimistic_lock_conflict(self):
        _, s, _ = req('GET', '/api/settings')
        code, b, _ = req('PUT', '/api/settings', {**s, '_version': s['_version'] + 99}, self.cookie, self.csrf)
        self.assertEqual(code, 409)
        code, b, _ = req('PUT', '/api/settings', {**s, 'logoText': 'LockTest'}, self.cookie, self.csrf)
        self.assertEqual(code, 200); self.assertIn('logoText', b['changedPaths'])
    def test_page_schema_reject_and_draft(self):
        code, b, _ = req('PUT', '/api/pages/home', {'blocks': [{'id': 'x', 'type': 'nope', 'props': {}}]}, self.cookie, self.csrf)
        self.assertEqual(code, 400)
        _, pg, _ = req('GET', '/api/pages/home')
        code, _, _ = req('PUT', '/api/pages/home/draft', pg, self.cookie, self.csrf); self.assertEqual(code, 200)
        code, b, _ = req('GET', '/api/pages/home/draft', cookie=self.cookie); self.assertIsNotNone(b['draft'])
    def test_rbac_viewer_forbidden(self):
        req('POST', '/api/users', {'name': 'v1', 'password': 'viewer123', 'role': 'viewer'}, self.cookie, self.csrf)
        _, _, h = req('POST', '/api/login', {'name': 'v1', 'password': 'viewer123'})
        vc = h.get('Set-Cookie').split(';')[0]
        _, b, _ = req('GET', '/api/csrf', cookie=vc); vc += '; csrf=' + b['csrf']
        code, _, _ = req('PUT', '/api/settings', {}, vc, b['csrf'])
        self.assertEqual(code, 403)
    def test_post_lifecycle_and_token_cycle_guard(self):
        _, b, _ = req('POST', '/api/posts', {'title': '草稿文', 'body': 'x', 'status': 'draft'}, self.cookie, self.csrf)
        pid = b['id']
        titles = [p['title'] for p in req('GET', '/api/posts')[1]]
        self.assertNotIn('草稿文', titles)
        req('POST', f'/api/posts/{pid}/transition', {'status': 'published'}, self.cookie, self.csrf)
        self.assertIn('草稿文', [p['title'] for p in req('GET', '/api/posts')[1]])
        code, _, _ = req('PUT', '/api/tokens/color.blue.600', {'value': '{button.bg}'}, self.cookie, self.csrf)
        self.assertEqual(code, 400)  # cycle rejected, rolled back
    def test_build_export_backup_audit(self):
        _, s, _ = req('GET', '/api/settings')
        req('PUT', '/api/settings', s, self.cookie, self.csrf)  # A config
        req('POST', '/api/posts', {'title': '变更B', 'body': 'x'}, self.cookie, self.csrf)  # B page/content
        code, b, _ = req('POST', '/api/components/button/build', {}, self.cookie, self.csrf)
        self.assertEqual(code, 200); self.assertTrue(b['hash'])
        code, b, _ = req('POST', '/api/export', {}, self.cookie, self.csrf)
        self.assertEqual(code, 200)
        for f in ['index.html', 'sitemap.xml', 'robots.txt', '404.html', 'release-manifest.json']:
            self.assertIn(f, b['files'])
        code, b, _ = req('POST', '/api/backup', {}, self.cookie, self.csrf)
        self.assertEqual(code, 200); self.assertGreater(b['size'], 0)
        audit = req('GET', '/api/audit', cookie=self.cookie)[1]
        self.assertTrue(any(a['action'] == 'export' for a in audit))
        changes = req('GET', '/api/changes', cookie=self.cookie)[1]
        self.assertTrue({'A', 'B', 'C', 'D'} <= {c_['kind'] for c_ in changes})

    def test_user_tiers_registration_and_upgrade(self):
        # guest matrix + register weak password rejected, strong ok
        roles = req('GET', '/api/roles')[1]
        self.assertEqual(roles['levels']['super_admin'], 6)
        self.assertIn('submission.create', roles['permissions']['member'])
        self.assertNotIn('user.manage', roles['permissions']['editor'])
        code, _, _ = req('POST', '/api/register', {'name': 'tieruser', 'password': 'weak'})
        self.assertEqual(code, 400)
        code, b, h = req('POST', '/api/register', {'name': 'tieruser', 'email': 't@example.com', 'password': 'pass1234'})
        self.assertEqual((code, b['role']), (200, 'user'))
        uc = h.get('Set-Cookie').split(';')[0]
        _, b, _ = req('GET', '/api/csrf', cookie=uc); uc += '; csrf=' + b['csrf']; ucsrf = b['csrf']
        me = req('GET', '/api/me', cookie=uc)[1]
        self.assertEqual((me['role'], me['level']), ('user', 1))
        # user cannot submit (member+) nor manage users
        self.assertEqual(req('POST', '/api/submissions', {'title': 'x', 'slug': 'x-tpl'}, uc, ucsrf)[0], 403)
        self.assertEqual(req('GET', '/api/users', cookie=uc)[0], 403)
        # favorite+rating points, duplicate register 409
        self.assertTrue(req('POST', '/api/favorites', {'slug': 'auth-roles'}, uc, ucsrf)[1]['favorited'])
        self.assertEqual(req('POST', '/api/ratings', {'slug': 'auth-roles', 'score': 5}, uc, ucsrf)[1]['points'], 7)
        self.assertEqual(req('POST', '/api/register', {'name': 'tieruser', 'password': 'pass1234'})[0], 409)
        # admin(super) promotes to member, submission approved -> contributor
        req('POST', '/api/users', {'name': 'tieruser', 'password': 'pass1234', 'role': 'member'}, self.cookie, self.csrf)
        _, _, h = req('POST', '/api/login', {'name': 'tieruser', 'password': 'pass1234'})
        uc = h.get('Set-Cookie').split(';')[0]
        _, b, _ = req('GET', '/api/csrf', cookie=uc); uc += '; csrf=' + b['csrf']; ucsrf = b['csrf']
        code, b, _ = req('POST', '/api/submissions', {'title': '我的模板', 'slug': 'my-tpl'}, uc, ucsrf)
        self.assertEqual(code, 200)
        code, b, _ = req('POST', f"/api/submissions/{b['id']}/review", {'approve': True}, self.cookie, self.csrf)
        self.assertEqual(b['authorPromoted'], 'contributor')
        self.assertEqual(req('GET', '/api/me', cookie=uc)[1]['role'], 'contributor')
        # cannot grant super_admin as plain admin; cannot demote last super / self
        req('POST', '/api/users', {'name': 'plainadmin', 'password': 'admin1234', 'role': 'admin'}, self.cookie, self.csrf)
        _, _, h = req('POST', '/api/login', {'name': 'plainadmin', 'password': 'admin1234'})
        ac = h.get('Set-Cookie').split(';')[0]
        _, b, _ = req('GET', '/api/csrf', cookie=ac); ac += '; csrf=' + b['csrf']
        self.assertEqual(req('POST', '/api/users', {'name': 'evil', 'password': 'pass1234', 'role': 'super_admin'}, ac, b['csrf'])[0], 403)
        # suspend blocks login
        req('POST', '/api/users/tieruser/status', {'status': 'suspended'}, self.cookie, self.csrf)
        self.assertEqual(req('POST', '/api/login', {'name': 'tieruser', 'password': 'pass1234'})[0], 403)
        req('POST', '/api/users/tieruser/status', {'status': 'active'}, self.cookie, self.csrf)

    def test_comments_and_self_service_data(self):
        code, b, h = req('POST', '/api/register', {'name': 'commenter', 'password': 'pass1234'})
        self.assertEqual(code, 200)
        uc = h.get('Set-Cookie').split(';')[0]
        _, b, _ = req('GET', '/api/csrf', cookie=uc); uc += '; csrf=' + b['csrf']; ucsrf = b['csrf']
        self.assertEqual(req('POST', '/api/comments', {'slug': 'auth-roles', 'body': ''}, uc, ucsrf)[0], 400)
        code, b, _ = req('POST', '/api/comments', {'slug': 'auth-roles', 'body': '不错 <script>x</script>'}, uc, ucsrf)
        self.assertEqual(code, 200); cid = b['id']
        rows = req('GET', '/api/comments?slug=auth-roles')[1]
        self.assertTrue(any(r['id'] == cid for r in rows))
        # plain user cannot moderate; admin can hide and it disappears publicly
        self.assertEqual(req('POST', f'/api/comments/{cid}/moderate', {'status': 'hidden'}, uc, ucsrf)[0], 403)
        self.assertEqual(req('POST', f'/api/comments/{cid}/moderate', {'status': 'hidden'}, self.cookie, self.csrf)[0], 200)
        self.assertFalse(any(r['id'] == cid for r in req('GET', '/api/comments?slug=auth-roles')[1]))
        # export contains own comment (hidden included), no password hash
        code, data, _ = req('GET', '/api/me/export', cookie=uc)
        self.assertEqual(code, 200)
        self.assertEqual(data['profile']['name'], 'commenter')
        self.assertNotIn('hash', data['profile']); self.assertNotIn('salt', data['profile'])
        self.assertTrue(any(r['id'] == cid for r in data['comments']))
        # delete requires correct password, then login fails
        self.assertEqual(req('POST', '/api/me/delete', {'password': 'wrong123'}, uc, ucsrf)[0], 401)
        self.assertEqual(req('POST', '/api/me/delete', {'password': 'pass1234'}, uc, ucsrf)[0], 200)
        self.assertEqual(req('POST', '/api/login', {'name': 'commenter', 'password': 'pass1234'})[0], 401)


    # ---------- 安全审计修复 ----------
    def test_sec1_admin_cannot_demote_or_reset_super(self):
        upsert_user(self.cookie, self.csrf, 'secadmin', 'sec-admin-123', 'admin')
        ac, acsrf = login_as('secadmin', 'sec-admin-123')
        # 普通 admin 降级 super_admin(admin 账号) -> 403; 换角色同样 403(upsert 同时重置密码)
        self.assertEqual(req('POST', '/api/users', {'name': 'admin', 'password': 'hacked123', 'role': 'editor'}, ac, acsrf)[0], 403)
        self.assertEqual(req('POST', '/api/users', {'name': 'admin', 'password': 'hacked123', 'role': 'user'}, ac, acsrf)[0], 403)
        users = {u['name']: u for u in req('GET', '/api/users', cookie=self.cookie)[1]}
        self.assertEqual(users['admin']['role'], 'super_admin')
        # 密码未被重置: 原密码可登录, 攻击者密码不可
        self.assertEqual(req('POST', '/api/login', {'name': 'admin', 'password': 'admin-pass-2026'})[0], 200)
        self.assertEqual(req('POST', '/api/login', {'name': 'admin', 'password': 'hacked123'})[0], 401)
        # 普通 admin 管普通用户不受影响; 授予保护保留(admin 不能授予 admin/super)
        self.assertEqual(req('POST', '/api/users', {'name': 'secplain', 'password': 'pass1234', 'role': 'user'}, ac, acsrf)[0], 200)
        self.assertEqual(req('POST', '/api/users', {'name': 'secplain', 'password': 'pass1234', 'role': 'admin'}, ac, acsrf)[0], 403)
        # 另一个 super_admin 同样受保护; super 本人可降级(非最后一个, 不被最后保护误拦)
        upsert_user(self.cookie, self.csrf, 'secsuper2', 'sec-super-123', 'super_admin')
        self.assertEqual(req('POST', '/api/users', {'name': 'secsuper2', 'password': 'hacked123', 'role': 'editor'}, ac, acsrf)[0], 403)
        self.assertEqual(req('POST', '/api/users', {'name': 'secsuper2', 'password': 'sec-super-123', 'role': 'editor'}, self.cookie, self.csrf)[0], 200)

    def test_sec2_audit_endpoints_require_editor(self):
        upsert_user(self.cookie, self.csrf, 'seceditor', 'sec-editor-123', 'editor')
        upsert_user(self.cookie, self.csrf, 'secuser', 'sec-user-123', 'user')
        ec, ecsrf = login_as('seceditor', 'sec-editor-123')
        uc, _ = login_as('secuser', 'sec-user-123')
        for path in ('/api/audit', '/api/events', '/api/changes', '/api/versions', '/api/pages/home/draft', '/api/cache'):
            self.assertEqual(req('GET', path, cookie=uc)[0], 403, path)   # 普通用户无 audit.read
            self.assertEqual(req('GET', path)[0], 401, path)              # 匿名
            self.assertEqual(req('GET', path, cookie=ec)[0], 200, path)   # editor 有 audit.read
        # ?all=1 含草稿限 editor+; 普通用户/匿名不带 all 只能看已发布
        code, b, _ = req('POST', '/api/posts', {'title': 'sec草稿文', 'body': 'x', 'status': 'draft'}, ec, ecsrf)
        self.assertEqual(code, 200)
        self.assertEqual(req('GET', '/api/posts?all=1', cookie=uc)[0], 403)
        self.assertEqual(req('GET', '/api/posts?all=1')[0], 401)
        self.assertIn('sec草稿文', [p['title'] for p in req('GET', '/api/posts?all=1', cookie=ec)[1]])
        self.assertNotIn('sec草稿文', [p['title'] for p in req('GET', '/api/posts', cookie=uc)[1]])
        self.assertNotIn('sec草稿文', [p['title'] for p in req('GET', '/api/posts')[1]])

    def test_sec2_delete_requires_admin(self):
        upsert_user(self.cookie, self.csrf, 'secdelitor', 'sec-editor-123', 'editor')
        upsert_user(self.cookie, self.csrf, 'secdeladmin', 'sec-admin-123', 'admin')
        ec, ecsrf = login_as('secdelitor', 'sec-editor-123')
        ac, acsrf = login_as('secdeladmin', 'sec-admin-123')
        _, b, _ = req('POST', '/api/posts', {'title': 'sec待删文', 'body': 'x'}, self.cookie, self.csrf)
        pid = b['id']
        # 矩阵 content.delete 仅 admin+: editor 删除文章/版本一律 403, 文章仍在
        self.assertEqual(req('DELETE', f'/api/posts/{pid}', None, ec, ecsrf)[0], 403)
        self.assertEqual(req('DELETE', '/api/versions/999999', None, ec, ecsrf)[0], 403)
        self.assertEqual(req('GET', f'/api/posts/{pid}')[0], 200)
        self.assertEqual(req('DELETE', f'/api/posts/{pid}', None, ac, acsrf)[0], 200)
        self.assertEqual(req('GET', f'/api/posts/{pid}')[0], 404)

    def test_sec3_unfavorite_deducts_and_demotes(self):
        upsert_user(self.cookie, self.csrf, 'favuser', 'fav-pass-123', 'user')
        uc, ucsrf = login_as('favuser', 'fav-pass-123')
        def set_points(n):
            c = db(); c.execute('update users set points=? where name=?', (n, 'favuser')); c.commit(); c.close()
        set_points(98)
        code, b, _ = req('POST', '/api/favorites', {'slug': 'auth-roles'}, uc, ucsrf)
        self.assertEqual((b['points'], b['promoted']), (100, 'member'))
        self.assertEqual(req('GET', '/api/me', cookie=uc)[1]['role'], 'member')
        # 取消收藏扣回 +2 且跌破 100 降回 user; 再循环一轮净收益为 0(刷不了分)
        code, b, _ = req('POST', '/api/favorites', {'slug': 'auth-roles'}, uc, ucsrf)
        self.assertEqual((b['favorited'], b['points'], b['demoted']), (False, 98, 'user'))
        self.assertEqual(req('GET', '/api/me', cookie=uc)[1]['role'], 'user')
        req('POST', '/api/favorites', {'slug': 'auth-roles'}, uc, ucsrf)
        code, b, _ = req('POST', '/api/favorites', {'slug': 'auth-roles'}, uc, ucsrf)
        self.assertEqual(b['points'], 98)
        # 扣回不低于 0
        req('POST', '/api/favorites', {'slug': 'blog-tech'}, uc, ucsrf)  # 100 -> member
        set_points(1)
        code, b, _ = req('POST', '/api/favorites', {'slug': 'blog-tech'}, uc, ucsrf)
        self.assertEqual((b['points'], b['demoted']), (0, 'user'))
        # 评分仍只首次加分
        self.assertEqual(req('POST', '/api/ratings', {'slug': 'auth-roles', 'score': 5}, uc, ucsrf)[1]['points'], 5)
        self.assertEqual(req('POST', '/api/ratings', {'slug': 'auth-roles', 'score': 4}, uc, ucsrf)[1]['points'], 5)

    def test_sec4_seed_super_only_on_first_creation(self):
        import subprocess, sqlite3
        tmp = tempfile.mkdtemp(); dbpath = os.path.join(tmp, 'seed.db')
        env = {k: v for k, v in os.environ.items() if k != 'ADMIN_PASSWORD'}
        env.update(SITE_DB=dbpath, SITE_BACKUP_DIR=os.path.join(tmp, 'backups'))
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        script = ("from app.db import seed, db; seed(); c = db();"
                  "print(tuple(c.execute(\"select role,must_change_password from users where name='admin'\").fetchone())); c.close()")
        r = subprocess.run([sys.executable, '-c', script], cwd=root, env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("('super_admin', 1)", r.stdout)  # 首次种子创建即 super_admin
        c = sqlite3.connect(dbpath); c.execute("update users set role='admin' where name='admin'"); c.commit(); c.close()
        r = subprocess.run([sys.executable, '-c', script], cwd=root, env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("('admin', 1)", r.stdout)  # 已存在不强制升回, 重启不还原降级

    def test_sec5_password_old_verify_and_revoke_sessions(self):
        upsert_user(self.cookie, self.csrf, 'pwuser', 'old-pass-123', 'user')
        s1, csrf1 = login_as('pwuser', 'old-pass-123')
        s2, _ = login_as('pwuser', 'old-pass-123')
        self.assertEqual(req('POST', '/api/password', {'oldPassword': 'wrong123', 'password': 'new-pass-456'}, s1, csrf1)[0], 401)
        self.assertEqual(req('POST', '/api/password', {'password': 'new-pass-456'}, s1, csrf1)[0], 401)  # 缺旧密码
        self.assertEqual(req('POST', '/api/password', {'oldPassword': 'old-pass-123', 'password': 'weak'}, s1, csrf1)[0], 400)
        self.assertEqual(req('POST', '/api/password', {'oldPassword': 'old-pass-123', 'password': 'admin123'}, s1, csrf1)[0], 400)
        code, b, _ = req('POST', '/api/password', {'oldPassword': 'old-pass-123', 'password': 'new-pass-456'}, s1, csrf1)
        self.assertEqual(code, 200); self.assertGreaterEqual(b['revokedSessions'], 1)
        self.assertIsNone(req('GET', '/api/me', cookie=s2)[1]['user'])       # 其他 session 已吊销
        self.assertEqual(req('GET', '/api/me', cookie=s1)[1]['user'], 'pwuser')  # 当前 session 保留
        self.assertEqual(req('POST', '/api/login', {'name': 'pwuser', 'password': 'old-pass-123'})[0], 401)
        login_as('pwuser', 'new-pass-456')

    # ---------- Batch1: 强制改密 / 备份恢复 / 迁移前备份 ----------
    def test_batch1_must_change_password_gate(self):
        req('POST', '/api/users', {'name': 'gateuser', 'password': 'temp1234', 'role': 'editor',
                                   'mustChangePassword': True}, self.cookie, self.csrf)
        code, b, h = req('POST', '/api/login', {'name': 'gateuser', 'password': 'temp1234'})
        self.assertEqual(code, 200); self.assertTrue(b['mustChangePassword'])
        gc = h.get('Set-Cookie').split(';')[0]
        _, b, _ = req('GET', '/api/csrf', cookie=gc); gc += '; csrf=' + b['csrf']; gcsrf = b['csrf']
        self.assertTrue(req('GET', '/api/me', cookie=gc)[1]['mustChangePassword'])
        # 未改密: 写操作与后台数据接口全拦, 错误码明确
        code, b, _ = req('POST', '/api/posts', {'title': 'x', 'body': 'y'}, gc, gcsrf)
        self.assertEqual((code, b['error']), (403, 'must_change_password'))
        code, b, _ = req('GET', '/api/audit', cookie=gc)
        self.assertEqual((code, b['error']), (403, 'must_change_password'))
        # 未改密: /admin 页面 302 到改密页(不跟随重定向)
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *a, **k): return None
        opener = urllib.request.build_opener(NoRedirect)
        r = urllib.request.Request(BASE + '/admin', headers={'Cookie': gc})
        try:
            opener.open(r); self.fail('/admin 未改密应重定向')
        except urllib.error.HTTPError as e:
            self.assertEqual(e.code, 302); self.assertEqual(e.headers.get('Location'), '/change-password')
        # 旧密码不对 401; 改成默认密码/弱密码被拒; 合规新密码放行
        self.assertEqual(req('POST', '/api/password', {'oldPassword': 'wrong123', 'password': 'gate-pass-123'}, gc, gcsrf)[0], 401)
        self.assertEqual(req('POST', '/api/password', {'oldPassword': 'temp1234', 'password': 'admin123'}, gc, gcsrf)[0], 400)
        self.assertEqual(req('POST', '/api/password', {'oldPassword': 'temp1234', 'password': 'weak'}, gc, gcsrf)[0], 400)
        code, b, _ = req('POST', '/api/password', {'oldPassword': 'temp1234', 'password': 'gate-pass-123'}, gc, gcsrf)
        self.assertEqual((code, b['mustChangePassword']), (200, False))
        self.assertFalse(req('GET', '/api/me', cookie=gc)[1]['mustChangePassword'])
        code, _, _ = req('POST', '/api/posts', {'title': '改密后文章', 'body': 'y'}, gc, gcsrf)
        self.assertEqual(code, 200)
        html = urllib.request.urlopen(urllib.request.Request(BASE + '/admin', headers={'Cookie': gc})).read().decode()
        self.assertIn('管理后台', html)

    def test_batch1_backup_restore_roundtrip(self):
        import subprocess, sqlite3, shutil
        from app.db import DB as LIVE_DB, backup_db_file
        tmp = tempfile.mkdtemp(); bkdir = os.path.join(tmp, 'backups')
        path, digest = backup_db_file(LIVE_DB, os.path.join(bkdir, 'site-test.db'))
        self.assertTrue(os.path.exists(path + '.sha256'))
        self.assertIn(digest, open(path + '.sha256').read())
        env = {**os.environ, 'SITE_BACKUP_DIR': bkdir}
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        # 篡改备份 -> restore 必须拒绝(sha256 不匹配)
        bad = os.path.join(tmp, 'bad.db'); shutil.copy(path, bad); shutil.copy(path + '.sha256', bad + '.sha256')
        with open(bad, 'r+b') as f: f.seek(100); f.write(b'XXXX')
        r = subprocess.run([sys.executable, 'scripts/restore_db.py', bad, '--db', os.path.join(tmp, 't.db'), '--yes'],
                           cwd=root, env=env, capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0); self.assertIn('sha256', r.stdout + r.stderr)
        # 正常恢复到新目标, 行数一致
        target = os.path.join(tmp, 'restored.db')
        r = subprocess.run([sys.executable, 'scripts/restore_db.py', path, '--db', target, '--yes'],
                           cwd=root, env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        live = sqlite3.connect(LIVE_DB); rest = sqlite3.connect(target)
        for t in ('users', 'posts', 'pages'):
            self.assertEqual(live.execute(f'select count(*) from {t}').fetchone()[0],
                             rest.execute(f'select count(*) from {t}').fetchone()[0], t)
        self.assertEqual(rest.execute('PRAGMA integrity_check').fetchone()[0], 'ok')
        live.close(); rest.close()
        # 覆盖已有目标 -> 自动生成 pre-restore 备份
        r = subprocess.run([sys.executable, 'scripts/restore_db.py', path, '--db', target, '--yes'],
                           cwd=root, env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(any(f.startswith('pre-restore-') for f in os.listdir(bkdir)))

    def test_batch1_pre_migration_backup(self):
        import subprocess, sqlite3, shutil
        from app.db import DB as LIVE_DB
        tmp = tempfile.mkdtemp(); bkdir = os.path.join(tmp, 'backups')
        old = os.path.join(tmp, 'old.db'); shutil.copy(LIVE_DB, old)
        # 把库退回 v4 状态: 删 v5 记录 + 删 must_change_password 列
        c = sqlite3.connect(old)
        c.execute('delete from schema_migrations where version>=5')
        c.execute('DROP TABLE IF EXISTS password_resets'); c.execute('DROP TABLE IF EXISTS mail_log')
        c.execute('ALTER TABLE users DROP COLUMN must_change_password'); c.commit(); c.close()
        env = {**os.environ, 'SITE_DB': old, 'SITE_BACKUP_DIR': bkdir}
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        r = subprocess.run([sys.executable, '-c',
                            'from app.db import db, migrate; c=db(); print(migrate(c))'],
                           cwd=root, env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('[1, 2, 3, 4, 5, 6, 7]', r.stdout)
        pres = [f for f in os.listdir(bkdir) if f.startswith('pre-migration-v4-to-v7-') and f.endswith('.db')]
        self.assertEqual(len(pres), 1, os.listdir(bkdir))
        # 迁移前备份是 v4 状态且完整可读
        c = sqlite3.connect(os.path.join(bkdir, pres[0]))
        self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0], 'ok')
        self.assertEqual([x[0] for x in c.execute('select version from schema_migrations order by version')],
                         [1, 2, 3, 4]); c.close()

class TestBatch3OpenApiSmtp(unittest.TestCase):
    """Batch3: OpenAPI 规格 + SMTP 可选 + 找回密码。HTTP 复用 TestHTTP 的服务(8897)。"""
    @classmethod
    def setUpClass(cls):
        # TestHTTP 已起服务; 若单独跑本类则自己起
        import socket
        sk = socket.socket(); sk.settimeout(0.3)
        try:
            sk.connect(('127.0.0.1', 8897)); return  # 已有服务在跑(TestHTTP)
        except OSError:
            pass
        finally:
            sk.close()
        import server
        from http.server import ThreadingHTTPServer
        cls.srv = ThreadingHTTPServer(('127.0.0.1', 8897), server.H)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start(); time.sleep(0.3)
    @classmethod
    def tearDownClass(cls):
        if getattr(cls, 'srv', None): cls.srv.shutdown(); cls.srv.server_close(); cls.srv = None

    def test_openapi_spec_and_docs(self):
        code, spec, _ = req('GET', '/api/openapi.json')
        self.assertEqual(code, 200); self.assertEqual(spec['openapi'], '3.1.0')
        for path in ('/api/login', '/api/password/forgot', '/api/password/reset', '/api/mail/status'):
            self.assertIn(path, spec['paths'])
        # docs/openapi.json 与规格同步
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        on_disk = json.load(open(os.path.join(root, 'docs', 'openapi.json')))
        self.assertEqual(on_disk, spec)
        # /api/docs 页面可达且含接口
        r = urllib.request.Request(BASE + '/api/docs')
        with urllib.request.urlopen(r) as resp:
            html = resp.read().decode()
        self.assertIn('/api/password/forgot', html)

    def test_mailer_unconfigured_and_console(self):
        from unittest.mock import patch
        from app import mailer
        with patch.dict(os.environ, {}, clear=False):
            for k in ('SMTP_HOST', 'SITE_DEV_MAIL'):
                os.environ.pop(k, None)
            self.assertEqual(mailer.send_mail('a@b.c', 's', 'b')['mode'], 'unconfigured')
            os.environ['SITE_DEV_MAIL'] = '1'
            self.assertEqual(mailer.send_mail('a@b.c', 's', 'b')['mode'], 'console')
            os.environ.pop('SITE_DEV_MAIL', None)
            self.assertFalse(mailer.mail_status()['configured'])

    def test_mailer_smtp_path_mocked(self):
        from unittest.mock import patch, MagicMock
        from app import mailer
        fake = MagicMock()
        fake.__enter__ = MagicMock(return_value=fake); fake.__exit__ = MagicMock(return_value=False)
        env = {'SMTP_HOST': 'smtp.example.com', 'SMTP_PORT': '587', 'SMTP_USER': 'u@x.c',
               'SMTP_PASS': 'secret-not-real', 'SMTP_FROM': 'u@x.c', 'SMTP_TLS': 'starttls'}
        with patch.dict(os.environ, env), patch('app.mailer.smtplib.SMTP', return_value=fake) as smtp:
            r = mailer.send_password_reset('user@x.c', 'user', 'tok123')
        self.assertTrue(r['sent']); smtp.assert_called_once()
        fake.starttls.assert_called_once(); fake.login.assert_called_once(); fake.send_message.assert_called_once()
        msg = fake.send_message.call_args[0][0]
        self.assertIn('reset-password?token=tok123', msg.get_content())

    def test_password_forgot_reset_flow(self):
        # 注册带邮箱用户(dev 邮件模式下拿 devToken 走全链路)
        code, b, h = req('POST', '/api/register',
                         {'name': 'resetuser', 'email': 'reset@x.c', 'password': 'old-pass-123'})
        self.assertIn(code, (200, 409))
        # 防枚举: 不存在的账号也 ok 且无 devToken
        with_dev = dict(os.environ); os.environ['SITE_DEV_MAIL'] = '1'
        try:
            code, b, _ = req('POST', '/api/password/forgot', {'name': 'no-such-user', 'email': 'no@x.c'})
            self.assertEqual(code, 200); self.assertTrue(b['ok']); self.assertNotIn('devToken', b)
            code, b, _ = req('POST', '/api/password/forgot', {'name': 'resetuser', 'email': 'reset@x.c'})
            self.assertEqual(code, 200); token = b['devToken']
            # 错令牌拒绝
            code, b, _ = req('POST', '/api/password/reset', {'token': 'wrong', 'password': 'new-pass-456'})
            self.assertEqual(code, 400)
            # 弱密码拒绝
            code, b, _ = req('POST', '/api/password/reset', {'token': token, 'password': 'weak'})
            self.assertEqual(code, 400)
            # 正确重置 -> 旧密码失效, 新密码可登录, 令牌不可复用
            code, b, _ = req('POST', '/api/password/reset', {'token': token, 'password': 'new-pass-456'})
            self.assertEqual(code, 200, b)
            code, b, _ = req('POST', '/api/password/reset', {'token': token, 'password': 'again-789x'})
            self.assertEqual(code, 400)
            code, b, _ = req('POST', '/api/login', {'name': 'resetuser', 'password': 'old-pass-123'})
            self.assertEqual(code, 401)
            code, b, _ = req('POST', '/api/login', {'name': 'resetuser', 'password': 'new-pass-456'})
            self.assertEqual(code, 200, b)
        finally:
            os.environ.pop('SITE_DEV_MAIL', None)

    def test_email_verification_flow(self):
        code, b, h = req('POST', '/api/register',
                         {'name': 'verifyuser', 'email': 'verify@x.c', 'password': 'pass-12345'})
        self.assertIn(code, (200, 409))
        os.environ['SITE_DEV_MAIL'] = '1'
        try:
            # 防枚举: 不存在邮箱 ok 无 devToken
            code, b, _ = req('POST', '/api/email/resend', {'email': 'no@x.c'})
            self.assertEqual(code, 200); self.assertNotIn('devToken', b)
            code, b, _ = req('POST', '/api/email/resend', {'email': 'verify@x.c'})
            self.assertEqual(code, 200, b)
            if 'devToken' in b:  # 首次未验证
                token = b['devToken']
                code, b, _ = req('POST', '/api/email/verify', {'token': 'wrong'})
                self.assertEqual(code, 400)
                code, b, _ = req('POST', '/api/email/verify', {'token': token})
                self.assertEqual(code, 200, b)
                code, b, _ = req('POST', '/api/email/verify', {'token': token})
                self.assertEqual(code, 400)  # 一次性
                # 已验证后 resend 不再发
                code, b, _ = req('POST', '/api/email/resend', {'email': 'verify@x.c'})
                self.assertNotIn('devToken', b)
        finally:
            os.environ.pop('SITE_DEV_MAIL', None)

    def test_trim_template_modules(self):
        import subprocess, zipfile, tempfile, json as _json
        out = os.path.join(tempfile.mkdtemp(), 't.zip')
        r = subprocess.run([sys.executable, 'scripts/trim_template.py', 'saas-ai',
                            '--without', 'roles,reviews,cookie', '--out', out],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        h = zipfile.ZipFile(out).read('index.html').decode()
        self.assertNotIn('id="roles"', h); self.assertNotIn('href="#roles"', h)
        self.assertIn('id="faq"', h)  # SaaS 行业必需保留
        r = subprocess.run([sys.executable, 'scripts/trim_template.py', 'saas-ai',
                            '--without', 'faq', '--out', out], capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)  # 必需不可关

    def test_mail_status_requires_editor(self):
        code, b, _ = req('GET', '/api/mail/status')
        self.assertEqual(code, 401)


if __name__ == '__main__':
    unittest.main(verbosity=2)
