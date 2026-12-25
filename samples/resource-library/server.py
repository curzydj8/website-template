#!/usr/bin/env python3
"""作品资源库全栈样板（纯开源免费，Python 零第三方依赖）。

功能：资源目录/搜索筛选/收藏/评分/下载计数/投稿待审核/管理员审核上架，
响应式前端单页（无外部资源引用）。下载为演示文本文件并计次，
正式使用把 download 接口换成真实文件下发即可。

启动：python3 samples/resource-library/server.py
环境变量：PORT（默认 8903）、HOST（默认 127.0.0.1）、
SAMPLE_DB（默认本目录 data.db，运行时生成）、
ADMIN_PASSWORD（admin 账号密码，默认 admin123，上线前必须改）、
COOKIE_SECURE=1（HTTPS 部署时给 cookie 加 Secure）。
演示账号：demo / demo1234；管理员：admin / ADMIN_PASSWORD。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import (  # noqa: E402
    ApiError, BaseHandler, ESC_JS, RateLimiter, Router, SESSIONS_SCHEMA,
    USERS_SCHEMA, clean_str, connect, ensure_admin_user, ensure_demo_user,
    handle_logout, handle_me, handle_register, init_db, like_pattern,
    make_login_handler, now_iso, rows_to_dicts, sample_db_path, seed_if_empty,
    serve,
)

DB_PATH = sample_db_path(__file__)
login_limiter = RateLimiter()

CATEGORIES = ('电子书', '模板', '工具', '课程', '素材', '源码')

SCHEMA = USERS_SCHEMA + SESSIONS_SCHEMA + """
CREATE TABLE IF NOT EXISTS resources(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title TEXT NOT NULL, author TEXT NOT NULL DEFAULT '',
  category TEXT NOT NULL, description TEXT NOT NULL DEFAULT '',
  tags TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'pending',
  downloads INTEGER NOT NULL DEFAULT 0,
  submitted_by INTEGER NOT NULL REFERENCES users(id),
  created_at TEXT NOT NULL, reviewed_at TEXT
);
CREATE TABLE IF NOT EXISTS favorites(
  user_id INTEGER NOT NULL REFERENCES users(id),
  resource_id INTEGER NOT NULL REFERENCES resources(id) ON DELETE CASCADE,
  PRIMARY KEY(user_id, resource_id)
);
CREATE TABLE IF NOT EXISTS ratings(
  user_id INTEGER NOT NULL REFERENCES users(id),
  resource_id INTEGER NOT NULL REFERENCES resources(id) ON DELETE CASCADE,
  score INTEGER NOT NULL CHECK(score BETWEEN 1 AND 5),
  PRIMARY KEY(user_id, resource_id)
);
"""

# 种子资源均为演示条目（无真实文件，下载得到说明文本）
SEED_RESOURCES = [
    ('Python 入门到实战（演示电子书）', '示例作者', '电子书',
     '从语法基础到做一个完整小项目，适合零基础自学。（演示数据）', 'python 入门 编程', 1280),
    ('企业官网模板包（演示模板）', '示例设计', '模板',
     '响应式企业官网页面模板，含首页、服务、案例、联系页。（演示数据）', '官网 响应式 html', 860),
    ('批量图片压缩工具（演示工具）', '示例工具组', '工具',
     '本地批量压缩图片体积，不上传服务器。（演示数据）', '图片 压缩 效率', 2105),
    ('短视频运营入门课（演示课程）', '示例讲师', '课程',
     '选题、拍摄、剪辑、发布复盘的完整入门路径。（演示数据）', '短视频 运营', 640),
    ('国风插画素材集（演示素材）', '示例画师', '素材',
     '山水、花鸟主题插画素材，可用于海报与课件。（演示数据）', '插画 国风 海报', 432),
    ('留言板系统源码（演示源码）', '示例开源', '源码',
     '带登录、留言、后台审核的最小全栈示例源码。（演示数据）', '源码 全栈 sqlite', 975),
    ('Excel 常用函数速查表（演示电子书）', '示例作者', '电子书',
     '按场景整理的函数速查，附实例说明。（演示数据）', 'excel 函数 办公', 1530),
    ('简历模板合集（演示模板）', '示例设计', '模板',
     '多行业简历版式，打印与电子投递都适用。（演示数据）', '简历 求职', 720),
]


def init():
    init_db(DB_PATH, SCHEMA)
    conn = connect(DB_PATH)
    try:
        ensure_admin_user(conn)
        demo_id = ensure_demo_user(conn)
        inserted = seed_if_empty(
            conn, 'resources',
            ['title', 'author', 'category', 'description', 'tags', 'status',
             'downloads', 'submitted_by', 'created_at', 'reviewed_at'],
            [(t, a, c, d, tags, 'approved', dl, demo_id, now_iso(), now_iso())
             for t, a, c, d, tags, dl in SEED_RESOURCES])
        if inserted:
            ids = [r['id'] for r in conn.execute(
                'SELECT id FROM resources ORDER BY id LIMIT 4').fetchall()]
            conn.executemany(
                'INSERT OR IGNORE INTO ratings(user_id, resource_id, score) VALUES(?,?,?)',
                [(demo_id, rid, score) for rid, score in zip(ids, (5, 4, 5, 4))])
            conn.executemany(
                'INSERT OR IGNORE INTO favorites(user_id, resource_id) VALUES(?,?)',
                [(demo_id, ids[0])])
            conn.commit()
    finally:
        conn.close()


# ---------------------------------------------------------------- 接口

RESOURCE_SELECT = """
SELECT r.id, r.title, r.author, r.category, r.description, r.tags, r.status,
       r.downloads, r.created_at, r.submitted_by, u.username AS submitter,
       COALESCE(AVG(rt.score), 0) AS avg_rating,
       COUNT(DISTINCT rt.user_id) AS rating_count,
       COUNT(DISTINCT f.user_id) AS favorite_count
FROM resources r
JOIN users u ON u.id = r.submitted_by
LEFT JOIN ratings rt ON rt.resource_id = r.id
LEFT JOIN favorites f ON f.resource_id = r.id
"""

SORTS = {
    'newest': 'r.id DESC',
    'downloads': 'r.downloads DESC, r.id DESC',
    'rating': 'avg_rating DESC, rating_count DESC, r.id DESC',
}


def decorate(h, resources):
    """补 favorited_by_me / my_rating，并把平均分收敛到一位小数。"""
    user = h.user()
    favorites, my_ratings = set(), {}
    if user and resources:
        ids = [r['id'] for r in resources]
        marks = ','.join('?' * len(ids))
        favorites = {row['resource_id'] for row in h.conn.execute(
            'SELECT resource_id FROM favorites WHERE user_id=? AND resource_id IN (%s)' % marks,
            [user['id']] + ids).fetchall()}
        my_ratings = {row['resource_id']: row['score'] for row in h.conn.execute(
            'SELECT resource_id, score FROM ratings WHERE user_id=? AND resource_id IN (%s)' % marks,
            [user['id']] + ids).fetchall()}
    for res in resources:
        res['avg_rating'] = round(float(res['avg_rating']), 1)
        res['favorited_by_me'] = res['id'] in favorites
        res['my_rating'] = my_ratings.get(res['id'])
    return resources


def get_resource_row(h, resource_id):
    row = h.conn.execute(
        RESOURCE_SELECT + ' WHERE r.id=? GROUP BY r.id', (resource_id,)).fetchone()
    return dict(row) if row else None


def visible_resource_or_404(h, resource_id):
    """已上架资源公开可见；待审核/已拒绝仅投稿者与管理员可见。"""
    res = get_resource_row(h, resource_id)
    if not res:
        raise ApiError(404, '资源不存在')
    if res['status'] != 'approved':
        user = h.user()
        if not user or (user['id'] != res['submitted_by'] and user['role'] != 'admin'):
            raise ApiError(404, '资源不存在')
    return res


def list_resources(h):
    sql = RESOURCE_SELECT + " WHERE r.status='approved'"
    args = []
    category = h.query.get('category', '').strip()
    if category:
        if category not in CATEGORIES:
            raise ApiError(400, '分类不合法')
        sql += ' AND r.category=?'
        args.append(category)
    keyword = h.query.get('q', '').strip()
    if keyword:
        sql += (" AND (r.title LIKE ? ESCAPE '\\' OR r.description LIKE ? ESCAPE '\\'"
                " OR r.tags LIKE ? ESCAPE '\\' OR r.author LIKE ? ESCAPE '\\')")
        args += [like_pattern(keyword)] * 4
    sort = SORTS.get(h.query.get('sort', 'newest'), SORTS['newest'])
    sql += ' GROUP BY r.id ORDER BY ' + sort + ' LIMIT 100'
    rows = h.conn.execute(sql, args).fetchall()
    h.send_json({'resources': decorate(h, rows_to_dicts(rows)),
                 'categories': list(CATEGORIES)})


def get_resource(h):
    res = visible_resource_or_404(h, h.int_param())
    h.send_json({'resource': decorate(h, [res])[0]})


def download_resource(h):
    """下载计数 +1 并下发演示文本文件；正式使用换成真实文件即可。"""
    res = visible_resource_or_404(h, h.int_param())
    if res['status'] != 'approved':
        raise ApiError(404, '资源不存在')
    h.conn.execute('UPDATE resources SET downloads=downloads+1 WHERE id=?', (res['id'],))
    h.conn.commit()
    text = ('《%s》\n作者：%s\n分类：%s\n标签：%s\n\n%s\n\n'
            '—— 本文件为开源样板演示下载，正式部署请替换为真实资源文件。\n'
            % (res['title'], res['author'], res['category'], res['tags'], res['description']))
    h.send_download('resource-%d.txt' % res['id'], text)


def toggle_favorite(h):
    user = h.require_user()
    res = visible_resource_or_404(h, h.int_param())
    existing = h.conn.execute(
        'SELECT 1 FROM favorites WHERE user_id=? AND resource_id=?',
        (user['id'], res['id'])).fetchone()
    if existing:
        h.conn.execute('DELETE FROM favorites WHERE user_id=? AND resource_id=?',
                       (user['id'], res['id']))
        favorited = False
    else:
        h.conn.execute('INSERT INTO favorites(user_id, resource_id) VALUES(?,?)',
                       (user['id'], res['id']))
        favorited = True
    h.conn.commit()
    count = h.conn.execute('SELECT COUNT(*) FROM favorites WHERE resource_id=?',
                           (res['id'],)).fetchone()[0]
    h.send_json({'favorited': favorited, 'favorite_count': count})


def rate_resource(h):
    user = h.require_user()
    res = visible_resource_or_404(h, h.int_param())
    score = h.json_body().get('score')
    if not isinstance(score, int) or isinstance(score, bool) or not 1 <= score <= 5:
        raise ApiError(400, '评分须为 1-5 的整数')
    h.conn.execute(
        'INSERT INTO ratings(user_id, resource_id, score) VALUES(?,?,?)'
        ' ON CONFLICT(user_id, resource_id) DO UPDATE SET score=excluded.score',
        (user['id'], res['id'], score))
    h.conn.commit()
    updated = decorate(h, [get_resource_row(h, res['id'])])[0]
    h.send_json({'avg_rating': updated['avg_rating'],
                 'rating_count': updated['rating_count'],
                 'my_rating': updated['my_rating']})


def submit_resource(h):
    """投稿：登录用户提交，状态 pending，管理员审核通过后才公开。"""
    user = h.require_user()
    body = h.json_body()
    title = clean_str(body.get('title'), '标题', 1, 100)
    author = clean_str(body.get('author'), '作者', 0, 50, required=False)
    category = body.get('category')
    if category not in CATEGORIES:
        raise ApiError(400, '分类不合法，须为：' + '/'.join(CATEGORIES))
    description = clean_str(body.get('description'), '简介', 1, 1000)
    tags = clean_str(body.get('tags'), '标签', 0, 100, required=False)
    cur = h.conn.execute(
        'INSERT INTO resources(title, author, category, description, tags, status,'
        ' submitted_by, created_at) VALUES(?,?,?,?,?,?,?,?)',
        (title, author, category, description, tags, 'pending', user['id'], now_iso()))
    h.conn.commit()
    h.send_json({'resource': decorate(h, [get_resource_row(h, cur.lastrowid)])[0]}, 201)


def my_resources(h):
    user = h.require_user()
    rows = h.conn.execute(
        RESOURCE_SELECT + ' WHERE r.submitted_by=? GROUP BY r.id ORDER BY r.id DESC',
        (user['id'],)).fetchall()
    h.send_json({'resources': decorate(h, rows_to_dicts(rows))})


def my_favorites(h):
    user = h.require_user()
    rows = h.conn.execute(
        RESOURCE_SELECT + " WHERE r.status='approved' AND r.id IN"
        ' (SELECT resource_id FROM favorites WHERE user_id=?)'
        ' GROUP BY r.id ORDER BY r.id DESC', (user['id'],)).fetchall()
    h.send_json({'resources': decorate(h, rows_to_dicts(rows))})


def admin_pending(h):
    h.require_admin()
    rows = h.conn.execute(
        RESOURCE_SELECT + " WHERE r.status='pending' GROUP BY r.id ORDER BY r.id").fetchall()
    h.send_json({'resources': decorate(h, rows_to_dicts(rows))})


def admin_review(h):
    """管理员审核：POST {action: approve|reject}，仅待审核资源可审。"""
    h.require_admin()
    resource_id = h.int_param()
    action = h.json_body().get('action')
    if action not in ('approve', 'reject'):
        raise ApiError(400, 'action 须为 approve 或 reject')
    row = h.conn.execute('SELECT status FROM resources WHERE id=?', (resource_id,)).fetchone()
    if not row:
        raise ApiError(404, '资源不存在')
    if row['status'] != 'pending':
        raise ApiError(409, '该资源已审核过')
    new_status = 'approved' if action == 'approve' else 'rejected'
    h.conn.execute('UPDATE resources SET status=?, reviewed_at=? WHERE id=?',
                   (new_status, now_iso(), resource_id))
    h.conn.commit()
    h.send_json({'resource': decorate(h, [get_resource_row(h, resource_id)])[0]})


router = Router()
router.get('/', lambda h: h.send_html(PAGE))
router.post('/api/register', handle_register)
router.post('/api/login', make_login_handler(login_limiter))
router.post('/api/logout', handle_logout)
router.get('/api/me', handle_me)
router.get('/api/resources', list_resources)
router.post('/api/resources', submit_resource)
router.get('/api/resources/{id}', get_resource)
router.get('/api/resources/{id}/download', download_resource)
router.post('/api/resources/{id}/favorite', toggle_favorite)
router.post('/api/resources/{id}/rating', rate_resource)
router.get('/api/my/resources', my_resources)
router.get('/api/my/favorites', my_favorites)
router.get('/api/admin/pending', admin_pending)
router.post('/api/admin/resources/{id}/review', admin_review)


class Handler(BaseHandler):
    pass


Handler.router = router
Handler.db_path = DB_PATH


# ---------------------------------------------------------------- 前端单页

PAGE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>作品资源库 · 资源库样板</title>
<style>
:root{--violet:#6d28d9;--violet-d:#551fa8;--ink:#221c33;--muted:#7a7290;--bg:#f4f1fa;--card:#fff;--line:#e2d9f3;--gold:#f5a623}
*{box-sizing:border-box}body{margin:0;font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;color:var(--ink);background:var(--bg);line-height:1.6}
header{background:#241b3d;color:#fff;position:sticky;top:0;z-index:10}
.nav{max-width:1100px;margin:0 auto;padding:14px 20px;display:flex;align-items:center;gap:16px;flex-wrap:wrap}
.logo{font-size:20px;font-weight:800}.logo span{color:#b794f6}
.nav .spacer{flex:1}.who{color:#c9bfe3;font-size:14px}
main{max-width:1100px;margin:0 auto;padding:26px 20px 60px}
.btn{background:var(--violet);color:#fff;border:0;padding:9px 20px;border-radius:8px;font-size:14px;cursor:pointer;text-decoration:none;display:inline-block}
.btn:hover{background:var(--violet-d)}
.btn.plain{background:#fff;color:var(--ink);border:1px solid var(--line)}
.btn.small{padding:6px 14px;font-size:13px}
input,textarea,select{padding:11px 13px;border:1px solid var(--line);border-radius:8px;font-size:15px;font-family:inherit;background:#fff}
textarea{min-height:80px;resize:vertical;width:100%}
.panel{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:22px;margin-bottom:20px}
.panel h3{margin:0 0 14px}.fields{display:grid;gap:12px}
.toolbar{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:16px}
.toolbar input{flex:1;min-width:180px}
.chips{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:20px}
.chip{background:#fff;border:1px solid var(--line);border-radius:20px;padding:6px 16px;cursor:pointer;font-size:14px}
.chip.active{background:var(--violet);color:#fff;border-color:var(--violet)}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:18px}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:20px;display:flex;flex-direction:column}
.badge{align-self:flex-start;background:#ede7fb;color:var(--violet);border-radius:12px;padding:2px 12px;font-size:12px;font-weight:600}
.card h3{margin:12px 0 6px;font-size:17px}
.card .author{color:var(--muted);font-size:13px}
.card .desc{color:#4a4266;font-size:14px;flex:1;margin:8px 0}
.card .tags{color:var(--muted);font-size:12px}
.stats{display:flex;gap:14px;color:var(--muted);font-size:13px;margin:12px 0;flex-wrap:wrap}
.stars{font-size:18px;letter-spacing:2px}
.stars button{background:none;border:0;cursor:pointer;font-size:18px;padding:0;color:#d8d0ea}
.stars button.on{color:var(--gold)}
.actions{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.fav.on{background:#fde8ef;color:#c2185b;border-color:#f5c6d8}
.status{font-size:12px;border-radius:12px;padding:2px 10px}
.status.pending{background:#fff3d6;color:#9a6a00}.status.approved{background:#dcf5e3;color:#137547}
.status.rejected{background:#fde3e3;color:#c0392b}
.msg{font-size:14px}.msg.err{color:#c0392b}.msg.ok{color:#137547}
h2{font-size:22px;margin:34px 0 16px}
footer{text-align:center;color:var(--muted);font-size:13px;padding:24px}
@media(max-width:640px){.toolbar{flex-direction:column}.nav{gap:10px}}
</style>
</head>
<body>
<header><div class="nav">
  <div class="logo">作品<span>资源库</span></div>
  <span class="who">资源库开源样板 · 条目为演示数据</span>
  <div class="spacer"></div>
  <span class="who" id="whoami"></span>
  <button class="btn plain small" id="authToggle" type="button">登录 / 注册</button>
  <button class="btn plain small" id="logoutBtn" type="button" style="display:none">退出</button>
</div></header>
<main>
  <div class="panel" id="authPanel" style="display:none">
    <h3>登录或注册</h3>
    <div class="fields">
      <input id="authUsername" placeholder="用户名（3-20 位）" maxlength="20">
      <input id="authPassword" type="password" placeholder="密码（至少 6 位）">
      <div style="display:flex;gap:10px;flex-wrap:wrap">
        <button class="btn" id="loginBtn" type="button">登录</button>
        <button class="btn plain" id="registerBtn" type="button">注册新账号</button>
      </div>
      <div class="msg err" id="authMsg"></div>
      <div class="who" style="color:var(--muted)">演示账号 demo / demo1234；管理员 admin（密码见 README，上线前必须改）</div>
    </div>
  </div>

  <div class="toolbar">
    <input id="searchInput" placeholder="搜索标题、简介、标签或作者">
    <select id="sortSelect">
      <option value="newest">最新上架</option>
      <option value="downloads">下载最多</option>
      <option value="rating">评分最高</option>
    </select>
    <button class="btn" id="searchBtn" type="button">搜索</button>
  </div>
  <div class="chips" id="categoryChips"></div>
  <div class="grid" id="resourceGrid">加载中…</div>

  <div id="userArea" style="display:none">
    <h2>投稿新资源</h2>
    <div class="panel"><div class="fields">
      <input id="subTitle" placeholder="标题" maxlength="100">
      <div style="display:flex;gap:12px;flex-wrap:wrap">
        <input id="subAuthor" placeholder="作者（选填）" maxlength="50" style="flex:1">
        <select id="subCategory"></select>
        <input id="subTags" placeholder="标签，空格分隔（选填）" maxlength="100" style="flex:1">
      </div>
      <textarea id="subDesc" placeholder="简介" maxlength="1000"></textarea>
      <div><button class="btn" id="submitBtn" type="button">提交投稿（待管理员审核）</button>
      <span class="msg" id="submitMsg"></span></div>
    </div></div>
    <h2>我的投稿</h2>
    <div class="grid" id="myGrid"></div>
    <h2>我的收藏</h2>
    <div class="grid" id="favGrid"></div>
  </div>

  <div id="adminArea" style="display:none">
    <h2>待审核投稿（管理员）</h2>
    <div class="grid" id="pendingGrid"></div>
  </div>
</main>
<footer>作品资源库 · 资源库开源样板，种子条目为演示数据，下载为演示文本</footer>
<script>
__ESC_JS__
var me = null, currentCategory = '';
var STATUS_LABEL = {pending:'待审核', approved:'已上架', rejected:'已拒绝'};
function api(path, opts){
  opts = opts || {}; opts.headers = {'Content-Type':'application/json'};
  return fetch(path, opts).then(function(r){
    return r.json().then(function(d){ if(!r.ok) throw new Error(d.error || ('请求失败 '+r.status)); return d; });
  });
}
function starsHtml(r){
  var html = '<span class="stars">';
  for(var i=1;i<=5;i++){
    html += '<button type="button" data-rate="'+r.id+'" data-score="'+i+'"'
      + ' class="'+(r.my_rating && i<=r.my_rating ? 'on':'')+'" title="打 '+i+' 分">★</button>';
  }
  return html + '</span>';
}
function cardHtml(r, mode){
  var html = '<article class="card"><span class="badge">'+esc(r.category)+'</span>'
    + '<h3>'+esc(r.title)+'</h3>'
    + '<div class="author">'+esc(r.author || '佚名')+' · 投稿 '+esc(r.submitter)+'</div>'
    + '<p class="desc">'+esc(r.description)+'</p>'
    + (r.tags ? '<div class="tags">标签：'+esc(r.tags)+'</div>' : '')
    + '<div class="stats"><span>★ '+r.avg_rating+'（'+r.rating_count+' 人评分）</span>'
    + '<span>下载 '+r.downloads+'</span><span>收藏 '+r.favorite_count+'</span>'
    + (mode==='mine' ? '<span class="status '+r.status+'">'+STATUS_LABEL[r.status]+'</span>' : '')
    + '</div>';
  if(mode === 'admin'){
    html += '<div class="actions"><button class="btn small" data-approve="'+r.id+'">审核通过上架</button>'
      + '<button class="btn plain small" data-reject="'+r.id+'">拒绝</button></div>';
  } else if(r.status === 'approved'){
    html += '<div class="actions">'+starsHtml(r)
      + '<button class="btn plain small fav'+(r.favorited_by_me?' on':'')+'" data-fav="'+r.id+'">'
      + (r.favorited_by_me?'已收藏':'收藏')+'</button>'
      + '<a class="btn small" href="/api/resources/'+r.id+'/download">下载</a></div>';
  }
  return html + '</article>';
}
function bindCards(box, refresh){
  Array.prototype.forEach.call(box.querySelectorAll('[data-fav]'), function(b){
    b.addEventListener('click', function(){
      if(!me){ toggleAuth(true); return; }
      api('/api/resources/'+b.getAttribute('data-fav')+'/favorite', {method:'POST', body:'{}'})
        .then(refresh).catch(function(e){ alert(e.message); });
    });
  });
  Array.prototype.forEach.call(box.querySelectorAll('[data-rate]'), function(b){
    b.addEventListener('click', function(){
      if(!me){ toggleAuth(true); return; }
      api('/api/resources/'+b.getAttribute('data-rate')+'/rating',
          {method:'POST', body:JSON.stringify({score:Number(b.getAttribute('data-score'))})})
        .then(refresh).catch(function(e){ alert(e.message); });
    });
  });
  Array.prototype.forEach.call(box.querySelectorAll('[data-approve],[data-reject]'), function(b){
    b.addEventListener('click', function(){
      var id = b.getAttribute('data-approve') || b.getAttribute('data-reject');
      var action = b.hasAttribute('data-approve') ? 'approve' : 'reject';
      api('/api/admin/resources/'+id+'/review', {method:'POST', body:JSON.stringify({action:action})})
        .then(function(){ loadAll(); }).catch(function(e){ alert(e.message); });
    });
  });
}
function renderGrid(id, resources, mode, emptyText){
  var box = document.getElementById(id);
  box.innerHTML = resources.map(function(r){ return cardHtml(r, mode); }).join('')
    || '<div class="panel">'+emptyText+'</div>';
  bindCards(box, loadAll);
}
function loadResources(){
  var q = document.getElementById('searchInput').value.trim();
  var sort = document.getElementById('sortSelect').value;
  var path = '/api/resources?sort='+sort
    + (currentCategory ? '&category='+encodeURIComponent(currentCategory) : '')
    + (q ? '&q='+encodeURIComponent(q) : '');
  return api(path).then(function(d){
    renderGrid('resourceGrid', d.resources, 'public', '没有找到符合条件的资源。');
    var chips = [''].concat(d.categories).map(function(c){
      return '<button type="button" class="chip'+(c===currentCategory?' active':'')+'" data-cat="'+esc(c)+'">'
        +(c || '全部')+'</button>';
    }).join('');
    var chipBox = document.getElementById('categoryChips');
    chipBox.innerHTML = chips;
    Array.prototype.forEach.call(chipBox.querySelectorAll('[data-cat]'), function(b){
      b.addEventListener('click', function(){ currentCategory = b.getAttribute('data-cat'); loadResources(); });
    });
    var sel = document.getElementById('subCategory');
    if(!sel.options.length){
      sel.innerHTML = d.categories.map(function(c){ return '<option>'+esc(c)+'</option>'; }).join('');
    }
  });
}
function loadMine(){
  if(!me) return Promise.resolve();
  return Promise.all([
    api('/api/my/resources').then(function(d){
      renderGrid('myGrid', d.resources, 'mine', '还没有投稿。');
    }),
    api('/api/my/favorites').then(function(d){
      renderGrid('favGrid', d.resources, 'public', '还没有收藏。');
    })
  ]);
}
function loadPending(){
  if(!me || me.role !== 'admin') return Promise.resolve();
  return api('/api/admin/pending').then(function(d){
    renderGrid('pendingGrid', d.resources, 'admin', '暂无待审核投稿。');
  });
}
function loadAll(){ return loadResources().then(loadMine).then(loadPending); }
function toggleAuth(show){
  var panel = document.getElementById('authPanel');
  panel.style.display = (show === undefined ? panel.style.display === 'none' : show) ? 'block' : 'none';
}
function refreshMe(){
  return api('/api/me').then(function(d){
    me = d.user;
    document.getElementById('whoami').textContent = me ? ('你好，'+me.username+(me.role==='admin'?'（管理员）':'')) : '';
    document.getElementById('authToggle').style.display = me ? 'none' : '';
    document.getElementById('logoutBtn').style.display = me ? '' : 'none';
    document.getElementById('userArea').style.display = me ? 'block' : 'none';
    document.getElementById('adminArea').style.display = (me && me.role==='admin') ? 'block' : 'none';
    if(me) toggleAuth(false);
  });
}
function authAction(path){
  api(path, {method:'POST', body:JSON.stringify({
    username:document.getElementById('authUsername').value,
    password:document.getElementById('authPassword').value})})
    .then(refreshMe).then(loadAll)
    .catch(function(e){ document.getElementById('authMsg').textContent = e.message; });
}
document.getElementById('authToggle').addEventListener('click', function(){ toggleAuth(); });
document.getElementById('loginBtn').addEventListener('click', function(){ authAction('/api/login'); });
document.getElementById('registerBtn').addEventListener('click', function(){ authAction('/api/register'); });
document.getElementById('logoutBtn').addEventListener('click', function(){
  api('/api/logout', {method:'POST', body:'{}'}).then(refreshMe).then(loadAll);
});
document.getElementById('searchBtn').addEventListener('click', loadResources);
document.getElementById('sortSelect').addEventListener('change', loadResources);
document.getElementById('searchInput').addEventListener('keydown', function(ev){
  if(ev.key === 'Enter') loadResources();
});
document.getElementById('submitBtn').addEventListener('click', function(){
  var msg = document.getElementById('submitMsg');
  api('/api/resources', {method:'POST', body:JSON.stringify({
    title:document.getElementById('subTitle').value,
    author:document.getElementById('subAuthor').value,
    category:document.getElementById('subCategory').value,
    tags:document.getElementById('subTags').value,
    description:document.getElementById('subDesc').value})})
    .then(function(){
      msg.className = 'msg ok'; msg.textContent = '投稿成功，等待管理员审核。';
      document.getElementById('subTitle').value = '';
      document.getElementById('subDesc').value = '';
      loadMine();
    }).catch(function(e){ msg.className = 'msg err'; msg.textContent = e.message; });
});
refreshMe().then(loadAll);
</script>
</body>
</html>
""".replace('__ESC_JS__', ESC_JS)


def main():
    init()
    serve(Handler, 8903, 'resource-library 作品资源库样板')


if __name__ == '__main__':
    main()
