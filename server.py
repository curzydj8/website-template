#!/usr/bin/env python3
"""完整网站模板 v3 — 零第三方依赖。分层: app.db(迁移/种子) app.domain(组件/令牌/依赖图) app.render(渲染/缓存/构建/发布) 本文件=HTTP层。"""
import json, os, re, secrets, time, mimetypes, zipfile, io, hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, unquote
from app.db import (ROOT, DB, UP, db, hashpw, seed, get_site, audit, emit, record_change, migrate,
                    PERMISSIONS, ROLE_LEVELS, ROLE_LABELS, POINTS, MEMBER_POINTS, DEFAULT_ADMIN_PASSWORD)
from app.domain import (COMPONENT_DEFS, validate_page, prop_diff, resolve_tokens, resolved_config,
                        deep_merge, build_graph, find_cycle, impact, references_to)
from app.render import esc, shell, render_page, render_cached, published_posts, build_component, export_release
from app.mailer import send_mail, send_password_reset, send_welcome, mail_status, send_email_verification
from app.openapi import SPEC as OPENAPI_SPEC
from app import analytics as analytics_mod
from app import oauth as oauth_mod

seed()
MAXUP = 5 * 1024 * 1024; IMGEXT = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.svg'}

class H(BaseHTTPRequestHandler):
    timeout = 30  # socket 超时, 防慢速挂线程 (Day3)
    def log_message(self, *a): pass
    def send_response(self, code, message=None):
        super().send_response(code, message)
        # 安全响应头(规范 P13/安全): CSP 允许内联脚本样式(零依赖单文件定位), 其余收紧
        self.send_header('Content-Security-Policy',
            "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'")
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Referrer-Policy', 'same-origin')
        self.send_header('Permissions-Policy', 'camera=(), microphone=(), geolocation=()')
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
    MAX_BODY = 1024 * 1024
    def content_length(self, limit=None):
        # 统一 CL 校验 (Day3): 重复/TE并存/负数/非法一律 400, 超限 413
        vals = self.headers.get_all('Content-Length') or []
        if self.headers.get('Transfer-Encoding') is not None:
            raise ValueError('transfer-encoding not supported')
        if len(vals) > 1: raise ValueError('duplicate content-length')
        if not vals: return 0
        v = vals[0].strip()
        if not re.fullmatch(r'(0|[1-9][0-9]*)', v): raise ValueError('bad content-length')
        n = int(v)
        if limit is not None and n > limit: raise OverflowError('payload too large')
        return n
    def body(self):
        # 入口限深64+必须dict+拒绝NaN/Infinity (Day4): 深嵌套在解析前拦截, 防C解析器与Python递归深度差
        n = self.content_length(self.MAX_BODY)
        raw = self.rfile.read(n) if n else b'{}'
        if len(raw) != n: raise ValueError('truncated body')
        depth = 0; in_str = False; esc = False
        for ch in raw.decode('utf-8', 'replace'):
            if in_str:
                if esc: esc = False
                elif ch == '\\': esc = True
                elif ch == '"': in_str = False
            elif ch == '"': in_str = True
            elif ch in '[{':
                depth += 1
                if depth > 64: raise ValueError('json too deep')
            elif ch in ']}': depth -= 1
        def _reject(x): raise ValueError(f'invalid constant {x}')
        try: d = json.loads(raw or b'{}', parse_constant=_reject)
        except RecursionError: raise ValueError('json too deep')
        if not isinstance(d, dict): raise ValueError('body must be object')
        return d
    def cookie(self, name):
        # 分段精确名解析 (Day3): 防 xsession/foo=session= 影子顶替
        for part in self.headers.get('Cookie', '').split(';'):
            k, eq, v = part.strip().partition('=')
            if eq and k == name and re.fullmatch(r'[A-Za-z0-9_\-]+', v): return v
        return None
    def secure_cookies(self):
        env = os.environ.get('COOKIE_SECURE', '')
        if env in ('1', '0'): return env == '1'
        return self.headers.get('X-Forwarded-Proto', '').split(',')[0].strip() == 'https'
    def session_cookie(self, tok, max_age=604800):
        # https 下 __Host- 前缀+Secure 防子域 tossing; 本地 http 回退普通名
        if self.secure_cookies():
            return f'__Host-session={tok}; HttpOnly; Secure; Path=/; SameSite=Lax; Max-Age={max_age}'
        return f'session={tok}; HttpOnly; Path=/; SameSite=Lax; Max-Age={max_age}'
    def session_token(self):
        return self.cookie('__Host-session') if self.secure_cookies() else self.cookie('session')
    def user_row(self, c):
        tok = self.session_token()
        if not tok: return None
        return c.execute("select u.name,u.role,u.email,u.status,u.points,u.must_change_password,u.email_verified from sessions s join users u on u.name=s.name where s.token=? and s.expires>? and coalesce(u.status,'active')='active'",  # 纵深防御: 停用/banned 残留 session 不认
                         (tok, int(time.time()))).fetchone()
    def can(self, c, perm):
        u = self.user_row(c)
        if not u: return False
        perms = {r[0] for r in c.execute('select permission from role_permissions where role=?', (u['role'],))}
        return '*' in perms or perm in perms
    # 强制改密期间唯一放行的接口: 改密本身 + 登出(/api/me、/api/csrf 不经 require, 天然放行)
    MUST_CHANGE_ALLOW = ('/api/password', '/api/logout')
    def drain_body(self):
        # guard 失败前排空请求体, 防未读数据 RST 吞响应 (Day4 C1)
        try:
            n = self.content_length(self.MAX_BODY)
            if n: self.rfile.read(n)
        except Exception: pass
    def require(self, c, perm=None):
        u = self.user_row(c)
        if not u: self.drain_body(); self.sendj({'error': 'unauthorized', 'login': '/login'}, 401); return None
        if u['must_change_password'] and urlparse(self.path).path not in self.MUST_CHANGE_ALLOW:
            self.drain_body(); self.sendj({'error': 'must_change_password', 'message': '首次登录必须先修改默认密码',
                        'changePassword': '/change-password'}, 403); return None
        if perm and not self.can(c, perm):
            self.drain_body(); self.sendj({'error': 'forbidden', 'need': perm, 'role': u['role']}, 403); return None
        return u
    def csrf_ok(self):
        # Stage 10: double-submit cookie for all writes except login
        return self.headers.get('X-CSRF-Token') and self.headers.get('X-CSRF-Token') == self.cookie('csrf')
    def guard_write(self, c, perm):
        u = self.require(c, perm)
        if not u: return None
        if not self.csrf_ok():
            self.drain_body(); self.sendj({'error': 'csrf token missing/invalid'}, 403); return None
        return u

    def perms_of(self, c, role):
        return sorted({r[0] for r in c.execute('select permission from role_permissions where role=?', (role,))})
    def valid_template_slug(self, slug):
        # 评分/收藏积分只认真实模板目录, 防假 slug 刷分 (Day2 H2)
        return bool(re.fullmatch(r'[a-z0-9\-]{1,80}', slug or '')) and \
            os.path.isdir(os.path.join(ROOT, 'templates', slug))
    def award(self, c, name, pts, why):
        c.execute('update users set points=coalesce(points,0)+? where name=?', (pts, name))
        row = c.execute('select role,points from users where name=?', (name,)).fetchone()
        promoted = None
        if row['role'] == 'user' and row['points'] >= MEMBER_POINTS:
            c.execute("update users set role='member' where name=?", (name,)); promoted = 'member'
        audit(c, name, 'points.award', why, f'+{pts} total={row["points"]}' + (f' promoted={promoted}' if promoted else ''))
        return row['points'], promoted
    def deduct(self, c, name, pts, why):
        # 扣回已奖励积分(防收藏/取消收藏循环刷分): 不低于 0;
        # member 且积分跌破门槛降回 user(人工授予的 member 无法与积分升级区分, 同样降级)
        c.execute('update users set points=max(coalesce(points,0)-?,0) where name=?', (pts, name))
        row = c.execute('select role,points from users where name=?', (name,)).fetchone()
        demoted = None
        if row['role'] == 'member' and row['points'] < MEMBER_POINTS:
            c.execute("update users set role='user' where name=?", (name,)); demoted = 'user'
        audit(c, name, 'points.deduct', why, f'-{pts} total={row["points"]}' + (f' demoted={demoted}' if demoted else ''))
        return row['points'], demoted

    def parse_request(self):
        if not super().parse_request(): return False
        try: self.content_length(MAXUP + 65536)
        except OverflowError:
            self.sendj({'error': 'payload too large'}, 413); return False
        except ValueError as e:
            self.sendj({'error': str(e)}, 400); return False
        return True
    def handle_one_request(self):
        try: super().handle_one_request()
        except (ValueError, OverflowError) as e:
            try: self.sendj({'error': str(e)}, 413 if isinstance(e, OverflowError) else 400)
            except Exception: pass
        except (TimeoutError, ConnectionError): pass
        except Exception as e:  # 异常兜底400不断连 (Day4)
            try: self.sendj({'error': 'bad request'}, 400)
            except Exception: pass
    # ---------- GET ----------
    def do_GET(self):
        u = urlparse(self.path); p = u.path; q = parse_qs(u.query); c = db()
        try: return self._get(p, q, c)
        finally: c.close()
    def _get(self, p, q, c):
        if p == '/api/health':
            return self.sendj({'ok': True, 'migrations': migrate(c), 'time': time.strftime('%Y-%m-%d %H:%M:%S')})
        if p == '/api/openapi.json':
            return self.sendj(OPENAPI_SPEC)
        if p == '/api/docs':
            rows = ''.join(f'<tr><td>{m.upper()}</td><td><code>{esc(path)}</code></td>'
                           f'<td>{esc(op.get("summary",""))}</td><td>{esc(op.get("description",""))}</td></tr>'
                           for path, ops in OPENAPI_SPEC['paths'].items() for m, op in ops.items())
            return self.sendhtml(shell(c, resolved_config(c),
                '<h1>API 文档</h1><p>OpenAPI 3.1 规格: <a href="/api/openapi.json">/api/openapi.json</a>; '
                '写接口需登录 session + X-CSRF-Token(先 GET /api/csrf)。</p>'
                f'<table border="1" cellspacing="0" cellpadding="6">{rows}</table>', title='API 文档'))
        if p == '/api/mail/status':
            if not self.require(c, 'audit.read'): return
            return self.sendj(mail_status())
        if p == '/analytics':
            if not self.require(c, 'audit.read'): return
            return self.sendf(os.path.join(ROOT, 'public', 'analytics.html'))
        if p == '/api/analytics/summary':
            if not self.require(c, 'audit.read'): return
            days = max(1, min(365, int(q.get('days', ['30'])[0] or 30)))
            return self.sendj(analytics_mod.summary(days, db=c))
        if p == '/api/auth/oauth/status':
            return self.sendj(oauth_mod.oauth_status())
        if p.startswith('/auth/') and p.count('/') == 2:
            prov_name = p.split('/')[2]
            try: prov = oauth_mod.get_provider(prov_name)
            except Exception: return self.sendj({'error': 'oauth provider not configured'}, 503)
            flow = oauth_mod.begin_flow(prov, next_path=q.get('next', ['/'])[0])
            # flow dict keys vary; extract url/state/verifier defensively
            url = flow.get('authorize_url') or flow.get('url') if isinstance(flow, dict) else str(flow)
            state = flow.get('state','') if isinstance(flow, dict) else ''
            verifier = flow.get('code_verifier') or flow.get('verifier','') if isinstance(flow, dict) else ''
            self.send_response(302)
            self.send_header('Location', url)
            self.send_header('Set-Cookie', f'oauth_state={state}; HttpOnly; Path=/; SameSite=Lax; Max-Age=600')
            self.send_header('Set-Cookie', f'oauth_verifier={verifier}; HttpOnly; Path=/; SameSite=Lax; Max-Age=600')
            self.end_headers(); return
        if p.startswith('/auth/') and p.endswith('/callback'):
            prov_name = p.split('/')[2]
            try: prov = oauth_mod.get_provider(prov_name)
            except Exception: return self.sendj({'error': 'oauth provider not configured'}, 503)
            if not oauth_mod.verify_state(self.cookie('oauth_state') or '', q.get('state', [''])[0]):
                return self.sendj({'error': 'oauth state mismatch'}, 400)
            try:
                tok = oauth_mod.exchange_code(prov, q.get('code', [''])[0], code_verifier=self.cookie('oauth_verifier') or '')
                access = tok.get('access_token') if isinstance(tok, dict) else tok
                info = oauth_mod.fetch_userinfo(prov, access)
            except Exception:
                return self.sendj({'error': 'oauth login failed'}, 401)
            subject = str(info.get('subject') or info.get('id') or info.get('sub') or '')
            if not subject: return self.sendj({'error': 'oauth identity missing'}, 401)
            c.execute('create table if not exists oauth_identities(provider text, subject text, user text, email text, created_at text, unique(provider,subject))')
            row = c.execute('select user from oauth_identities where provider=? and subject=?', (prov_name, subject)).fetchone()
            if row: name = row['user']
            else:
                base = re.sub(r'[^A-Za-z0-9_-]', '_', str(info.get('login') or info.get('name') or prov_name))[:24] or prov_name
                name = base; i = 1
                while c.execute('select 1 from users where name=?', (name,)).fetchone():
                    i += 1; name = f'{base}_{i}'
                salt, h = hashpw(secrets.token_hex(16))
                c.execute("insert into users(name,salt,hash,role,email,status,points,created_at) values(?,?,?,'user',?,'active',0,datetime('now'))", (name, salt, h, str(info.get('email') or '')))
                c.execute("insert into oauth_identities values(?,?,?,?,datetime('now'))", (prov_name, subject, name, str(info.get('email') or '')))
            urow = c.execute('select status from users where name=?', (name,)).fetchone()
            if not urow or (urow['status'] or 'active') != 'active':
                audit(c, name, 'oauth.login.blocked', prov_name); c.commit()
                return self.sendj({'error': '账号已被停用，请联系管理员'}, 403)
            tok2 = secrets.token_hex(32)
            c.execute('insert into sessions values(?,?,?)', (tok2, name, int(time.time()) + 7*86400))
            audit(c, name, 'oauth.login', prov_name); c.commit()
            self.send_response(302); self.send_header('Location', '/')
            self.send_header('Set-Cookie', self.session_cookie(tok2))
            self.end_headers(); return
        if p == '/reset-password':
            return self.sendf(os.path.join(ROOT, 'public', 'reset-password.html'))
        if p == '/verify-email':
            return self.sendf(os.path.join(ROOT, 'public', 'verify-email.html'))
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
            u = self.user_row(c)
            if not u: return self.sendj({'user': None, 'role': 'guest', 'label': ROLE_LABELS['guest'], 'level': 0,
                                         'permissions': PERMISSIONS['guest']})
            return self.sendj({'user': u['name'], 'role': u['role'], 'label': ROLE_LABELS.get(u['role'], u['role']),
                               'level': ROLE_LEVELS.get(u['role'], 0), 'points': u['points'] or 0,
                               'status': u['status'], 'email': u['email'] or '', 'emailVerified': bool(u['email_verified']),
                               'mustChangePassword': bool(u['must_change_password']),
                               'permissions': self.perms_of(c, u['role'])})
        if p == '/api/roles':
            return self.sendj({'levels': ROLE_LEVELS, 'labels': ROLE_LABELS, 'permissions': PERMISSIONS,
                               'points': POINTS, 'memberPoints': MEMBER_POINTS,
                               'upgrade': {'user->member': f'积分>={MEMBER_POINTS} 自动升级',
                                           '->contributor': '投稿审核通过自动升级',
                                           '->editor/admin/super_admin': '管理员人工授予'}})
        if p == '/api/comments':
            slug = q.get('slug', [''])[0][:80]
            if not slug: return self.sendj({'error': 'slug required'}, 400)
            rows = [dict(r) for r in c.execute(
                "select id,user,slug,body,created from comments where slug=? and status='visible' order by id desc limit 100", (slug,))]
            return self.sendj(rows)
        if p == '/api/me/export':
            u = self.require(c)
            if not u: return
            me = c.execute('select name,email,role,status,points,created_at,last_login_at from users where name=?', (u['name'],)).fetchone()
            data = {'profile': dict(me),
                    'favorites': [dict(r) for r in c.execute('select slug,created from favorites where user=?', (u['name'],))],
                    'ratings': [dict(r) for r in c.execute('select slug,score,created from ratings where user=?', (u['name'],))],
                    'comments': [dict(r) for r in c.execute('select id,slug,body,status,created from comments where user=?', (u['name'],))],
                    'submissions': [dict(r) for r in c.execute('select id,title,slug,status,created from submissions where user=?', (u['name'],))]}
            audit(c, u['name'], 'me.export', u['name']); c.commit()
            return self.sendj(data, headers={'Content-Disposition': 'attachment; filename="my-data.json"'})
        if p == '/api/submissions':
            u = self.require(c, 'submission.create')
            if not u: return
            if self.can(c, 'submission.review'):
                rows = [dict(r) for r in c.execute('select * from submissions order by id desc limit 100')]
            else:
                rows = [dict(r) for r in c.execute('select * from submissions where user=? order by id desc', (u['name'],))]
            return self.sendj(rows)
        if p.startswith('/api/pages/') and p.endswith('/draft'):
            if not self.require(c, 'audit.read'): return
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
            if q.get('all'):  # 含草稿的全量列表限 editor+(content.update); 普通用户/匿名只能看已发布(不带 all)
                if not self.require(c, 'content.update'): return
                return self.sendj([dict(r) for r in c.execute('select * from posts order by id desc')])
            return self.sendj(published_posts(c))
        if p.startswith('/api/posts/'):
            r = c.execute('select * from posts where id=?', (p.split('/')[-1],)).fetchone()
            if not r: return self.sendj({'error': 'not found'}, 404)
            if r['status'] != 'published' or (r['publish_at'] and r['publish_at'] > c.execute("select datetime('now')").fetchone()[0]):  # 草稿/归档/定时未发布仅 content.update 可读, 与 ?all=1 同口径(posts 无 author 列)
                if not self.require(c, 'content.update'): return
            return self.sendj(dict(r))
        if p == '/api/impact':
            return self.sendj(impact(c, q.get('node', ['theme.primary'])[0]))
        if p == '/api/deps':
            edges = build_graph(c)
            return self.sendj({'edges': [{'src': s, 'dst': d, 'type': t} for s, d, t in edges], 'cycle': find_cycle(edges)})
        if p == '/api/events':
            if not self.require(c, 'audit.read'): return
            return self.sendj([dict(r) for r in c.execute('select * from outbox_events order by id desc limit 100')])
        if p == '/api/audit':
            if not self.require(c, 'audit.read'): return
            return self.sendj([dict(r) for r in c.execute('select * from audit_logs order by id desc limit 100')])
        if p == '/api/changes':
            if not self.require(c, 'audit.read'): return
            return self.sendj([dict(r) for r in c.execute('select * from change_records order by id desc limit 100')])
        if p == '/api/users':
            if not self.require(c, 'user.manage'): return
            return self.sendj([dict(r) for r in c.execute(
                'select name,email,role,status,points,created_at,last_login_at from users order by name')])
        if p == '/api/versions':
            if not self.require(c, 'audit.read'): return
            return self.sendj([dict(r) for r in c.execute('select id,note,created from versions order by id desc')])
        if p == '/api/cache':  # 运维信息, public/ 无调用方, 限 editor+(audit.read)
            if not self.require(c, 'audit.read'): return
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
        if p == '/roles': return self.sendf(os.path.join(ROOT, 'public', 'roles.html'))
        if p == '/privacy': return self.sendf(os.path.join(ROOT, 'public', 'privacy.html'))
        if p == '/change-password':
            if not self.user_row(c):
                self.send_response(302); self.send_header('Location', '/login'); self.end_headers(); return
            return self.sendf(os.path.join(ROOT, 'public', 'change-password.html'))
        if p in ('/admin', '/editor'):
            u = self.user_row(c)
            if not u:
                self.send_response(302); self.send_header('Location', '/login'); self.end_headers(); return
            if u['must_change_password']:
                self.send_response(302); self.send_header('Location', '/change-password'); self.end_headers(); return
            if ROLE_LEVELS.get(u['role'], 0) < ROLE_LEVELS['editor']:
                return self.sendhtml(shell(c, resolved_config(c),
                    '<h1>权限不足</h1><p>管理后台需编辑(editor)及以上等级。查看分级与升级路径：<a href="/roles">用户分级</a></p>'), 403)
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
                resolved_config(c)  # 先算resolved再commit, 崩溃不落库 (Day4)
                c.commit(); return self.sendj({'ok': True, 'site': get_site(c), 'changedPaths': [x['path'] for x in diff]})
            if p.startswith('/api/config/'):
                u = self.guard_write(c, 'config.update')
                if not u: return
                scope = unquote(p[len('/api/config/'):]); d = self.body()
                c.execute("insert or replace into config_layers(scope,key,value,version) values(?,'site',?,1)",
                          (scope, json.dumps(d, ensure_ascii=False)))
                record_change(c, 'A', f'config:{scope}', u['name']); audit(c, u['name'], 'config.layer', scope)
                resolved = resolved_config(c, scope[5:] if scope.startswith('page:') else None)  # 先算再commit (Day4)
                c.commit(); return self.sendj({'ok': True, 'resolved': resolved})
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
            if p == '/api/analytics/event':
                raw_len = self.content_length(4096) if False else self.content_length()
                if raw_len > 4096: return self.sendj({'error': 'payload too large'}, 413)
                d = self.body()
                try:
                    analytics_mod.record_event(str(d.get('event','page_view'))[:64], slug=d.get('slug'), path=d.get('path'),
                        referrer=d.get('referrer'), ip=self.client_address[0],
                        user_agent=self.headers.get('User-Agent',''), props=d.get('props'), db=c)
                except ValueError as e:
                    return self.sendj({'error': str(e)}, 400)
                c.commit(); return self.sendj({'ok': True})
            if p == '/api/register':
                if not oauth_mod.password_login_allowed(): return self.sendj({'error': 'forced oauth: password registration disabled'}, 403)
                ip = self.client_address[0]; now = int(time.time()); d = self.body()
                if d.get('website'): return self.sendj({'error': '注册被拒绝'}, 400)  # 蜜罐
                c.execute('delete from auth_attempts where ts<?', (now - 3600,))
                if c.execute("select count(*) from auth_attempts where ip=? and action='register'", (ip,)).fetchone()[0] >= 5:
                    return self.sendj({'error': '注册尝试过多，1小时后再试'}, 429)
                name = str(d.get('name', '')).strip(); email = str(d.get('email', '')).strip().lower(); pw = str(d.get('password', ''))
                if not re.fullmatch(r'[A-Za-z0-9_\-]{3,32}', name): return self.sendj({'error': '用户名需3-32位字母/数字/下划线'}, 400)
                if email and not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email): return self.sendj({'error': '邮箱格式不正确'}, 400)
                if len(pw) < 8 or not re.search(r'[A-Za-z]', pw) or not re.search(r'\d', pw):
                    return self.sendj({'error': '密码需至少8位且含字母和数字'}, 400)
                if c.execute('select 1 from users where name=?', (name,)).fetchone():
                    return self.sendj({'error': '用户名已存在'}, 409)
                if email and c.execute('select 1 from users where email=?', (email,)).fetchone():
                    return self.sendj({'error': '邮箱已注册'}, 409)
                c.execute('insert into auth_attempts values(?,?,?)', (ip, 'register', now))
                salt, h = hashpw(pw)
                c.execute("insert into users(name,salt,hash,role,email,status,points,created_at) values(?,?,?,'user',?,'active',0,datetime('now'))",
                          (name, salt, h, email))
                tok = secrets.token_hex(32)
                c.execute('insert into sessions values(?,?,?)', (tok, name, now + 7 * 86400))
                audit(c, name, 'register', ip)
                if email:
                    vtok = secrets.token_hex(32)
                    c.execute("insert into email_verifications values(?,?,?,?,0,datetime('now'))",
                              (hashlib.sha256(vtok.encode()).hexdigest(), name, email, now + 86400))
                    r = send_email_verification(email, name, vtok)
                    c.execute("insert into mail_log(kind,recipient,mode,sent,created) values('email_verify',?,?,?,datetime('now'))",
                              (email, r['mode'], 1 if r['sent'] else 0))
                    r = send_welcome(email, name)
                    c.execute("insert into mail_log(kind,recipient,mode,sent,created) values('welcome',?,?,?,datetime('now'))",
                              (email, r['mode'], 1 if r['sent'] else 0))
                c.commit()
                return self.sendj({'ok': True, 'user': name, 'role': 'user', 'label': ROLE_LABELS['user']}, headers={
                    'Set-Cookie': self.session_cookie(tok)})
            if p == '/api/login':
                if not oauth_mod.password_login_allowed(): return self.sendj({'error': 'forced oauth: password login disabled'}, 403)
                ip = self.client_address[0]; now = int(time.time())
                c.execute('delete from login_attempts where ts<?', (now - 300,))
                n = c.execute('select count(*) from login_attempts where ip=?', (ip,)).fetchone()[0]
                if n >= 10: return self.sendj({'error': '登录尝试过多，5分钟后再试'}, 429)
                d = self.body(); r = c.execute('select * from users where name=?', (d.get('name', ''),)).fetchone()
                if not r or hashpw(d.get('password', ''), r['salt'])[1] != r['hash']:
                    c.execute('insert into login_attempts values(?,?)', (ip, now)); c.commit()
                    return self.sendj({'error': '账号或密码错误'}, 401)
                if (r['status'] or 'active') != 'active':
                    audit(c, r['name'], 'login.blocked', r['status']); c.commit()
                    return self.sendj({'error': '账号已被停用，请联系管理员'}, 403)
                c.execute("update users set last_login_at=datetime('now') where name=?", (r['name'],))
                tok = secrets.token_hex(32); csrf = secrets.token_hex(16)
                c.execute('insert into sessions values(?,?,?)', (tok, r['name'], now + 7 * 86400))
                audit(c, r['name'], 'login', ip); c.commit()
                return self.sendj({'ok': True, 'user': r['name'], 'role': r['role'],
                                   'mustChangePassword': bool(r['must_change_password'])}, headers={
                    'Set-Cookie': self.session_cookie(tok)})
            if p == '/api/email/verify':
                d = self.body(); token = str(d.get('token', ''))
                th = hashlib.sha256(token.encode()).hexdigest()
                row = c.execute('select name,email,expires,used from email_verifications where token_hash=?', (th,)).fetchone()
                if not row or row['used'] or row['expires'] < int(time.time()):
                    return self.sendj({'error': '验证链接无效或已过期，请重新发送'}, 400)
                c.execute('update users set email_verified=1 where name=? and email=?', (row['name'], row['email']))
                c.execute('update email_verifications set used=1 where token_hash=?', (th,))
                audit(c, row['name'], 'email.verify', row['email']); c.commit()
                return self.sendj({'ok': True, 'message': '邮箱验证成功'})
            if p == '/api/email/resend':
                ip = self.client_address[0]; now = int(time.time()); d = self.body()
                c.execute('delete from auth_attempts where ts<?', (now - 3600,))
                if c.execute("select count(*) from auth_attempts where ip=? and action='email_resend'", (ip,)).fetchone()[0] >= 5:
                    return self.sendj({'error': '请求过多，1小时后再试'}, 429)
                c.execute('insert into auth_attempts values(?,?,?)', (ip, 'email_resend', now))
                email = str(d.get('email', '')).strip().lower()
                row = c.execute('select name,email,email_verified,status from users where email=?', (email,)).fetchone() if email else None
                # 防枚举: 恒返回 ok; 仅未验证且 active 才真发
                if row and not row['email_verified'] and (row['status'] or 'active') == 'active':
                    vtok = secrets.token_hex(32)
                    c.execute('delete from email_verifications where name=?', (row['name'],))
                    c.execute("insert into email_verifications values(?,?,?,?,0,datetime('now'))",
                              (hashlib.sha256(vtok.encode()).hexdigest(), row['name'], email, now + 86400))
                    r = send_email_verification(email, row['name'], vtok)
                    c.execute("insert into mail_log(kind,recipient,mode,sent,created) values('email_verify',?,?,?,datetime('now'))",
                              (email, r['mode'], 1 if r['sent'] else 0))
                    audit(c, row['name'], 'email.resend', ip, r['mode']); c.commit()
                    out = {'ok': True, 'message': '如果邮箱待验证，验证链接已发送（24小时内有效）'}
                    if os.environ.get('SITE_DEV_MAIL') == '1' and not r['sent']:
                        out['devToken'] = vtok
                    return self.sendj(out)
                c.commit()
                return self.sendj({'ok': True, 'message': '如果邮箱待验证，验证链接已发送（24小时内有效）'})
            if p == '/api/password/forgot':
                ip = self.client_address[0]; now = int(time.time()); d = self.body()
                c.execute('delete from auth_attempts where ts<?', (now - 3600,))
                if c.execute("select count(*) from auth_attempts where ip=? and action='forgot'", (ip,)).fetchone()[0] >= 5:
                    return self.sendj({'error': '请求过多，1小时后再试'}, 429)
                c.execute('insert into auth_attempts values(?,?,?)', (ip, 'forgot', now))
                name = str(d.get('name', '')).strip(); email = str(d.get('email', '')).strip().lower()
                row = c.execute('select name,email,status from users where name=?', (name,)).fetchone() if name else \
                    c.execute('select name,email,status from users where email=?', (email,)).fetchone()
                # 防账号枚举: 无论账号/邮箱是否存在都返回同样 ok; 仅匹配且 active 才真发
                if row and row['email'] and (not email or email == row['email']) and (row['status'] or 'active') == 'active':
                    token = secrets.token_urlsafe(32)
                    c.execute('delete from password_resets where name=?', (row['name'],))
                    c.execute("insert into password_resets values(?,?,?,0,datetime('now'))",
                              (hashlib.sha256(token.encode()).hexdigest(), row['name'], now + 1800))
                    r = send_password_reset(row['email'], row['name'], token)
                    c.execute("insert into mail_log(kind,recipient,mode,sent,created) values('password_reset',?,?,?,datetime('now'))",
                              (row['email'], r['mode'], 1 if r['sent'] else 0))
                    audit(c, row['name'], 'password.forgot', ip, r['mode'])
                    c.commit()
                    out = {'ok': True, 'message': '如果账号与邮箱匹配，重置链接已发送（30分钟内有效）'}
                    if os.environ.get('SITE_DEV_MAIL') == '1' and not r['sent']:
                        out['devToken'] = token  # 仅开发模式: 无 SMTP 时终端/接口可见, 生产勿开
                    return self.sendj(out)
                c.commit()
                return self.sendj({'ok': True, 'message': '如果账号与邮箱匹配，重置链接已发送（30分钟内有效）'})
            if p == '/api/password/reset':
                d = self.body(); token = str(d.get('token', '')); pw = str(d.get('password', ''))
                if len(pw) < 8 or not re.search(r'[A-Za-z]', pw) or not re.search(r'\d', pw):
                    return self.sendj({'error': '密码需至少8位且含字母和数字'}, 400)
                if pw == DEFAULT_ADMIN_PASSWORD:
                    return self.sendj({'error': '不能使用默认密码'}, 400)
                th = hashlib.sha256(token.encode()).hexdigest()
                row = c.execute('select name,expires,used from password_resets where token_hash=?', (th,)).fetchone()
                if not row or row['used'] or row['expires'] < int(time.time()):
                    return self.sendj({'error': '重置链接无效或已过期，请重新申请'}, 400)
                salt, h = hashpw(pw)
                c.execute('update users set salt=?,hash=?,must_change_password=0 where name=?', (salt, h, row['name']))
                c.execute('update password_resets set used=1 where token_hash=?', (th,))
                c.execute('delete from sessions where name=?', (row['name'],))  # 重置后旧会话全失效
                audit(c, row['name'], 'password.reset', row['name']); c.commit()
                return self.sendj({'ok': True, 'message': '密码已重置，请重新登录'})
            if p == '/api/deps/check':
                d = self.body(); raw_edges = d.get('edges', [])
                if not isinstance(raw_edges, list) or len(raw_edges) > 5000: return self.sendj({'error': 'edges limit 5000'}, 400)
                edges = [(str(e['src'])[:200], str(e['dst'])[:200], str(e.get('type', 'ref'))[:50]) for e in raw_edges if isinstance(e, dict) and 'src' in e and 'dst' in e]
                return self.sendj({'cycle': find_cycle(edges)})
            # all remaining writes: auth + CSRF (csrf cookie issued below via /api/csrf)
            perm = {'/api/upload': 'media.upload', '/api/posts': 'content.update', '/api/publish': 'release.publish',
                    '/api/export': 'release.publish', '/api/backup': 'release.publish',
                    '/api/favorites': 'template.favorite', '/api/ratings': 'template.rating',
                    '/api/submissions': 'submission.create', '/api/comments': 'comment.create'}.get(p, 'content.update')
            if p.startswith('/api/submissions/') and p.endswith('/review'): perm = 'submission.review'
            if p.startswith('/api/users/') and p.endswith('/status'): perm = 'user.manage'
            if p.startswith('/api/components/'): perm = 'page.update'
            if p.startswith('/api/users') or p in ('/api/password', '/api/me/delete'): perm = None
            if p.startswith('/api/comments/') and p.endswith('/moderate'): perm = 'comment.moderate'
            u = self.guard_write(c, perm)
            if not u: return
            if p == '/api/logout':
                tok = self.session_token()
                if tok: c.execute('delete from sessions where token=?', (tok,)); c.commit()
                return self.sendj({'ok': True}, headers={'Set-Cookie': self.session_cookie('', 0)})
            if p == '/api/password':
                d = self.body(); pw = str(d.get('password', ''))
                old = str(d.get('oldPassword') or d.get('currentPassword') or d.get('old_password') or '')
                row = c.execute('select salt,hash from users where name=?', (u['name'],)).fetchone()
                if not row or not old or hashpw(old, row['salt'])[1] != row['hash']:
                    return self.sendj({'error': '旧密码不正确'}, 401)
                if pw == DEFAULT_ADMIN_PASSWORD:
                    return self.sendj({'error': '不能使用默认密码，请设置新密码'}, 400)
                if len(pw) < 8 or not re.search(r'[A-Za-z]', pw) or not re.search(r'\d', pw):
                    return self.sendj({'error': '密码需至少8位且含字母和数字'}, 400)  # 与注册同规则
                salt, h = hashpw(pw)
                c.execute('update users set salt=?,hash=?,must_change_password=0 where name=?', (salt, h, u['name']))
                # 吊销其他 session(保留当前), 防被盗 session 在改密后继续有效
                cur = c.execute('delete from sessions where name=? and token!=?', (u['name'], self.cookie('session') or ''))
                audit(c, u['name'], 'password.change', u['name'], f'revokedSessions={cur.rowcount}'); c.commit()
                return self.sendj({'ok': True, 'mustChangePassword': False, 'revokedSessions': cur.rowcount})
            if p == '/api/users':
                if not self.can(c, 'user.manage'): return self.sendj({'error': 'forbidden'}, 403)
                d = self.body()
                if d.get('role') not in ROLE_LEVELS or d.get('role') == 'guest':
                    return self.sendj({'error': 'bad role'}, 400)
                if d['role'] in ('admin', 'super_admin') and u['role'] != 'super_admin':
                    return self.sendj({'error': '只有超级管理员可授予管理员/超级管理员'}, 403)
                if d['name'] == u['name'] and d['role'] != u['role']:
                    return self.sendj({'error': '不能修改自己的角色'}, 400)
                existing = c.execute('select role from users where name=?', (d['name'],)).fetchone()
                if existing and existing['role'] == 'super_admin' and u['role'] != 'super_admin':
                    # upsert 同时改角色与重置密码: 普通 admin 对现有 super_admin 一律拒绝(防降级+防重置密码接管)
                    return self.sendj({'error': '只有超级管理员可修改超级管理员账号'}, 403)
                if existing and existing['role'] == 'super_admin' and d['role'] != 'super_admin':
                    n = c.execute("select count(*) from users where role='super_admin'").fetchone()[0]
                    if n <= 1: return self.sendj({'error': '不能降级最后一个超级管理员'}, 400)
                salt, h = hashpw(d['password'])
                must = 1 if d.get('mustChangePassword') else 0
                c.execute('''insert into users(name,salt,hash,role,must_change_password,created_at) values(?,?,?,?,?,datetime('now'))
                             on conflict(name) do update set salt=excluded.salt,hash=excluded.hash,role=excluded.role,
                             must_change_password=excluded.must_change_password''',
                          (d['name'], salt, h, d['role'], must))
                revoked = 0
                if existing:  # 管理员重置密码/改角色: 吊销目标全部旧会话, 与自助改密/邮件重置同口径
                    revoked = c.execute('delete from sessions where name=?', (d['name'],)).rowcount
                audit(c, u['name'], 'user.upsert', d['name'], f"{d['role']} revokedSessions={revoked}"); c.commit()
                return self.sendj({'ok': True, 'name': d['name'], 'role': d['role'], 'mustChangePassword': bool(must), 'revokedSessions': revoked})
            if p == '/api/comments':
                d = self.body(); slug = str(d.get('slug', '')).strip()[:80]; text = str(d.get('body', '')).strip()
                if d.get('website'): return self.sendj({'error': '评论被拒绝'}, 400)
                if not slug or not (1 <= len(text) <= 1000):
                    return self.sendj({'error': 'slug 必填，评论需 1-1000 字'}, 400)
                n = c.execute("select count(*) from comments where user=? and created>datetime('now','-1 hour')", (u['name'],)).fetchone()[0]
                if n >= 20: return self.sendj({'error': '评论太频繁，1小时后再试'}, 429)
                cur = c.execute("insert into comments(user,slug,body,status,created) values(?,?,?,'visible',datetime('now'))",
                                (u['name'], slug, text))
                audit(c, u['name'], 'comment.create', slug); c.commit()
                return self.sendj({'ok': True, 'id': cur.lastrowid, 'status': 'visible'})
            if p.startswith('/api/comments/') and p.endswith('/moderate'):
                cid = p.split('/')[-2]; d = self.body(); status = d.get('status')
                if status not in ('visible', 'hidden'): return self.sendj({'error': 'bad status'}, 400)
                cur = c.execute('update comments set status=? where id=?', (status, cid))
                if not cur.rowcount: return self.sendj({'error': '评论不存在'}, 404)
                audit(c, u['name'], 'comment.moderate', cid, status); c.commit()
                return self.sendj({'ok': True, 'id': int(cid), 'status': status})
            if p == '/api/me/delete':
                d = self.body()
                if u['role'] == 'super_admin':
                    n = c.execute("select count(*) from users where role='super_admin'").fetchone()[0]
                    if n <= 1: return self.sendj({'error': '最后一个超级管理员不能自助删除，请先授予他人'}, 400)
                row = c.execute('select salt,hash from users where name=?', (u['name'],)).fetchone()
                if not row or hashpw(str(d.get('password', '')), row['salt'])[1] != row['hash']:
                    return self.sendj({'error': '密码不正确'}, 401)
                for tbl in ('favorites', 'ratings', 'comments', 'submissions', 'sessions'):
                    c.execute(f'delete from {tbl} where {"name" if tbl=="sessions" else "user"}=?', (u['name'],))
                c.execute('delete from users where name=?', (u['name'],))
                audit(c, u['name'], 'me.delete', u['name']); c.commit()
                return self.sendj({'ok': True}, headers={'Set-Cookie': self.session_cookie('', 0)})
            if p == '/api/favorites':
                d = self.body(); slug = str(d.get('slug', ''))[:80]
                if not slug: return self.sendj({'error': 'slug required'}, 400)
                if not self.valid_template_slug(slug): return self.sendj({'error': '模板不存在'}, 400)
                # BEGIN IMMEDIATE 串行化查+写+奖扣, 防并发 PK 冲突断连/错账 (Day2 H4)
                c.execute('BEGIN IMMEDIATE')
                try:
                    if c.execute('select 1 from favorites where user=? and slug=?', (u['name'], slug)).fetchone():
                        c.execute('delete from favorites where user=? and slug=?', (u['name'], slug))
                        pts, dem = self.deduct(c, u['name'], POINTS['favorite'], f'unfavorite:{slug}'); c.commit()
                        return self.sendj({'ok': True, 'favorited': False, 'points': pts, 'demoted': dem})
                    cur = c.execute("insert or ignore into favorites values(?,?,datetime('now'))", (u['name'], slug))
                    if cur.rowcount != 1:  # 并发已收藏: 不重复发奖, 返回当前态
                        c.commit(); return self.sendj({'ok': True, 'favorited': True, 'points': u['points'] or 0, 'promoted': None})
                    pts, prom = self.award(c, u['name'], POINTS['favorite'], f'favorite:{slug}'); c.commit()
                    return self.sendj({'ok': True, 'favorited': True, 'points': pts, 'promoted': prom})
                except Exception:
                    c.rollback(); raise
            if p == '/api/ratings':
                d = self.body(); slug = str(d.get('slug', ''))[:80]; score = d.get('score')
                if not slug or type(score) is not int or score not in (1, 2, 3, 4, 5): return self.sendj({'error': 'score 1-5'}, 400)
                if not self.valid_template_slug(slug): return self.sendj({'error': '模板不存在'}, 400)
                # 原子首次判定: insert-or-ignore 的 rowcount 决定是否发奖, 并发同 slug 只奖一次 (Day2 H1)
                c.execute('BEGIN IMMEDIATE')
                try:
                    cur = c.execute("insert or ignore into ratings values(?,?,?,datetime('now'))", (u['name'], slug, score))
                    first = cur.rowcount == 1
                    if not first:
                        c.execute('update ratings set score=? where user=? and slug=?', (score, u['name'], slug))
                    pts, prom = (self.award(c, u['name'], POINTS['rating'], f'rating:{slug}') if first else (u['points'] or 0, None))
                    c.commit(); return self.sendj({'ok': True, 'points': pts, 'promoted': prom})
                except Exception:
                    c.rollback(); raise
            if p == '/api/submissions':
                d = self.body(); title = str(d.get('title', '')).strip()[:120]; slug = str(d.get('slug', '')).strip()[:80]
                if not title or not re.fullmatch(r'[a-z0-9\-]{2,80}', slug):
                    return self.sendj({'error': '标题必填，slug 需小写字母/数字/连字符'}, 400)
                cur = c.execute("insert into submissions(user,title,slug,created) values(?,?,?,datetime('now'))",
                                (u['name'], title, slug))
                audit(c, u['name'], 'submission.create', slug); c.commit()
                return self.sendj({'ok': True, 'id': cur.lastrowid, 'status': 'pending'})
            if p.startswith('/api/submissions/') and p.endswith('/review'):
                sid = p.split('/')[-2]; d = self.body(); approve = bool(d.get('approve'))
                r = c.execute('select * from submissions where id=?', (sid,)).fetchone()
                if not r: return self.sendj({'error': '投稿不存在或已审核'}, 404)
                # 条件更新原子抢占 pending: 并发 approve 只过一次、只奖一次 (Day2 H3)
                cur = c.execute("update submissions set status=?,reviewed_by=? where id=? and status='pending'",
                                ('approved' if approve else 'rejected', u['name'], sid))
                if cur.rowcount != 1:
                    c.rollback(); return self.sendj({'error': '投稿不存在或已审核'}, 404)
                prom = None
                if approve:
                    _, prom = self.award(c, r['user'], POINTS['submission_approved'], f'submission:{r["slug"]}')
                    author = c.execute('select role from users where name=?', (r['user'],)).fetchone()
                    if author and ROLE_LEVELS.get(author['role'], 0) < ROLE_LEVELS['contributor']:
                        c.execute("update users set role='contributor' where name=?", (r['user'],)); prom = 'contributor'
                audit(c, u['name'], 'submission.review', sid, 'approved' if approve else 'rejected'); c.commit()
                return self.sendj({'ok': True, 'status': 'approved' if approve else 'rejected', 'authorPromoted': prom})
            if p.startswith('/api/users/') and p.endswith('/status'):
                target = unquote(p.split('/')[-2]); d = self.body(); status = d.get('status')
                if status not in ('active', 'suspended', 'banned'): return self.sendj({'error': 'bad status'}, 400)
                if target == u['name']: return self.sendj({'error': '不能停用自己'}, 400)
                t = c.execute('select role from users where name=?', (target,)).fetchone()
                if not t: return self.sendj({'error': '用户不存在'}, 404)
                if t['role'] == 'super_admin' and u['role'] != 'super_admin':
                    return self.sendj({'error': '只有超级管理员可操作超级管理员'}, 403)
                c.execute('update users set status=? where name=?', (status, target))
                if status != 'active': c.execute('delete from sessions where name=?', (target,))
                audit(c, u['name'], 'user.status', target, status); c.commit()
                return self.sendj({'ok': True, 'name': target, 'status': status})
            if p == '/api/upload':
                return self._upload(c, u)
            d = self.body() if self.content_length() else {}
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
        n = self.content_length(MAXUP + 65536)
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
            u = self.guard_write(c, 'content.delete')  # 与权限矩阵一致: 删除仅 admin+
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
    host = os.environ.get('HOST', '127.0.0.1')  # Docker 内设 HOST=0.0.0.0 才能映射端口
    print(f'http://{host}:{port}')
    ThreadingHTTPServer((host, port), H).serve_forever()
