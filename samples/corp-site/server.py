#!/usr/bin/env python3
"""企业官网全栈样板（纯开源免费，Python 零第三方依赖）。

功能：服务/案例列表 API、咨询线索表单入库（校验 + 蜜罐 + 限速）、
管理员登录查看/处理线索、响应式前端单页（无外部资源引用）。

启动：python3 samples/corp-site/server.py
环境变量：PORT（默认 8901）、HOST（默认 127.0.0.1）、
SAMPLE_DB（默认本目录 data.db，运行时生成）、
ADMIN_PASSWORD（管理员密码，默认 admin123，上线前必须改）、
LEAD_RATE_LIMIT（每 IP 10 分钟线索提交上限，默认 10）、
COOKIE_SECURE=1（HTTPS 部署时给 cookie 加 Secure）。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import (  # noqa: E402
    ApiError, BaseHandler, ESC_JS, RateLimiter, Router, SESSIONS_SCHEMA,
    check_admin_password, clean_str, connect, init_db, now_iso, rows_to_dicts,
    sample_db_path, seed_if_empty, serve, valid_email, valid_phone,
)

DB_PATH = sample_db_path(__file__)
LEAD_RATE_LIMIT = int(os.environ.get('LEAD_RATE_LIMIT', '10'))
lead_limiter = RateLimiter()
login_limiter = RateLimiter()

SCHEMA = SESSIONS_SCHEMA + """
CREATE TABLE IF NOT EXISTS services(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title TEXT NOT NULL, summary TEXT NOT NULL, detail TEXT NOT NULL,
  icon TEXT NOT NULL DEFAULT '◆', sort INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS cases(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title TEXT NOT NULL, industry TEXT NOT NULL, summary TEXT NOT NULL,
  result TEXT NOT NULL, sort INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS leads(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL, company TEXT NOT NULL DEFAULT '',
  phone TEXT NOT NULL, email TEXT NOT NULL DEFAULT '',
  message TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'new',
  note TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL, handled_at TEXT
);
"""

# 种子数据均为虚构演示内容，正式使用请替换为真实服务与案例
SEED_SERVICES = [
    ('网站建设与改版', '企业官网、品牌站、落地页，从设计到上线一站交付。',
     '响应式设计适配电脑/平板/手机，含内容管理后台、SEO 基础配置与访问统计接入。（演示数据）', '◈', 1),
    ('小程序与移动应用', '微信小程序、H5 应用，覆盖获客、下单、会员场景。',
     '扫码即用免安装，支持在线支付、预约下单、会员积分与消息通知。（演示数据）', '▣', 2),
    ('企业系统定制开发', '订单、库存、客户关系等内部系统，按业务流程定制。',
     '先梳理流程再开发，权限分级、操作日志、数据导出齐全，可与现有系统对接。（演示数据）', '⚙', 3),
    ('数据看板与报表', '把散落在各处的业务数据汇成一屏看懂的经营看板。',
     '自动汇总销售、库存、财务数据，日报周报自动生成，异常指标主动提醒。（演示数据）', '▦', 4),
    ('运维托管与安全巡检', '服务器、网站、数据库的日常运维与安全加固。',
     '定期备份、漏洞巡检、证书续期、故障响应，让业务系统稳定运行。（演示数据）', '⬢', 5),
    ('AI 应用集成咨询', '把大模型能力接进客服、文档、报表等现有业务。',
     '智能客服、文档问答、自动摘要等场景落地，先做小范围试点验证效果再推广。（演示数据）', '✦', 6),
]

SEED_CASES = [
    ('制造企业订单系统', '制造业', '为一家中型制造企业把纸质订单流转搬到线上，销售、生产、仓库同一套数据。',
     '订单处理时长从 2 天降到 2 小时，错单率下降 80%。（演示案例）', 1),
    ('连锁门店小程序', '零售连锁', '12 家门店共用一个小程序，会员、积分、优惠券统一管理。',
     '上线 3 个月会员复购率提升 25%。（演示案例）', 2),
    ('物流公司数据看板', '物流', '运单、车辆、网点数据自动汇总，管理层每天早上看一屏日报。',
     '报表制作从人工 4 小时变为自动生成。（演示案例）', 3),
    ('培训机构招生站', '教育培训', '官网改版加在线咨询表单，线索自动入库并提醒招生顾问跟进。',
     '咨询线索量翻倍，平均响应时间缩短到 15 分钟。（演示案例）', 4),
]

LEAD_STATUSES = ('new', 'contacted', 'closed')


def init():
    init_db(DB_PATH, SCHEMA)
    conn = connect(DB_PATH)
    try:
        seed_if_empty(conn, 'services',
                      ['title', 'summary', 'detail', 'icon', 'sort'], SEED_SERVICES)
        seed_if_empty(conn, 'cases',
                      ['title', 'industry', 'summary', 'result', 'sort'], SEED_CASES)
    finally:
        conn.close()


# ---------------------------------------------------------------- 接口

def list_services(h):
    rows = h.conn.execute('SELECT * FROM services ORDER BY sort, id').fetchall()
    h.send_json({'services': rows_to_dicts(rows)})


def list_cases(h):
    rows = h.conn.execute('SELECT * FROM cases ORDER BY sort, id').fetchall()
    h.send_json({'cases': rows_to_dicts(rows)})


def create_lead(h):
    """咨询线索提交：限速 → 蜜罐 → 字段校验 → 入库。"""
    if not lead_limiter.allow('lead:' + h.client_ip, LEAD_RATE_LIMIT, 600):
        raise ApiError(429, '提交过于频繁，请稍后再试')
    body = h.json_body()
    # 蜜罐：正常用户看不到 website 字段，填了的基本是机器人。
    # 假装成功但不入库，不给机器人反馈信号。
    if isinstance(body.get('website'), str) and body['website'].strip():
        h.send_json({'ok': True, 'message': '已收到，我们会尽快联系您'}, 201)
        return
    name = clean_str(body.get('name'), '姓名', 1, 50)
    company = clean_str(body.get('company'), '公司', 0, 100, required=False)
    phone = clean_str(body.get('phone'), '电话', 7, 20)
    if not valid_phone(phone):
        raise ApiError(400, '电话格式不正确')
    email = clean_str(body.get('email'), '邮箱', 0, 100, required=False)
    if email and not valid_email(email):
        raise ApiError(400, '邮箱格式不正确')
    message = clean_str(body.get('message'), '咨询内容', 5, 1000)
    cur = h.conn.execute(
        'INSERT INTO leads(name, company, phone, email, message, created_at)'
        ' VALUES(?,?,?,?,?,?)',
        (name, company, phone, email, message, now_iso()))
    h.conn.commit()
    h.send_json({'ok': True, 'id': cur.lastrowid, 'message': '已收到，我们会尽快联系您'}, 201)


def admin_login(h):
    if not login_limiter.allow('admin-login:' + h.client_ip, 20, 600):
        raise ApiError(429, '登录尝试过于频繁，请稍后再试')
    if not check_admin_password(h.json_body().get('password')):
        raise ApiError(401, '管理员密码错误')
    h.send_json({'ok': True}, headers=h.login_headers(0, 'admin'))


def admin_logout(h):
    from common import clear_cookie_header, delete_session
    delete_session(h.conn, h.cookie_token())
    h.send_json({'ok': True}, headers={'Set-Cookie': clear_cookie_header()})


def admin_me(h):
    user = h.user()
    h.send_json({'admin': bool(user and user['role'] == 'admin')})


def admin_list_leads(h):
    h.require_admin()
    status = h.query.get('status', '')
    if status and status not in LEAD_STATUSES:
        raise ApiError(400, '状态不合法')
    if status:
        rows = h.conn.execute(
            'SELECT * FROM leads WHERE status=? ORDER BY id DESC', (status,)).fetchall()
    else:
        rows = h.conn.execute('SELECT * FROM leads ORDER BY id DESC').fetchall()
    h.send_json({'leads': rows_to_dicts(rows)})


def admin_update_lead(h):
    h.require_admin()
    lead_id = h.int_param()
    body = h.json_body()
    status = body.get('status')
    if status not in LEAD_STATUSES:
        raise ApiError(400, '状态不合法，须为 new/contacted/closed')
    note = clean_str(body.get('note'), '备注', 0, 500, required=False)
    row = h.conn.execute('SELECT id FROM leads WHERE id=?', (lead_id,)).fetchone()
    if not row:
        raise ApiError(404, '线索不存在')
    h.conn.execute(
        'UPDATE leads SET status=?, note=?, handled_at=? WHERE id=?',
        (status, note, now_iso(), lead_id))
    h.conn.commit()
    lead = h.conn.execute('SELECT * FROM leads WHERE id=?', (lead_id,)).fetchone()
    h.send_json({'lead': dict(lead)})


router = Router()
router.get('/', lambda h: h.send_html(PAGE))
router.get('/api/services', list_services)
router.get('/api/cases', list_cases)
router.post('/api/leads', create_lead)
router.post('/api/admin/login', admin_login)
router.post('/api/admin/logout', admin_logout)
router.get('/api/admin/me', admin_me)
router.get('/api/admin/leads', admin_list_leads)
router.patch('/api/admin/leads/{id}', admin_update_lead)


class Handler(BaseHandler):
    pass


Handler.router = router
Handler.db_path = DB_PATH


# ---------------------------------------------------------------- 前端单页
# 无外部资源引用：样式与脚本全部内联，数据走 fetch 调上面的 API。

PAGE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>示例科技 · 企业官网样板</title>
<style>
:root{--navy:#0f2a43;--teal:#0e7c86;--ink:#1c2b3a;--muted:#5b6b7c;--bg:#f5f8fa;--card:#fff;--line:#dde6ee}
*{box-sizing:border-box}body{margin:0;font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;color:var(--ink);background:var(--bg);line-height:1.6}
header{background:var(--navy);color:#fff;position:sticky;top:0;z-index:10}
.nav{max-width:1100px;margin:0 auto;padding:14px 20px;display:flex;align-items:center;gap:24px;flex-wrap:wrap}
.logo{font-size:20px;font-weight:700;letter-spacing:1px}.logo span{color:#3ec6d4}
.nav a{color:#cfe3f2;text-decoration:none;font-size:15px}.nav a:hover{color:#fff}
.hero{background:linear-gradient(135deg,var(--navy),#14456b 60%,var(--teal));color:#fff}
.hero-in{max-width:1100px;margin:0 auto;padding:64px 20px}
.hero h1{font-size:38px;margin:0 0 14px;line-height:1.25}
.hero p{max-width:640px;color:#d7e8f5;margin:0 0 26px}
.btn{display:inline-block;background:var(--teal);color:#fff;border:0;padding:12px 26px;border-radius:8px;font-size:16px;cursor:pointer;text-decoration:none}
.btn:hover{background:#0a646d}.btn.ghost{background:transparent;border:1px solid #7fb3c8}
main{max-width:1100px;margin:0 auto;padding:0 20px 60px}
section{padding-top:52px}h2{font-size:26px;margin:0 0 6px}.sub{color:var(--muted);margin:0 0 24px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:18px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:22px}
.card .icon{font-size:26px;color:var(--teal)}
.card h3{margin:10px 0 8px;font-size:18px}.card p{margin:0;color:var(--muted);font-size:14px}
.card .detail{margin-top:10px;color:var(--ink)}
.tag{display:inline-block;background:#e3f2f4;color:var(--teal);border-radius:20px;padding:2px 12px;font-size:12px}
.result{margin-top:12px;padding-top:12px;border-top:1px dashed var(--line);color:var(--navy);font-weight:600;font-size:14px}
form.lead{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:26px;display:grid;grid-template-columns:1fr 1fr;gap:16px}
form.lead .full{grid-column:1/-1}label{display:block;font-size:14px;margin-bottom:6px;color:var(--muted)}
input,textarea,select{width:100%;padding:11px 12px;border:1px solid var(--line);border-radius:8px;font-size:15px;font-family:inherit}
textarea{min-height:110px;resize:vertical}
.hp{position:absolute;left:-9999px;top:-9999px;height:0;overflow:hidden}
.msg{grid-column:1/-1;font-size:14px}.msg.ok{color:#137547}.msg.err{color:#c0392b}
.admin{background:#fff;border:1px solid var(--line);border-radius:12px;padding:26px}
.admin .row{display:flex;gap:12px;flex-wrap:wrap;align-items:center}
.admin input[type=password]{max-width:280px}
table{width:100%;border-collapse:collapse;font-size:14px;margin-top:16px}
th,td{border-bottom:1px solid var(--line);padding:10px 8px;text-align:left;vertical-align:top}
th{color:var(--muted);font-weight:600}td select{width:auto;padding:6px}
footer{background:var(--navy);color:#9db8cc;text-align:center;padding:28px 20px;font-size:13px}
@media(max-width:720px){.hero h1{font-size:28px}form.lead{grid-template-columns:1fr}.nav{gap:14px}
table,thead,tbody,tr,th,td{display:block}thead{display:none}td{border:0;padding:4px 0}tr{border-bottom:1px solid var(--line);padding:10px 0}}
</style>
</head>
<body>
<header><div class="nav">
  <div class="logo">示例<span>科技</span></div>
  <a href="#services">服务</a><a href="#cases">案例</a><a href="#contact">联系我们</a><a href="#admin">管理员</a>
</div></header>
<div class="hero"><div class="hero-in">
  <h1>帮企业把业务搬到线上，<br>稳扎稳打，一步到位</h1>
  <p>网站、小程序、企业系统、数据看板与运维托管。先聊聊您的需求，我们给出可落地的方案与报价。</p>
  <a class="btn" href="#contact">免费咨询</a>
</div></div>
<main>
<section id="services"><h2>我们的服务</h2><p class="sub">以下为演示数据，正式使用请替换为真实服务内容。</p>
  <div class="grid" id="serviceGrid">加载中…</div></section>
<section id="cases"><h2>客户案例</h2><p class="sub">演示案例，效果数字为虚构示例。</p>
  <div class="grid" id="caseGrid">加载中…</div></section>
<section id="contact"><h2>联系我们</h2><p class="sub">留下联系方式，我们会在一个工作日内回复。</p>
  <form class="lead" id="leadForm">
    <div><label>姓名 *</label><input name="name" required maxlength="50" placeholder="怎么称呼您"></div>
    <div><label>公司</label><input name="company" maxlength="100" placeholder="公司名称（选填）"></div>
    <div><label>电话 *</label><input name="phone" required maxlength="20" placeholder="手机号或座机"></div>
    <div><label>邮箱</label><input name="email" type="email" maxlength="100" placeholder="选填"></div>
    <div class="full"><label>咨询内容 *</label><textarea name="message" required maxlength="1000" placeholder="简单描述您的需求，至少 5 个字"></textarea></div>
    <div class="hp" aria-hidden="true"><label>请勿填写</label><input name="website" tabindex="-1" autocomplete="off"></div>
    <div class="msg" id="leadMsg"></div>
    <div class="full"><button class="btn" type="submit">提交咨询</button></div>
  </form></section>
<section id="admin"><h2>管理员</h2><p class="sub">登录后查看与处理咨询线索（演示默认密码 admin123，上线前必须改）。</p>
  <div class="admin">
    <div class="row" id="adminLoginRow">
      <input type="password" id="adminPassword" placeholder="管理员密码">
      <button class="btn" id="adminLoginBtn" type="button">登录</button>
      <span class="msg err" id="adminMsg"></span>
    </div>
    <div id="adminPanel" style="display:none">
      <div class="row">
        <select id="statusFilter" style="width:auto">
          <option value="">全部线索</option><option value="new">待跟进</option>
          <option value="contacted">已联系</option><option value="closed">已关闭</option>
        </select>
        <button class="btn ghost" id="adminLogoutBtn" type="button" style="color:var(--navy);border-color:var(--line)">退出登录</button>
      </div>
      <table><thead><tr><th>时间</th><th>姓名/公司</th><th>联系方式</th><th>咨询内容</th><th>状态</th></tr></thead>
      <tbody id="leadRows"></tbody></table>
    </div>
  </div></section>
</main>
<footer>示例科技 · 企业官网开源样板，本站服务、案例均为虚构演示数据</footer>
<script>
__ESC_JS__
function api(path, opts){
  opts = opts || {}; opts.headers = {'Content-Type':'application/json'};
  return fetch(path, opts).then(function(r){
    return r.json().then(function(d){ if(!r.ok) throw new Error(d.error || ('请求失败 '+r.status)); return d; });
  });
}
api('/api/services').then(function(d){
  document.getElementById('serviceGrid').innerHTML = d.services.map(function(s){
    return '<div class="card"><div class="icon">'+esc(s.icon)+'</div><h3>'+esc(s.title)+'</h3>'
      +'<p>'+esc(s.summary)+'</p><p class="detail">'+esc(s.detail)+'</p></div>';
  }).join('');
});
api('/api/cases').then(function(d){
  document.getElementById('caseGrid').innerHTML = d.cases.map(function(c){
    return '<div class="card"><span class="tag">'+esc(c.industry)+'</span><h3>'+esc(c.title)+'</h3>'
      +'<p>'+esc(c.summary)+'</p><div class="result">'+esc(c.result)+'</div></div>';
  }).join('');
});
document.getElementById('leadForm').addEventListener('submit', function(ev){
  ev.preventDefault();
  var f = ev.target, msg = document.getElementById('leadMsg');
  var data = {name:f.name.value, company:f.company.value, phone:f.phone.value,
              email:f.email.value, message:f.message.value, website:f.website.value};
  api('/api/leads', {method:'POST', body:JSON.stringify(data)}).then(function(d){
    msg.className = 'msg ok'; msg.textContent = d.message; f.reset();
  }).catch(function(e){ msg.className = 'msg err'; msg.textContent = e.message; });
});
var STATUS_LABEL = {new:'待跟进', contacted:'已联系', closed:'已关闭'};
function loadLeads(){
  var st = document.getElementById('statusFilter').value;
  api('/api/admin/leads' + (st ? '?status='+st : '')).then(function(d){
    document.getElementById('leadRows').innerHTML = d.leads.map(function(l){
      var opts = Object.keys(STATUS_LABEL).map(function(k){
        return '<option value="'+k+'"'+(k===l.status?' selected':'')+'>'+STATUS_LABEL[k]+'</option>';
      }).join('');
      return '<tr><td>'+esc(l.created_at)+'</td><td>'+esc(l.name)
        +(l.company ? '<br>'+esc(l.company) : '')+'</td><td>'+esc(l.phone)
        +(l.email ? '<br>'+esc(l.email) : '')+'</td><td>'+esc(l.message)+'</td>'
        +'<td><select data-lead="'+l.id+'">'+opts+'</select></td></tr>';
    }).join('') || '<tr><td colspan="5">暂无线索</td></tr>';
    Array.prototype.forEach.call(document.querySelectorAll('select[data-lead]'), function(sel){
      sel.addEventListener('change', function(){
        api('/api/admin/leads/'+sel.getAttribute('data-lead'),
            {method:'PATCH', body:JSON.stringify({status:sel.value})})
          .catch(function(e){ alert(e.message); loadLeads(); });
      });
    });
  });
}
function showAdmin(loggedIn){
  document.getElementById('adminLoginRow').style.display = loggedIn ? 'none' : 'flex';
  document.getElementById('adminPanel').style.display = loggedIn ? 'block' : 'none';
  if(loggedIn) loadLeads();
}
document.getElementById('adminLoginBtn').addEventListener('click', function(){
  api('/api/admin/login', {method:'POST',
    body:JSON.stringify({password:document.getElementById('adminPassword').value})})
    .then(function(){ showAdmin(true); })
    .catch(function(e){ document.getElementById('adminMsg').textContent = e.message; });
});
document.getElementById('adminLogoutBtn').addEventListener('click', function(){
  api('/api/admin/logout', {method:'POST', body:'{}'}).then(function(){ showAdmin(false); });
});
document.getElementById('statusFilter').addEventListener('change', loadLeads);
api('/api/admin/me').then(function(d){ showAdmin(d.admin); });
</script>
</body>
</html>
""".replace('__ESC_JS__', ESC_JS)


def main():
    init()
    serve(Handler, 8901, 'corp-site 企业官网样板')


if __name__ == '__main__':
    main()
