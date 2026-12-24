import sqlite3, os, json, hashlib, secrets, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.environ.get('SITE_DB', os.path.join(ROOT, 'data', 'site.db'))
UP = os.path.join(ROOT, 'uploads'); DIST = os.path.join(ROOT, 'dist')
os.makedirs(os.path.dirname(DB), exist_ok=True); os.makedirs(UP, exist_ok=True)

def db():
    c = sqlite3.connect(DB, timeout=10); c.row_factory = sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON'); c.execute('PRAGMA journal_mode=WAL')
    return c

def hashpw(pw, salt=None):
    salt = salt or secrets.token_hex(16)
    return salt, hashlib.pbkdf2_hmac('sha256', pw.encode(), bytes.fromhex(salt), 200000).hex()

def _cols(c, t): return {r[1] for r in c.execute(f'PRAGMA table_info({t})')}
def _add(c, t, col, decl):
    if col not in _cols(c, t): c.execute(f'ALTER TABLE {t} ADD COLUMN {col} {decl}')

# ---- Stage 2: migration manager, checksum, idempotent, transactional ----
MIGRATIONS = []
def migration(version, name):
    def deco(fn): MIGRATIONS.append((version, name, fn)); return fn
    return deco

@migration(1, 'base-tables')
def m1(c):
    c.executescript("""CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY,v TEXT);
    CREATE TABLE IF NOT EXISTS pages(slug TEXT PRIMARY KEY,title TEXT,schema TEXT,updated TEXT);
    CREATE TABLE IF NOT EXISTS posts(id INTEGER PRIMARY KEY,title TEXT,body TEXT,cover TEXT,created TEXT);
    CREATE TABLE IF NOT EXISTS versions(id INTEGER PRIMARY KEY,note TEXT,snapshot TEXT,created TEXT);
    CREATE TABLE IF NOT EXISTS users(name TEXT PRIMARY KEY,salt TEXT,hash TEXT);
    CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,name TEXT,expires INTEGER);""")

@migration(2, 'four-versions-optimistic-lock')
def m2(c):
    _add(c,'pages','schema_version','INTEGER DEFAULT 1'); _add(c,'pages','document_version','INTEGER DEFAULT 1')
    _add(c,'pages','component_version','TEXT DEFAULT ""')
    _add(c,'settings','version','INTEGER DEFAULT 1')
    _add(c,'posts','status',"TEXT DEFAULT 'published'"); _add(c,'posts','publish_at','TEXT')
    _add(c,'posts','version','INTEGER DEFAULT 1')
    _add(c,'users','role',"TEXT DEFAULT 'admin'")
    _add(c,'versions','manifest','TEXT')

@migration(3, 'config-tokens-rbac-audit-events')
def m3(c):
    c.executescript("""CREATE TABLE IF NOT EXISTS config_layers(scope TEXT,key TEXT,value TEXT,version INTEGER DEFAULT 1,PRIMARY KEY(scope,key));
    CREATE TABLE IF NOT EXISTS design_tokens(name TEXT,layer TEXT,category TEXT,value TEXT,theme TEXT DEFAULT 'default',version INTEGER DEFAULT 1,PRIMARY KEY(name,theme));
    CREATE TABLE IF NOT EXISTS role_permissions(role TEXT,permission TEXT,PRIMARY KEY(role,permission));
    CREATE TABLE IF NOT EXISTS audit_logs(id INTEGER PRIMARY KEY,actor TEXT,action TEXT,resource TEXT,detail TEXT,created TEXT);
    CREATE TABLE IF NOT EXISTS outbox_events(id INTEGER PRIMARY KEY,type TEXT,payload TEXT,status TEXT DEFAULT 'pending',created TEXT,dispatched TEXT);
    CREATE TABLE IF NOT EXISTS change_records(id INTEGER PRIMARY KEY,kind TEXT,resource TEXT,actor TEXT,detail TEXT,created TEXT);
    CREATE TABLE IF NOT EXISTS drafts(slug TEXT PRIMARY KEY,schema TEXT,actor TEXT,updated TEXT);
    CREATE TABLE IF NOT EXISTS login_attempts(ip TEXT,ts INTEGER);
    CREATE TABLE IF NOT EXISTS render_cache(key TEXT PRIMARY KEY,fingerprint TEXT,html TEXT,created TEXT);
    CREATE TABLE IF NOT EXISTS releases(id INTEGER PRIMARY KEY,manifest TEXT,path TEXT,created TEXT);
    CREATE TABLE IF NOT EXISTS component_defs(name TEXT PRIMARY KEY,manifest TEXT,version TEXT,built_hash TEXT,updated TEXT);
    CREATE INDEX IF NOT EXISTS idx_audit_created ON audit_logs(created);
    CREATE INDEX IF NOT EXISTS idx_posts_status ON posts(status,publish_at);""")

def migrate(c):
    c.execute("""CREATE TABLE IF NOT EXISTS schema_migrations(version INTEGER PRIMARY KEY,name TEXT,checksum TEXT,applied_at TEXT,status TEXT)""")
    applied = {r['version']: r['checksum'] for r in c.execute('select * from schema_migrations')}
    for version, name, fn in sorted(MIGRATIONS):
        chk = hashlib.sha256(f'{version}:{name}'.encode()).hexdigest()[:16]
        if version in applied:
            assert applied[version] == chk, f'migration {version} checksum mismatch'
            continue
        try:
            c.execute('BEGIN'); fn(c)
            c.execute("insert into schema_migrations values(?,?,?,datetime('now'),'applied')", (version, name, chk))
            c.commit()
        except Exception:
            c.rollback(); raise
    return [r['version'] for r in c.execute('select version from schema_migrations order by version')]

DEFAULT_SITE = {"logoText":"MySite","logoImage":"","nav":[{"label":"首页","href":"/"},{"label":"文章","href":"/list"},{"label":"后台","href":"/admin"}],
 "footer":"© 2026 MySite · 页脚可在后台修改","theme":{"primary":"#2563eb","bg":"#ffffff","text":"#111827","accent":"#f59e0b"},
 "font":{"family":"system-ui,sans-serif","size":16,"weight":400,"lineHeight":1.6},
 "layout":{"maxWidth":1100,"spacing":24,"radius":12,"imageWidth":640,"imageRadius":12}}
DEFAULT_PAGE = {"slug":"home","title":"首页","blocks":[
 {"id":"b1","type":"hero","props":{"title":"完整网站模板","subtitle":"后台改 logo、主题、字体、页面结构，即时生效","color":"token:color.brand.primary","align":"center","fontSize":40,"spacing":24},
  "children":[{"id":"c1","type":"button","props":{"text":"进入管理后台","href":"/admin","color":"token:color.brand.primary","fontSize":16,"spacing":10}},
              {"id":"c2","type":"text","props":{"text":"组件级拖拽：按钮与文本可排序、增删、改属性","color":"#374151","fontSize":14,"spacing":8}}]},
 {"id":"b2","type":"text","props":{"title":"页面→区块→组件→元素→属性","body":"结构以 JSON schema 存入 SQLite，拖拽编辑器排序保存后前台立即渲染。","color":"#111827","fontSize":16,"spacing":24},
  "children":[{"id":"c3","type":"image","props":{"src":"","alt":"示例图片","width":640,"spacing":12}}]},
 {"id":"b3","type":"posts","props":{"title":"最新文章","limit":3,"color":"#111827","fontSize":16,"spacing":24},"children":[]}]}
TOKENS = [  # three layers: primitive -> semantic -> component
 ('color.blue.600','primitive','color','#2563eb'),('color.amber.500','primitive','color','#f59e0b'),
 ('color.brand.primary','semantic','color','{color.blue.600}'),('color.brand.accent','semantic','color','{color.amber.500}'),
 ('color.text.default','semantic','color','#111827'),('radius.md','primitive','radius','12px'),
 ('button.bg','component','color','{color.brand.primary}'),('button.radius','component','radius','{radius.md}'),
 ('space.md','primitive','spacing','24px'),('font.size.base','primitive','typography','16px')]
PERMISSIONS = {
 'admin': ['*'],
 'editor': ['content.read','content.update','page.update','config.update','token.update','media.upload','release.publish'],
 'viewer': ['content.read']}
def seed():
    c = db(); migrate(c)
    if not c.execute("select 1 from users where name='admin'").fetchone():
        salt, h = hashpw(os.environ.get('ADMIN_PASSWORD', 'admin123'))
        c.execute("insert into users(name,salt,hash,role) values('admin',?,?,'admin')", (salt, h))
    for role, perms in PERMISSIONS.items():
        for p in perms: c.execute('insert or ignore into role_permissions values(?,?)', (role, p))
    if not c.execute("select 1 from settings where k='site'").fetchone():
        c.execute("insert into settings(k,v,version) values('site',?,1)", (json.dumps(DEFAULT_SITE, ensure_ascii=False),))
        c.execute("insert into pages(slug,title,schema,updated,schema_version,document_version) values('home','首页',?,datetime('now'),1,1)",
                  (json.dumps(DEFAULT_PAGE, ensure_ascii=False),))
        for t, b in [("第一篇文章","详情页示例内容，可在后台增删改。"),("拖拽编辑器说明","在 /editor 拖动区块与组件排序，改属性保存。"),("依赖图影响分析","改主题色后 /api/impact 列出受影响页面与区块。")]:
            c.execute("insert into posts(title,body,cover,created,status) values(?,?,?,datetime('now'),'published')", (t, b, ""))
    for name, layer, cat, val in TOKENS:
        c.execute('insert or ignore into design_tokens(name,layer,category,value) values(?,?,?,?)', (name, layer, cat, val))
    # config layers: system default < website < page override
    c.execute("insert or ignore into config_layers(scope,key,value) values('system','site',?)", (json.dumps(DEFAULT_SITE, ensure_ascii=False),))
    c.commit(); c.close()

def get_site(c):
    r = c.execute("select v,version from settings where k='site'").fetchone()
    s = json.loads(r['v']); s['_version'] = r['version']; return s
def audit(c, actor, action, resource, detail=''):
    c.execute("insert into audit_logs(actor,action,resource,detail,created) values(?,?,?,?,datetime('now'))",
              (actor or '-', action, resource, str(detail)[:500]))
def emit(c, type_, payload):
    c.execute("insert into outbox_events(type,payload,created) values(?,?,datetime('now'))",
              (type_, json.dumps(payload, ensure_ascii=False)))
def record_change(c, kind, resource, actor, detail=''):
    """kind: A config / B page-render / C component-build / D static-export"""
    c.execute("insert into change_records(kind,resource,actor,detail,created) values(?,?,?,?,datetime('now'))",
              (kind, resource, actor or '-', str(detail)[:500]))
    emit(c, f'change.{kind}', {'resource': resource, 'actor': actor})
