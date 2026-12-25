import sqlite3, os, json, hashlib, secrets, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.environ.get('SITE_DB', os.path.join(ROOT, 'data', 'site.db'))
UP = os.path.join(ROOT, 'uploads'); DIST = os.path.join(ROOT, 'dist')
BACKUP_DIR = os.environ.get('SITE_BACKUP_DIR', os.path.join(ROOT, 'backups'))
DEFAULT_ADMIN_PASSWORD = 'admin123'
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

@migration(4, 'user-tiers-registration')
def m4(c):
    _add(c,'users','email',"TEXT DEFAULT ''"); _add(c,'users','status',"TEXT DEFAULT 'active'")
    _add(c,'users','points','INTEGER DEFAULT 0'); _add(c,'users','created_at','TEXT')
    _add(c,'users','last_login_at','TEXT')
    c.executescript("""CREATE TABLE IF NOT EXISTS favorites(user TEXT,slug TEXT,created TEXT,PRIMARY KEY(user,slug));
    CREATE TABLE IF NOT EXISTS ratings(user TEXT,slug TEXT,score INTEGER,created TEXT,PRIMARY KEY(user,slug));
    CREATE TABLE IF NOT EXISTS comments(id INTEGER PRIMARY KEY,user TEXT,slug TEXT,body TEXT,status TEXT DEFAULT 'visible',created TEXT);
    CREATE TABLE IF NOT EXISTS submissions(id INTEGER PRIMARY KEY,user TEXT,title TEXT,slug TEXT,status TEXT DEFAULT 'pending',created TEXT,reviewed_by TEXT);
    CREATE TABLE IF NOT EXISTS auth_attempts(ip TEXT,action TEXT,ts INTEGER);
    CREATE INDEX IF NOT EXISTS idx_submissions_status ON submissions(status,created);
    CREATE INDEX IF NOT EXISTS idx_users_role_status ON users(role,status);""")

@migration(5, 'must-change-password')
def m5(c):
    _add(c,'users','must_change_password','INTEGER DEFAULT 0')

@migration(6, 'password-reset-smtp-optional')
def m6(c):
    # 找回密码: 只存令牌哈希, 一次性+30分钟过期; mail_log 只记发送结果不记正文/令牌
    c.executescript("""CREATE TABLE IF NOT EXISTS password_resets(
        token_hash TEXT PRIMARY KEY, name TEXT, expires INTEGER, used INTEGER DEFAULT 0, created TEXT);
    CREATE TABLE IF NOT EXISTS mail_log(id INTEGER PRIMARY KEY, kind TEXT, recipient TEXT,
        mode TEXT, sent INTEGER, created TEXT);
    CREATE INDEX IF NOT EXISTS idx_resets_name ON password_resets(name,expires);""")

@migration(7, 'email-verification')
def m7(c):
    _add(c,'users','email_verified','INTEGER DEFAULT 0')
    c.executescript("""CREATE TABLE IF NOT EXISTS email_verifications(
        token_hash TEXT PRIMARY KEY, name TEXT, email TEXT, expires INTEGER, used INTEGER DEFAULT 0, created TEXT);
    CREATE INDEX IF NOT EXISTS idx_emailver_name ON email_verifications(name,expires);""")

def backup_db_file(src_path, dest_path):
    """在线一致备份(sqlite3 backup API, WAL 安全)。返回 (dest_path, sha256)。
    同时写 dest_path + '.sha256' 校验文件。源不存在/为空时抛错, 不生成假备份。"""
    if not os.path.exists(src_path) or os.path.getsize(src_path) == 0:
        raise FileNotFoundError(f'源数据库不存在或为空: {src_path}')
    os.makedirs(os.path.dirname(os.path.abspath(dest_path)), exist_ok=True)
    src = sqlite3.connect(f'file:{src_path}?mode=ro', uri=True)
    try:
        dst = sqlite3.connect(dest_path)
        try:
            src.backup(dst)
            dst.execute('PRAGMA journal_mode=DELETE')  # 备份收成单文件, 不留 -wal/-shm
        finally: dst.close()
    finally: src.close()
    chk = sqlite3.connect(f'file:{dest_path}?mode=ro', uri=True)
    try:
        ok = chk.execute('PRAGMA integrity_check').fetchone()[0]
    finally: chk.close()
    if ok != 'ok':
        os.remove(dest_path)
        raise RuntimeError(f'备份完整性检查失败: {ok}')
    h = hashlib.sha256()
    with open(dest_path, 'rb') as f:
        for chunk in iter(lambda: f.read(65536), b''): h.update(chunk)
    digest = h.hexdigest()
    with open(dest_path + '.sha256', 'w') as f: f.write(f'{digest}  {os.path.basename(dest_path)}\n')
    return dest_path, digest

def _pre_migration_backup(c, pending):
    """有待执行迁移且库里已有数据时, 迁移前自动备份; 备份失败抛错中止迁移(fail closed)。
    全新空库(无 users 表)不备份。SITE_SKIP_MIGRATION_BACKUP=1 可跳过(慎用)。"""
    if os.environ.get('SITE_SKIP_MIGRATION_BACKUP') == '1': return None
    if not c.execute("select 1 from sqlite_master where type='table' and name='users'").fetchone():
        return None  # 全新库, 无数据可丢
    cur = max([v for v, _, _ in MIGRATIONS if v not in pending], default=0)
    name = f"pre-migration-v{cur}-to-v{max(pending)}-{time.strftime('%Y%m%d%H%M%S')}.db"
    dest = os.path.join(BACKUP_DIR, name)
    backup_db_file(DB, dest)
    return dest

def migrate(c):
    c.execute("""CREATE TABLE IF NOT EXISTS schema_migrations(version INTEGER PRIMARY KEY,name TEXT,checksum TEXT,applied_at TEXT,status TEXT)""")
    applied = {r['version']: r['checksum'] for r in c.execute('select * from schema_migrations')}
    pending = [v for v, _, _ in MIGRATIONS if v not in applied]
    if pending: _pre_migration_backup(c, pending)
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
# 注册分级: guest(未登录) < user < member < contributor < editor < admin < super_admin; viewer 为旧版兼容角色
ROLE_LEVELS = {'guest':0,'viewer':1,'user':1,'member':2,'contributor':3,'editor':4,'admin':5,'super_admin':6}
ROLE_LABELS = {'guest':'游客','viewer':'只读用户(旧)','user':'注册用户','member':'活跃会员','contributor':'贡献者','editor':'编辑','admin':'管理员','super_admin':'超级管理员'}
_BASE = ['template.browse','template.preview','content.read']
_USER = _BASE + ['template.download','template.favorite','template.rating','comment.create','profile.update']
_MEMBER = _USER + ['template.beta','submission.create']
_CONTRIB = _MEMBER + ['submission.edit_own','badge.contributor']
_EDITOR = _CONTRIB + ['content.update','page.update','config.update','token.update','media.upload','release.publish','submission.review','comment.moderate','audit.read']
_ADMIN = _EDITOR + ['user.manage','content.delete']
PERMISSIONS = {'guest':_BASE,'viewer':['content.read'],'user':_USER,'member':_MEMBER,
 'contributor':_CONTRIB,'editor':_EDITOR,'admin':_ADMIN,'super_admin':['*']}
# 升级门槛(免费, 荣誉+贡献驱动): user->member 积分>=100 自动; 投稿审核通过 -> contributor; editor/admin/super_admin 人工授予
POINTS = {'favorite':2,'rating':5,'submission_approved':50}
MEMBER_POINTS = 100
def seed():
    c = db(); migrate(c)
    if not c.execute("select 1 from users where name='admin'").fetchone():
        # 未设 ADMIN_PASSWORD 而用默认密码建号 -> 首次登录强制改密, 未改不能进后台
        env_pw = os.environ.get('ADMIN_PASSWORD')
        salt, h = hashpw(env_pw or DEFAULT_ADMIN_PASSWORD)
        # 首次种子创建即 super_admin(保留全权); 已存在的 admin 账号角色以库中为准,
        # seed 重跑绝不强制升回 super_admin(否则超管降级 admin 后重启即被还原)
        c.execute("insert into users(name,salt,hash,role,must_change_password) values('admin',?,?,'super_admin',?)",
                  (salt, h, 0 if env_pw else 1))
    # 已有库升级: admin 密码仍为默认 admin123 的, 同样置强制改密(改掉后自动清零, 不会反复标记)
    r = c.execute("select salt,hash,must_change_password from users where name='admin'").fetchone()
    if r and not r['must_change_password'] and hashpw(DEFAULT_ADMIN_PASSWORD, r['salt'])[1] == r['hash']:
        c.execute("update users set must_change_password=1 where name='admin'")
    c.execute('delete from role_permissions')  # PERMISSIONS 为权威矩阵, 同步清理旧权限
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
