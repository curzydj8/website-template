#!/usr/bin/env python3
"""内容社区全栈样板（纯开源免费，Python 零第三方依赖）。

功能：注册/登录/发帖/评论/点赞/帖子列表与详情/管理员隐藏帖子，
权限校验（只能删自己的帖，管理员可删任意帖并隐藏帖子），响应式前端单页。

启动：python3 samples/community/server.py
环境变量：PORT（默认 8902）、HOST（默认 127.0.0.1）、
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

SCHEMA = USERS_SCHEMA + SESSIONS_SCHEMA + """
CREATE TABLE IF NOT EXISTS posts(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id),
  title TEXT NOT NULL, body TEXT NOT NULL,
  hidden INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS comments(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  post_id INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
  user_id INTEGER NOT NULL REFERENCES users(id),
  body TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS likes(
  post_id INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
  user_id INTEGER NOT NULL REFERENCES users(id),
  PRIMARY KEY(post_id, user_id)
);
"""

# 种子帖子均为演示内容
SEED_POSTS = [
    ('欢迎来到演示社区', '这里是内容社区开源样板的演示站。注册一个账号，就可以发帖、评论和点赞。'
     '管理员可以隐藏违规帖子，帖子作者可以删除自己的帖子。（演示数据）'),
    ('如何用这套样板二次开发', '后端是一个 Python 文件加共享框架 common.py，零第三方依赖，'
     'python3 samples/community/server.py 即可启动。数据存在 sqlite 文件里，备份就是复制文件。（演示数据）'),
    ('分享你的作品与经验', '社区的价值来自成员的分享。把你的项目、踩过的坑、好用的工具发出来，'
     '大家一起讨论。（演示数据）'),
]


def init():
    init_db(DB_PATH, SCHEMA)
    conn = connect(DB_PATH)
    try:
        admin_id = ensure_admin_user(conn)
        demo_id = ensure_demo_user(conn)
        inserted = seed_if_empty(
            conn, 'posts', ['user_id', 'title', 'body', 'created_at'],
            [(demo_id, t, b, now_iso()) for t, b in SEED_POSTS])
        if inserted:
            first = conn.execute('SELECT MIN(id) AS id FROM posts').fetchone()['id']
            seed_if_empty(conn, 'comments', ['post_id', 'user_id', 'body', 'created_at'], [
                (first, admin_id, '欢迎新成员，先看版规再发言。（演示评论）', now_iso()),
                (first, demo_id, '已注册，来打个卡。（演示评论）', now_iso()),
            ])
            conn.executemany('INSERT OR IGNORE INTO likes(post_id, user_id) VALUES(?,?)',
                             [(first, admin_id), (first, demo_id)])
            conn.commit()
    finally:
        conn.close()


# ---------------------------------------------------------------- 接口

POST_SELECT = """
SELECT p.id, p.title, p.body, p.hidden, p.created_at, p.user_id,
       u.username AS author,
       (SELECT COUNT(*) FROM likes l WHERE l.post_id = p.id) AS like_count,
       (SELECT COUNT(*) FROM comments c WHERE c.post_id = p.id) AS comment_count
FROM posts p JOIN users u ON u.id = p.user_id
"""


def visible_post_or_404(h, post_id):
    """取帖子；被隐藏的帖子对普通用户与访客视为不存在，管理员可见。"""
    row = h.conn.execute(POST_SELECT + ' WHERE p.id=?', (post_id,)).fetchone()
    if not row:
        raise ApiError(404, '帖子不存在')
    user = h.user()
    if row['hidden'] and not (user and user['role'] == 'admin'):
        raise ApiError(404, '帖子不存在')
    return dict(row)


def decorate(h, posts):
    """补 liked_by_me 标记。"""
    user = h.user()
    liked = set()
    if user and posts:
        ids = [p['id'] for p in posts]
        marks = ','.join('?' * len(ids))
        liked = {r['post_id'] for r in h.conn.execute(
            'SELECT post_id FROM likes WHERE user_id=? AND post_id IN (%s)' % marks,
            [user['id']] + ids).fetchall()}
    for post in posts:
        post['liked_by_me'] = post['id'] in liked
        post['hidden'] = bool(post['hidden'])
    return posts


def list_posts(h):
    user = h.user()
    is_admin = bool(user and user['role'] == 'admin')
    sql = POST_SELECT + ' WHERE 1=1'
    args = []
    if not is_admin:
        sql += ' AND p.hidden=0'
    keyword = h.query.get('q', '').strip()
    if keyword:
        sql += " AND (p.title LIKE ? ESCAPE '\\' OR p.body LIKE ? ESCAPE '\\')"
        args += [like_pattern(keyword), like_pattern(keyword)]
    try:
        page = max(1, int(h.query.get('page', '1')))
    except ValueError:
        page = 1
    page_size = 20
    sql += ' ORDER BY p.id DESC LIMIT ? OFFSET ?'
    args += [page_size, (page - 1) * page_size]
    rows = h.conn.execute(sql, args).fetchall()
    h.send_json({'posts': decorate(h, rows_to_dicts(rows)), 'page': page})


def get_post(h):
    post = visible_post_or_404(h, h.int_param())
    comments = h.conn.execute(
        'SELECT c.id, c.body, c.created_at, c.user_id, u.username AS author'
        ' FROM comments c JOIN users u ON u.id = c.user_id'
        ' WHERE c.post_id=? ORDER BY c.id', (post['id'],)).fetchall()
    post = decorate(h, [post])[0]
    post['comments'] = rows_to_dicts(comments)
    h.send_json({'post': post})


def create_post(h):
    user = h.require_user()
    body = h.json_body()
    title = clean_str(body.get('title'), '标题', 1, 100)
    text = clean_str(body.get('body'), '正文', 1, 5000)
    cur = h.conn.execute(
        'INSERT INTO posts(user_id, title, body, created_at) VALUES(?,?,?,?)',
        (user['id'], title, text, now_iso()))
    h.conn.commit()
    post = visible_post_or_404(h, cur.lastrowid)
    h.send_json({'post': decorate(h, [post])[0]}, 201)


def delete_post(h):
    user = h.require_user()
    post_id = h.int_param()
    row = h.conn.execute('SELECT user_id FROM posts WHERE id=?', (post_id,)).fetchone()
    if not row:
        raise ApiError(404, '帖子不存在')
    # 权限校验：只能删自己的帖，管理员可删任意帖
    if row['user_id'] != user['id'] and user['role'] != 'admin':
        raise ApiError(403, '只能删除自己的帖子')
    h.conn.execute('DELETE FROM posts WHERE id=?', (post_id,))
    h.conn.commit()
    h.send_json({'ok': True})


def create_comment(h):
    user = h.require_user()
    post = visible_post_or_404(h, h.int_param())
    text = clean_str(h.json_body().get('body'), '评论', 1, 1000)
    cur = h.conn.execute(
        'INSERT INTO comments(post_id, user_id, body, created_at) VALUES(?,?,?,?)',
        (post['id'], user['id'], text, now_iso()))
    h.conn.commit()
    h.send_json({'comment': {'id': cur.lastrowid, 'body': text,
                             'author': user['username'], 'created_at': now_iso()}}, 201)


def toggle_like(h):
    user = h.require_user()
    post = visible_post_or_404(h, h.int_param())
    existing = h.conn.execute(
        'SELECT 1 FROM likes WHERE post_id=? AND user_id=?',
        (post['id'], user['id'])).fetchone()
    if existing:
        h.conn.execute('DELETE FROM likes WHERE post_id=? AND user_id=?',
                       (post['id'], user['id']))
        liked = False
    else:
        h.conn.execute('INSERT INTO likes(post_id, user_id) VALUES(?,?)',
                       (post['id'], user['id']))
        liked = True
    h.conn.commit()
    count = h.conn.execute('SELECT COUNT(*) FROM likes WHERE post_id=?',
                           (post['id'],)).fetchone()[0]
    h.send_json({'liked': liked, 'like_count': count})


def admin_hide_post(h):
    """管理员隐藏/恢复帖子：POST {hidden: true|false}。"""
    h.require_admin()
    post_id = h.int_param()
    hidden = h.json_body().get('hidden')
    if not isinstance(hidden, bool):
        raise ApiError(400, 'hidden 须为 true 或 false')
    row = h.conn.execute('SELECT id FROM posts WHERE id=?', (post_id,)).fetchone()
    if not row:
        raise ApiError(404, '帖子不存在')
    h.conn.execute('UPDATE posts SET hidden=? WHERE id=?', (1 if hidden else 0, post_id))
    h.conn.commit()
    h.send_json({'ok': True, 'hidden': hidden})


router = Router()
router.get('/', lambda h: h.send_html(PAGE))
router.post('/api/register', handle_register)
router.post('/api/login', make_login_handler(login_limiter))
router.post('/api/logout', handle_logout)
router.get('/api/me', handle_me)
router.get('/api/posts', list_posts)
router.post('/api/posts', create_post)
router.get('/api/posts/{id}', get_post)
router.delete('/api/posts/{id}', delete_post)
router.post('/api/posts/{id}/comments', create_comment)
router.post('/api/posts/{id}/like', toggle_like)
router.post('/api/admin/posts/{id}/hide', admin_hide_post)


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
<title>演示社区 · 内容社区样板</title>
<style>
:root{--orange:#e8590c;--orange-d:#c74e08;--ink:#2b2118;--muted:#8a7a6a;--bg:#fdf6ee;--card:#fff;--line:#f0e0cd}
*{box-sizing:border-box}body{margin:0;font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;color:var(--ink);background:var(--bg);line-height:1.65}
header{background:#fff;border-bottom:1px solid var(--line);position:sticky;top:0;z-index:10}
.nav{max-width:860px;margin:0 auto;padding:12px 18px;display:flex;align-items:center;gap:16px;flex-wrap:wrap}
.logo{font-size:20px;font-weight:800;color:var(--orange)}
.nav .spacer{flex:1}.who{color:var(--muted);font-size:14px}
main{max-width:860px;margin:0 auto;padding:24px 18px 60px}
.btn{background:var(--orange);color:#fff;border:0;padding:9px 20px;border-radius:20px;font-size:14px;cursor:pointer}
.btn:hover{background:var(--orange-d)}
.btn.plain{background:#fff;color:var(--ink);border:1px solid var(--line)}
.btn.small{padding:5px 14px;font-size:13px}
input,textarea{width:100%;padding:11px 14px;border:1px solid var(--line);border-radius:12px;font-size:15px;font-family:inherit;background:#fff}
textarea{min-height:90px;resize:vertical}
.panel{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:20px;margin-bottom:18px}
.panel h3{margin:0 0 14px}.panel .fields{display:grid;gap:12px}
.toolbar{display:flex;gap:12px;margin-bottom:18px}.toolbar input{flex:1;border-radius:20px}
.post{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:20px;margin-bottom:14px}
.post h3{margin:0 0 8px;font-size:18px;cursor:pointer}.post h3:hover{color:var(--orange)}
.post .body{color:#4d4033;white-space:pre-wrap;word-break:break-word}
.meta{display:flex;align-items:center;gap:10px;color:var(--muted);font-size:13px;margin-bottom:10px;flex-wrap:wrap}
.avatar{width:30px;height:30px;border-radius:50%;background:var(--orange);color:#fff;display:inline-flex;align-items:center;justify-content:center;font-weight:700;font-size:14px}
.badge{background:#ffe8d6;color:var(--orange-d);border-radius:12px;padding:1px 10px;font-size:12px}
.actions{display:flex;gap:10px;margin-top:14px;flex-wrap:wrap}
.like.liked{background:var(--orange);color:#fff;border-color:var(--orange)}
.comment{border-top:1px dashed var(--line);padding:12px 0}
.comment .body{white-space:pre-wrap;word-break:break-word}
.msg{font-size:14px}.msg.err{color:#c0392b}.msg.ok{color:#137547}
.hidden-post{opacity:.65}
footer{text-align:center;color:var(--muted);font-size:13px;padding:24px}
@media(max-width:640px){.nav{gap:10px}.panel,.post{padding:16px}}
</style>
</head>
<body>
<header><div class="nav">
  <div class="logo">演示社区</div>
  <span class="who">内容社区开源样板 · 帖子为演示数据</span>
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
      <div class="who">演示账号 demo / demo1234；管理员 admin（密码见 README，上线前必须改）</div>
    </div>
  </div>

  <div class="panel" id="composePanel" style="display:none">
    <h3>发新帖</h3>
    <div class="fields">
      <input id="postTitle" placeholder="标题" maxlength="100">
      <textarea id="postBody" placeholder="正文" maxlength="5000"></textarea>
      <div><button class="btn" id="publishBtn" type="button">发布</button>
      <span class="msg err" id="composeMsg"></span></div>
    </div>
  </div>

  <div id="listView">
    <div class="toolbar">
      <input id="searchInput" placeholder="搜索帖子标题或正文">
      <button class="btn plain" id="searchBtn" type="button">搜索</button>
    </div>
    <div id="postList">加载中…</div>
  </div>

  <div id="detailView" style="display:none">
    <button class="btn plain small" id="backBtn" type="button">← 返回列表</button>
    <div id="postDetail" style="margin-top:14px"></div>
  </div>
</main>
<footer>演示社区 · 内容社区开源样板，种子帖子为演示数据</footer>
<script>
__ESC_JS__
var me = null;
function api(path, opts){
  opts = opts || {}; opts.headers = {'Content-Type':'application/json'};
  return fetch(path, opts).then(function(r){
    return r.json().then(function(d){ if(!r.ok) throw new Error(d.error || ('请求失败 '+r.status)); return d; });
  });
}
function postActions(p){
  var html = '<button class="btn plain small like'+(p.liked_by_me?' liked':'')+'" data-like="'+p.id+'">'
    +(p.liked_by_me?'已赞':'点赞')+' · '+p.like_count+'</button>';
  html += '<button class="btn plain small" data-open="'+p.id+'">评论 · '+p.comment_count+'</button>';
  if(me && (me.id === p.user_id || me.role === 'admin'))
    html += '<button class="btn plain small" data-del="'+p.id+'">删除</button>';
  if(me && me.role === 'admin')
    html += '<button class="btn plain small" data-hide="'+p.id+'" data-hidden="'+(p.hidden?1:0)+'">'
      +(p.hidden?'恢复显示':'隐藏帖子')+'</button>';
  return html;
}
function postCard(p, withBody){
  return '<article class="post'+(p.hidden?' hidden-post':'')+'">'
    +'<div class="meta"><span class="avatar">'+esc(p.author.slice(0,1).toUpperCase())+'</span>'
    +'<b>'+esc(p.author)+'</b><span>'+esc(p.created_at)+'</span>'
    +(p.hidden?'<span class="badge">已隐藏（仅管理员可见）</span>':'')+'</div>'
    +'<h3 data-open="'+p.id+'">'+esc(p.title)+'</h3>'
    +(withBody?'<div class="body">'+esc(p.body)+'</div>'
              :'<div class="body">'+esc(p.body.slice(0,140))+(p.body.length>140?'…':'')+'</div>')
    +'<div class="actions">'+postActions(p)+'</div></article>';
}
function bindActions(root, refresh){
  Array.prototype.forEach.call(root.querySelectorAll('[data-like]'), function(b){
    b.addEventListener('click', function(){
      if(!me){ toggleAuth(true); return; }
      api('/api/posts/'+b.getAttribute('data-like')+'/like', {method:'POST', body:'{}'})
        .then(refresh).catch(function(e){ alert(e.message); });
    });
  });
  Array.prototype.forEach.call(root.querySelectorAll('[data-open]'), function(b){
    b.addEventListener('click', function(){ openPost(b.getAttribute('data-open')); });
  });
  Array.prototype.forEach.call(root.querySelectorAll('[data-del]'), function(b){
    b.addEventListener('click', function(){
      if(!confirm('确定删除这篇帖子吗？')) return;
      api('/api/posts/'+b.getAttribute('data-del'), {method:'DELETE'})
        .then(function(){ showList(); loadPosts(); }).catch(function(e){ alert(e.message); });
    });
  });
  Array.prototype.forEach.call(root.querySelectorAll('[data-hide]'), function(b){
    b.addEventListener('click', function(){
      api('/api/admin/posts/'+b.getAttribute('data-hide')+'/hide',
          {method:'POST', body:JSON.stringify({hidden:b.getAttribute('data-hidden')!=='1'})})
        .then(refresh).catch(function(e){ alert(e.message); });
    });
  });
}
function loadPosts(){
  var q = document.getElementById('searchInput').value.trim();
  api('/api/posts'+(q?'?q='+encodeURIComponent(q):'')).then(function(d){
    var box = document.getElementById('postList');
    box.innerHTML = d.posts.map(function(p){ return postCard(p, false); }).join('')
      || '<div class="panel">暂无帖子，来发第一帖吧。</div>';
    bindActions(box, loadPosts);
  });
}
function openPost(id){
  api('/api/posts/'+id).then(function(d){
    var p = d.post;
    var html = postCard(p, true);
    html += '<div class="panel"><h3>评论（'+p.comments.length+'）</h3>'
      + p.comments.map(function(c){
          return '<div class="comment"><div class="meta"><span class="avatar">'
            +esc(c.author.slice(0,1).toUpperCase())+'</span><b>'+esc(c.author)+'</b>'
            +'<span>'+esc(c.created_at)+'</span></div><div class="body">'+esc(c.body)+'</div></div>';
        }).join('')
      + (me ? '<div class="fields" style="display:grid;gap:12px;margin-top:14px">'
              +'<textarea id="commentBody" placeholder="写下你的评论" maxlength="1000"></textarea>'
              +'<div><button class="btn" id="commentBtn" type="button">发表评论</button></div></div>'
            : '<p class="who">登录后可以评论。</p>')
      + '</div>';
    var box = document.getElementById('postDetail');
    box.innerHTML = html;
    document.getElementById('listView').style.display = 'none';
    document.getElementById('detailView').style.display = 'block';
    bindActions(box, function(){ openPost(id); });
    var btn = document.getElementById('commentBtn');
    if(btn) btn.addEventListener('click', function(){
      api('/api/posts/'+id+'/comments', {method:'POST',
        body:JSON.stringify({body:document.getElementById('commentBody').value})})
        .then(function(){ openPost(id); }).catch(function(e){ alert(e.message); });
    });
  }).catch(function(e){ alert(e.message); });
}
function showList(){
  document.getElementById('detailView').style.display = 'none';
  document.getElementById('listView').style.display = 'block';
}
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
    document.getElementById('composePanel').style.display = me ? 'block' : 'none';
    if(me) toggleAuth(false);
  });
}
function authAction(path){
  api(path, {method:'POST', body:JSON.stringify({
    username:document.getElementById('authUsername').value,
    password:document.getElementById('authPassword').value})})
    .then(function(){ return refreshMe(); }).then(loadPosts)
    .catch(function(e){ document.getElementById('authMsg').textContent = e.message; });
}
document.getElementById('authToggle').addEventListener('click', function(){ toggleAuth(); });
document.getElementById('loginBtn').addEventListener('click', function(){ authAction('/api/login'); });
document.getElementById('registerBtn').addEventListener('click', function(){ authAction('/api/register'); });
document.getElementById('logoutBtn').addEventListener('click', function(){
  api('/api/logout', {method:'POST', body:'{}'}).then(refreshMe).then(loadPosts);
});
document.getElementById('publishBtn').addEventListener('click', function(){
  api('/api/posts', {method:'POST', body:JSON.stringify({
    title:document.getElementById('postTitle').value,
    body:document.getElementById('postBody').value})})
    .then(function(){
      document.getElementById('postTitle').value = '';
      document.getElementById('postBody').value = '';
      showList(); loadPosts();
    }).catch(function(e){ document.getElementById('composeMsg').textContent = e.message; });
});
document.getElementById('searchBtn').addEventListener('click', loadPosts);
document.getElementById('searchInput').addEventListener('keydown', function(ev){
  if(ev.key === 'Enter') loadPosts();
});
document.getElementById('backBtn').addEventListener('click', function(){ showList(); loadPosts(); });
refreshMe().then(loadPosts);
</script>
</body>
</html>
""".replace('__ESC_JS__', ESC_JS)


def main():
    init()
    serve(Handler, 8902, 'community 内容社区样板')


if __name__ == '__main__':
    main()
