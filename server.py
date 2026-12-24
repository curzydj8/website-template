#!/usr/bin/env python3
"""完整网站模板 v3 — 零第三方依赖。分层: app.db(迁移/种子) app.domain(组件/令牌/依赖图) app.render(渲染/缓存/构建/发布) 本文件=HTTP层。"""
import json, os, re, secrets, time, mimetypes, zipfile, io
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, unquote
from app.db import ROOT, DB, UP, db, hashpw, seed, get_site, audit, emit, record_change, migrate
from app.domain import (COMPONENT_DEFS, validate_page, prop_diff, resolve_tokens, resolved_config,
                        deep_merge, build_graph, find_cycle, impact, references_to)
from app.render import esc, shell, render_page, render_cached, published_posts, build_component, export_release

seed()
MAXUP = 5 * 1024 * 1024; IMGEXT = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.svg'}

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    # ---------- helpers ----------
    def sendj(self, o, code=200, headers=None):
        d = json.dumps(o, ensure_ascii=False).encode()
        self.send_response(code); self.send_header('Content-Type', 'application/json;charset=utf-8')
        for k, v in (headers or {}).items(): self.send_header(k, v)
        self.send_header('Content-Length', len(d)); self.end_headers(); self.wfile.write(d)
    def sendf(self, p, ct='text/html;charset=utf-8'):
        d = open(p, 'rb').read(); self.send_response(200)
        self.send_header('Content-Type', ct); self.send_header('Content-Length', len(d)); self.end_headers(); self.wfile.write(d)
    def sendhtml(self, s, code=200, headers=None):
        d = s.encode(); self.send_response(code); self.send_header('Content-Type', 'text/html;charset=utf-8')
        for k, v in (headers or {}).items(): self.send_header(k, v)
        self.send_header('Content-Length', len(d)); self.end_headers(); self.wfile.write(d)
    def body(self):
        n = int(self.headers.get('Content-Length', 0))
        raw = self.rfile.read(n) if n else b'{}'
        return json.loads(raw or b'{}')
    def cookie(self, name):
        m = re.search(rf'{name}=([A-Za-z0-9_\-]+)', self.headers.get('Cookie', ''))
        return m.group(1) if m else None
    def user_row(self, c):
        tok = self.cookie('session')
        if not tok: return None
        return c.execute('select u.name,u.role from sessions s join users u on u.name=s.name where s.token=? and s.expires>?',
                         (tok, int(time.time()))).fetchone()
    def can(self, c, perm):
        u = self.user_row(c)
        if not u: return False
        perms = {r[0] for r in c.execute('select permission from role_permissions where role=?', (u['role'],))}
        return '*' in perms or perm in perms
    def require(self, c, perm=None):
        u = self.user_row(c)
        if not u: self.sendj({'error': 'unauthorized', 'login': '/login'}, 401); return None
        if perm and not self.can(c, perm):
            self.sendj({'error': 'forbidden', 'need': perm, 'role': u['role']}, 403); return None
        return u
    def csrf_ok(self):
        # Stage 10: double-submit cookie for all writes except login
        return self.headers.get('X-CSRF-Token') and self.headers.get('X-CSRF-Token') == self.cookie('csrf')
    def guard_write(self, c, perm):
        u = self.require(c, perm)
        if not u: return None
        if not self.csrf_ok():
            self.sendj({'error': 'csrf token missing/invalid'}, 403); return None
        return u

    # ---------- GET ----------
    def do_GET(self):
        u = urlparse(self.path); p = u.path; q = parse_qs(u.query); c = db()
        try: return self._get(p, q, c)
        finally: c.close()
    def _get(self, p, q, c):
        if p == '/api/health':
            return self.sendj({'ok': True, 'migrations': migrate(c), 'time': time.strftime('%Y-%m-%d %H:%M:%S')})
        if p == '/api/selfcheck':
            checks = {}
            checks['db'] = bool(c.execute('select 1').fetchone())
            checks['migrations'] = migrate(c)
            pg = json.loads(c.execute("select schema from pages where slug='home'").fetchone()['schema'])
            checks['pageValid'] = validate_page(pg) == []
            _, terr = resolve_tokens(c); checks['tokenErrors'] = terr
            checks['cycle'] = find_cycle(build_graph(c))
            checks['posts'] = len(published_posts(c))
            checks['ok'] = checks['db'] and checks['pageValid'] and not terr and not checks['cycle']
            return self.sendj(checks)
        if p == '/api/settings': return self.sendj(get_site(c))
        if p == '/api/config/resolved':
            return self.sendj(resolved_config(c, q.get('page', [None])[0]))
        if p == '/api/tokens':
            resolved, errors = resolve_tokens(c)
            rows = [dict(r) for r in c.execute('select * from design_tokens order by layer,name')]
            return self.sendj({'tokens': rows, 'resolved': resolved, 'errors': errors})
        if p == '/api/components':
            built = {r['name']: dict(r) for r in c.execute('select name,version,built_hash,updated from component_defs')}
            return self.sendj({'defs': COMPONENT_DEFS, 'built': built})
        if p == '/api/me':
            u = self.user_row(c); return self.sendj({'user': u['name'] if u else None, 'role': u['role'] if u else None})
        if p.startswith('/api/pages/') and p.endswith('/draft'):
            if not self.require(c, 'content.read'): return
            slug = p.split('/')[-2]
            r = c.execute('select * from drafts where slug=?', (slug,)).fetchone()
            return self.sendj({'draft': json.loads(r['schema']) if r else None, 'updated': r['updated'] if r else None})
        if p.startswith('/api/pages/'):
            slug = p.split('/')[-1]
            r = c.execute('select * from pages where slug=?', (slug,)).fetchone()
            if not r: return self.sendj({'error': 'not found'}, 404)
            pg = json.loads(r['schema'])
            pg['_meta'] = {'schemaVersion': r['schema_version'], 'documentVersion': r['document_version']}
            return self.sendj(pg)
        if p == '/api/posts':
            if q.get('all') and self.user_row(c):
                return self.sendj([dict(r) for r in c.execute('select * from posts order by id desc')])
            return self.sendj(published_posts(c))
        if p.startswith('/api/posts/'):
            r = c.execute('select * from posts where id=?', (p.split('/')[-1],)).fetchone()
            return self.sendj(dict(r) if r else {'error': 'not found'}, 200 if r else 404)
        if p == '/api/impact':
            return self.sendj(impact(c, q.get('node', ['theme.primary'])[0]))
        if p == '/api/deps':
            edges = build_graph(c)
            return self.sendj({'edges': [{'src': s, 'dst': d, 'type': t} for s, d, t in edges], 'cycle': find_cycle(edges)})
        if p == '/api/events':
            if not self.require(c, 'content.read'): return
            return self.sendj([dict(r) for r in c.execute('select * from outbox_events order by id desc limit 100')])
        if p == '/api/audit':
            if not self.require(c, 'content.read'): return
            return self.sendj([dict(r) for r in c.execute('select * from audit_logs order by id desc limit 100')])
        if p == '/api/changes':
            if not self.require(c, 'content.read'): return
            return self.sendj([dict(r) for r in c.execute('select * from change_records order by id desc limit 100')])
        if p == '/api/users':
            if not self.require(c): return
            if not self.can(c, '*'): return self.sendj({'error': 'forbidden'}, 403)
            return self.sendj([dict(r) for r in c.execute('select name,role from users')])
        if p == '/api/versions':
            if not self.require(c, 'content.read'): return
            return self.sendj([dict(r) for r in c.execute('select id,note,created from versions order by id desc')])
        if p == '/api/cache':
            return self.sendj([dict(r) for r in c.execute('select key,fingerprint,created from render_cache')])
        if p == '/':
            html_out, fp, hit = render_cached(c, 'home')
            if self.headers.get('If-None-Match') == fp:
                self.send_response(304); self.end_headers(); return
            return self.sendhtml(html_out, headers={'ETag': fp, 'X-Cache': 'HIT' if hit else 'MISS'})
        if p == '/list':
            s = resolved_config(c)
            return self.sendhtml(shell(c, s, '<h1>文章列表</h1>' + ''.join(
                f'<div class="block"><a href="/post/{x["id"]}">{esc(x["title"])}</a><p>{esc(x["body"])}</p></div>' for x in published_posts(c))))
        if p.startswith('/post/'):
            r = c.execute('select * from posts where id=?', (p.split('/')[-1],)).fetchone()
            if not r or r['status'] != 'published': return self.sendhtml(shell(c, resolved_config(c), '<h1>404</h1>'), 404)
            cover = f'<img src="{esc(r["cover"])}" style="max-width:100%">' if r['cover'] else ''
            return self.sendhtml(shell(c, resolved_config(c), f'<h1>{esc(r["title"])}</h1>{cover}<p>{esc(r["body"])}</p>', title=r['title']))
        if p == '/sitemap.xml':
            urls = ['/', '/list'] + [f"/post/{x['id']}" for x in published_posts(c)]
            body = '<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + \
                   ''.join(f'<url><loc>{u}</loc></url>' for u in urls) + '</urlset>'
            d = body.encode(); self.send_response(200); self.send_header('Content-Type', 'application/xml')
            self.send_header('Content-Length', len(d)); self.end_headers(); self.wfile.write(d); return
        if p == '/robots.txt':
            return self.sendhtml('User-agent: *\nAllow: /\nSitemap: /sitemap.xml\n')
        if p == '/login': return self.sendf(os.path.join(ROOT, 'public', 'login.html'))
        if p in ('/admin', '/editor'):
            if not self.user_row(c):
                self.send_response(302); self.send_header('Location', '/login'); self.end_headers(); return
            return self.sendf(os.path.join(ROOT, 'public', p[1:] + '.html'))
        if p.startswith('/uploads/'):
            f = os.path.join(UP, os.path.basename(unquote(p)))
            return self.sendf(f, mimetypes.guess_type(f)[0] or 'application/octet-stream') if os.path.exists(f) else self.sendj({'error': '404'}, 404)
        if p.startswith('/static/'):
            f = os.path.join(ROOT, 'public', os.path.basename(p))
            ct = 'text/javascript' if f.endswith('.js') else 'text/css'
            return self.sendf(f, ct) if os.path.exists(f) else self.sendj({'error': '404'}, 404)
        return self.sendhtml(shell(c, resolved_config(c), '<h1>404</h1><p>页面不存在</p>'), 404)

    # ---------- PUT ----------
    def do_PUT(self):
        p = urlparse(self.path).path; c = db()
        try:
            if p == '/api/settings':
                u = self.guard_write(c, 'config.update')
                if not u: return
                d = self.body(); cur = get_site(c)
                if '_version' in d and d['_version'] != cur['_version']:
                    return self.sendj({'error': 'version conflict', 'current': cur['_version']}, 409)
                d.pop('_version', None)
                diff = prop_diff({k: v for k, v in cur.items() if k != '_version'}, d)
                c.execute("update settings set v=?,version=version+1 where k='site'", (json.dumps(d, ensure_ascii=False),))
                c.execute("insert or replace into config_layers(scope,key,value,version) values('website','site',?,?)",
                          (json.dumps(d, ensure_ascii=False), cur['_version'] + 1))
                record_change(c, 'A', 'config:site', u['name'], json.dumps([x['path'] for x in diff]))
                audit(c, u['name'], 'config.update', 'site', json.dumps(diff, ensure_ascii=False))
                c.commit(); return self.sendj({'ok': True, 'site': get_site(c), 'changedPaths': [x['path'] for x in diff]})
            if p.startswith('/api/config/'):
                u = self.guard_write(c, 'config.update')
                if not u: return
                scope = unquote(p[len('/api/config/'):]); d = self.body()
                c.execute("insert or replace into config_layers(scope,key,value,version) values(?,'site',?,1)",
                          (scope, json.dumps(d, ensure_ascii=False)))
                record_change(c, 'A', f'config:{scope}', u['name']); audit(c, u['name'], 'config.layer', scope)
                c.commit(); return self.sendj({'ok': True, 'resolved': resolved_config(c, scope[5:] if scope.startswith('page:') else None)})
            if p.startswith('/api/tokens/'):
                u = self.guard_write(c, 'token.update')
                if not u: return
                name = unquote(p[len('/api/tokens/'):]); d = self.body()
                r = c.execute('select * from design_tokens where name=?', (name,)).fetchone()
                if not r: return self.sendj({'error': 'token not found'}, 404)
                c.execute('update design_tokens set value=?,version=version+1 where name=?', (str(d['value']), name))
                resolved, errors = resolve_tokens(c)
                if errors:  # cycle introduced -> rollback
                    c.rollback(); return self.sendj({'error': 'token cycle', 'errors': errors}, 400)
                record_change(c, 'A', f'token:{name}', u['name'], f"{r['value']}->{d['value']}")
                audit(c, u['name'], 'token.update', name, f"{r['value']}->{d['value']}")
                c.commit(); return self.sendj({'ok': True, 'resolved': resolved, 'impact': impact(c, f'token:{name}')['affectedPages']})
            if p.startswith('/api/pages/') and p.endswith('/draft'):
                u = self.guard_write(c, 'page.update')
                if not u: return
                slug = p.split('/')[-2]; d = self.body()
                c.execute("insert or replace into drafts values(?,?,?,datetime('now'))",
                          (slug, json.dumps(d, ensure_ascii=False), u['name'])); c.commit()
                return self.sendj({'ok': True, 'draft': slug})
            if p.startswith('/api/pages/'):
                u = self.guard_write(c, 'page.update')
                if not u: return
                slug = p.split('/')[-1]; d = self.body()
                errors = validate_page(d)
                if errors: return self.sendj({'error': 'schema invalid', 'errors': errors}, 400)
                cur = c.execute('select schema,document_version from pages where slug=?', (slug,)).fetchone()
                meta = d.pop('_meta', {})
                if cur and 'documentVersion' in meta and meta['documentVersion'] != cur['document_version']:
                    return self.sendj({'error': 'version conflict', 'current': cur['document_version']}, 409)
                diff = prop_diff(json.loads(cur['schema']), d) if cur else []
                c.execute("""insert into pages(slug,title,schema,updated,schema_version,document_version)
                             values(?,?,?,datetime('now'),1,1)
                             on conflict(slug) do update set title=excluded.title,schema=excluded.schema,
                             updated=datetime('now'),document_version=document_version+1""",
                          (slug, d.get('title', slug), json.dumps(d, ensure_ascii=False)))
                c.execute('delete from drafts where slug=?', (slug,))
                record_change(c, 'B', f'page:{slug}', u['name'], json.dumps([x['path'] for x in diff][:20]))
                audit(c, u['name'], 'page.update', slug, json.dumps(diff, ensure_ascii=False))
                c.commit()
                ver = c.execute('select document_version from pages where slug=?', (slug,)).fetchone()[0]
                return self.sendj({'ok': True, 'documentVersion': ver, 'changedPaths': [x['path'] for x in diff]})
            if p.startswith('/api/posts/'):
                u = self.guard_write(c, 'content.update')
                if not u: return
                d = self.body(); pid = p.split('/')[-1]
                cur = c.execute('select version from posts where id=?', (pid,)).fetchone()
                if not cur: return self.sendj({'error': 'not found'}, 404)
                if 'version' in d and d['version'] != cur['version']:
                    return self.sendj({'error': 'version conflict', 'current': cur['version']}, 409)
                c.execute('update posts set title=?,body=?,cover=?,status=?,publish_at=?,version=version+1 where id=?',
                          (d['title'], d.get('body', ''), d.get('cover', ''), d.get('status', 'published'), d.get('publish_at'), pid))
                record_change(c, 'B', f'post:{pid}', u['name']); audit(c, u['name'], 'post.update', pid)
                c.commit(); return self.sendj({'ok': True})
            return self.sendj({'error': '404'}, 404)
        finally: c.close()

    # ---------- POST ----------
    def do_POST(self):
        p = urlparse(self.path).path; c = db()
        try:
            if p == '/api/login':
                ip = self.client_address[0]; now = int(time.time())
                c.execute('delete from login_attempts where ts<?', (now - 300,))
                n = c.execute('select count(*) from login_attempts where ip=?', (ip,)).fetchone()[0]
                if n >= 10: return self.sendj({'error': '登录尝试过多，5分钟后再试'}, 429)
                d = self.body(); r = c.execute('select * from users where name=?', (d.get('name', ''),)).fetchone()
                if not r or hashpw(d.get('password', ''), r['salt'])[1] != r['hash']:
                    c.execute('insert into login_attempts values(?,?)', (ip, now)); c.commit()
                    return self.sendj({'error': '账号或密码错误'}, 401)
                tok = secrets.token_hex(32); csrf = secrets.token_hex(16)
                c.execute('insert into sessions values(?,?,?)', (tok, r['name'], now + 7 * 86400))
                audit(c, r['name'], 'login', ip); c.commit()
                return self.sendj({'ok': True, 'user': r['name'], 'role': r['role']}, headers={
                    'Set-Cookie': f'session={tok}; HttpOnly; Path=/; SameSite=Lax; Max-Age=604800'})
            if p == '/api/deps/check':
                d = self.body(); edges = [(e['src'], e['dst'], e.get('type', 'ref')) for e in d.get('edges', [])]
                return self.sendj({'cycle': find_cycle(edges)})
            # all remaining writes: auth + CSRF (csrf cookie issued below via /api/csrf)
            perm = {'/api/upload': 'media.upload', '/api/posts': 'content.update', '/api/publish': 'release.publish',
                    '/api/export': 'release.publish', '/api/backup': 'release.publish'}.get(p, 'content.update')
            if p.startswith('/api/components/'): perm = 'page.update'
            if p.startswith('/api/users') or p == '/api/password': perm = None
            u = self.guard_write(c, perm)
            if not u: return
            if p == '/api/logout':
                tok = self.cookie('session')
                if tok: c.execute('delete from sessions where token=?', (tok,)); c.commit()
                return self.sendj({'ok': True}, headers={'Set-Cookie': 'session=; HttpOnly; Path=/; Max-Age=0'})
            if p == '/api/password':
                d = self.body(); salt, h = hashpw(d['password'])
                c.execute('update users set salt=?,hash=? where name=?', (salt, h, u['name']))
                audit(c, u['name'], 'password.change', u['name']); c.commit(); return self.sendj({'ok': True})
            if p == '/api/users':
                if not self.can(c, '*'): return self.sendj({'error': 'forbidden'}, 403)
                d = self.body()
                if d.get('role') not in ('admin', 'editor', 'viewer'): return self.sendj({'error': 'bad role'}, 400)
                salt, h = hashpw(d['password'])
                c.execute('insert or replace into users(name,salt,hash,role) values(?,?,?,?)', (d['name'], salt, h, d['role']))
                audit(c, u['name'], 'user.upsert', d['name'], d['role']); c.commit()
                return self.sendj({'ok': True, 'name': d['name'], 'role': d['role']})
            if p == '/api/upload':
                return self._upload(c, u)
            d = self.body() if int(self.headers.get('Content-Length', 0)) else {}
            if p == '/api/posts':
                cur = c.execute("insert into posts(title,body,cover,created,status,publish_at) values(?,?,?,datetime('now'),?,?)",
                                (d['title'], d.get('body', ''), d.get('cover', ''), d.get('status', 'published'), d.get('publish_at')))
                record_change(c, 'B', f"post:{cur.lastrowid}", u['name']); audit(c, u['name'], 'post.create', cur.lastrowid)
                c.commit(); return self.sendj({'ok': True, 'id': cur.lastrowid})
            if p.startswith('/api/posts/') and p.endswith('/transition'):
                pid = p.split('/')[-2]; status = d.get('status')
                if status not in ('draft', 'published', 'archived'): return self.sendj({'error': 'bad status'}, 400)
                c.execute('update posts set status=?,publish_at=?,version=version+1 where id=?', (status, d.get('publish_at'), pid))
                record_change(c, 'B', f'post:{pid}', u['name'], f'->{status}')
                audit(c, u['name'], 'post.transition', pid, status); c.commit()
                return self.sendj({'ok': True, 'id': int(pid), 'status': status})
            if p.startswith('/api/components/') and p.endswith('/build'):
                name = p.split('/')[-2]
                bundle, err = build_component(c, name)
                if err: return self.sendj({'error': err}, 404)
                record_change(c, 'C', f'def:{name}', u['name'], bundle['hash'])
                audit(c, u['name'], 'component.build', name, bundle['hash']); c.commit()
                return self.sendj({'ok': True, 'name': name, 'version': bundle['version'], 'hash': bundle['hash']})
            if p == '/api/publish':
                snap = {'site': {k: v for k, v in get_site(c).items() if k != '_version'},
                        'pages': [dict(r) for r in c.execute('select slug,title,schema,updated from pages')],
                        'posts': [dict(r) for r in c.execute('select id,title,body,cover,created,status,publish_at,version from posts')]}
                manifest = {'note': d.get('note', 'publish'), 'siteVersion': get_site(c)['_version']}
                cur = c.execute("insert into versions(note,snapshot,created,manifest) values(?,?,datetime('now'),?)",
                                (d.get('note', 'publish'), json.dumps(snap, ensure_ascii=False), json.dumps(manifest)))
                audit(c, u['name'], 'publish', cur.lastrowid); c.commit()
                return self.sendj({'ok': True, 'id': cur.lastrowid})
            if p.startswith('/api/versions/') and p.endswith('/rollback'):
                vid = p.split('/')[-2]
                r = c.execute('select snapshot from versions where id=?', (vid,)).fetchone()
                if not r: return self.sendj({'error': '版本不存在'}, 404)
                snap = json.loads(r['snapshot'])
                c.execute("update settings set v=?,version=version+1 where k='site'", (json.dumps(snap['site'], ensure_ascii=False),))
                c.execute('delete from pages')
                for pg in snap['pages']:
                    c.execute("insert into pages(slug,title,schema,updated) values(?,?,?,?)", (pg['slug'], pg['title'], pg['schema'], pg['updated']))
                if 'posts' in snap:
                    c.execute('delete from posts')
                    for x in snap['posts']:
                        c.execute('insert into posts(id,title,body,cover,created,status,publish_at,version) values(?,?,?,?,?,?,?,?)',
                                  (x['id'], x['title'], x['body'], x['cover'], x['created'], x.get('status', 'published'), x.get('publish_at'), x.get('version', 1)))
                audit(c, u['name'], 'rollback', vid); c.commit()
                return self.sendj({'ok': True, 'rolledBackTo': int(vid)})
            if p == '/api/export':
                result = export_release(c, d.get('baseUrl', ''))
                record_change(c, 'D', f"release:{result['release']}", u['name'])
                audit(c, u['name'], 'export', result['release']); c.commit()
                return self.sendj(result)
            if p == '/api/backup':
                buf = io.BytesIO()
                with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
                    z.write(DB, 'data/site.db')
                    for fn in os.listdir(UP):
                        if not fn.startswith('.'): z.write(os.path.join(UP, fn), f'uploads/{fn}')
                name = f"backup-{time.strftime('%Y%m%d%H%M%S')}.zip"
                os.makedirs(os.path.join(ROOT, 'backups'), exist_ok=True)
                open(os.path.join(ROOT, 'backups', name), 'wb').write(buf.getvalue())
                audit(c, u['name'], 'backup', name); c.commit()
                return self.sendj({'ok': True, 'file': f'backups/{name}', 'size': len(buf.getvalue())})
            if p == '/api/events/dispatch':
                cur = c.execute("update outbox_events set status='dispatched',dispatched=datetime('now') where status='pending'")
                c.commit(); return self.sendj({'ok': True, 'dispatched': cur.rowcount})
            return self.sendj({'error': '404'}, 404)
        finally: c.close()
    def _upload(self, c, u):
        n = int(self.headers.get('Content-Length', 0))
        if n > MAXUP: return self.sendj({'error': '文件超过5MB'}, 413)
        raw = self.rfile.read(n); ct = self.headers.get('Content-Type', '')
        m = re.search(r'boundary=(.+)', ct)
        if not m: return self.sendj({'error': '需要 multipart/form-data'}, 400)
        boundary = m.group(1).strip().strip('"').encode()
        for part in raw.split(b'--' + boundary):
            hm = re.search(rb'filename="([^"]+)"', part)
            if not hm: continue
            fn = os.path.basename(hm.group(1).decode('utf-8', 'ignore')); ext = os.path.splitext(fn)[1].lower()
            if ext not in IMGEXT: return self.sendj({'error': '只允许图片 png/jpg/gif/webp/svg'}, 400)
            data = part.split(b'\r\n\r\n', 1)[1].rstrip(b'\r\n-') if b'\r\n\r\n' in part else b''
            if len(data) > MAXUP: return self.sendj({'error': '文件超过5MB'}, 413)
            magic = {'.png': b'\x89PNG', '.jpg': b'\xff\xd8', '.jpeg': b'\xff\xd8', '.gif': b'GIF', '.webp': b'RIFF'}
            if ext in magic and not data.startswith(magic[ext]):
                return self.sendj({'error': '文件内容与扩展名不符'}, 400)
            if ext == '.svg' and b'<script' in data.lower():
                return self.sendj({'error': 'SVG 含脚本，已拒绝'}, 400)
            name = secrets.token_hex(8) + ext
            open(os.path.join(UP, name), 'wb').write(data)
            audit(c, u['name'], 'upload', name); c.commit()
            return self.sendj({'ok': True, 'url': f'/uploads/{name}', 'size': len(data)})
        return self.sendj({'error': '未找到文件'}, 400)

    def do_DELETE(self):
        p = urlparse(self.path).path; c = db()
        try:
            u = self.guard_write(c, 'content.update')
            if not u: return
            if p.startswith('/api/posts/'):
                c.execute('delete from posts where id=?', (p.split('/')[-1],))
                audit(c, u['name'], 'post.delete', p.split('/')[-1]); c.commit(); return self.sendj({'ok': True})
            if p.startswith('/api/versions/'):
                c.execute('delete from versions where id=?', (p.split('/')[-1],)); c.commit(); return self.sendj({'ok': True})
            if p.startswith('/api/tokens/'):
                name = unquote(p[len('/api/tokens/'):])
                refs = references_to(c, f'token:{name}')
                if refs: return self.sendj({'error': 'token still referenced', 'references': refs}, 409)
                c.execute('delete from design_tokens where name=?', (name,))
                audit(c, u['name'], 'token.delete', name); c.commit(); return self.sendj({'ok': True})
            if p.startswith('/api/uploads/'):
                name = os.path.basename(unquote(p))
                refs = references_to(c, f'media:/uploads/{name}')
                if refs: return self.sendj({'error': 'media still referenced', 'references': refs}, 409)
                f = os.path.join(UP, name)
                if os.path.exists(f): os.remove(f)
                audit(c, u['name'], 'upload.delete', name); c.commit(); return self.sendj({'ok': True})
            return self.sendj({'error': '404'}, 404)
        finally: c.close()

# CSRF cookie endpoint via GET wrapper: issue token when logged in
_orig_get = H._get
def _get_with_csrf(self, p, q, c):
    if p == '/api/csrf':
        if not self.user_row(c): return self.sendj({'error': 'unauthorized'}, 401)
        csrf = secrets.token_hex(16)
        return self.sendj({'csrf': csrf}, headers={'Set-Cookie': f'csrf={csrf}; Path=/; SameSite=Lax; Max-Age=604800'})
    return _orig_get(self, p, q, c)
H._get = _get_with_csrf

if __name__ == '__main__':
    port = int(os.environ.get('PORT', '8899'))
    print(f'http://127.0.0.1:{port}')
    ThreadingHTTPServer(('127.0.0.1', port), H).serve_forever()
