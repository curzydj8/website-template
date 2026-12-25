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
        c = db(); self.assertEqual(migrate(c), [1, 2, 3, 4]); self.assertEqual(migrate(c), [1, 2, 3, 4]); c.close()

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

class TestHTTP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import server
        from http.server import ThreadingHTTPServer
        cls.srv = ThreadingHTTPServer(('127.0.0.1', 8897), server.H)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start(); time.sleep(0.3)
        _, _, h = req('POST', '/api/login', {'name': 'admin', 'password': 'admin123'})
        cls.cookie = h.get('Set-Cookie').split(';')[0]
        _, b, h = req('GET', '/api/csrf', cookie=cls.cookie)
        cls.csrf = b['csrf']; cls.cookie += '; csrf=' + cls.csrf
    @classmethod
    def tearDownClass(cls): cls.srv.shutdown()
    def test_health_selfcheck(self):
        self.assertEqual(req('GET', '/api/health')[1]['migrations'], [1, 2, 3, 4])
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

if __name__ == '__main__':
    unittest.main(verbosity=2)
