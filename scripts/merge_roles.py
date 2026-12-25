#!/usr/bin/env python3
"""Merge 7-level registration/role permissions into every template (v2.2).

Idempotent: re-running replaces the injected block between markers.
Per template type the wording adapts (what guests browse, what members
unlock, what contributors submit, what editors review). Also updates
template.json + catalog.json (features/authRoles/version) and rebuilds
each download ZIP. Pure open source, no paid tiers.
"""
import html, json, os, re, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TPL = os.path.join(ROOT, "templates")
START, END = "<!-- roles7:start -->", "<!-- roles7:end -->"

# secondary category -> (browse, user, member, contributor, editor)
ADAPT = {
 "电商": ("浏览商品与活动", "下单、收藏、评价、查订单", "内测新品与专属优惠券", "晒单投稿、编辑自己的评价", "商品/订单/评价审核与上下架"),
 "博客": ("阅读公开文章", "收藏、评分、评论、订阅", "抢先读内测专栏、投稿", "发表文章、编辑自己的稿件", "审稿、排版发布、评论管理"),
 "SaaS": ("看产品介绍与定价", "开通试用、收藏方案、提工单", "内测功能与高级报表", "提交模板/插件、编辑自己的作品", "功能开关、内容与工单审核"),
 "后台": ("看演示数据", "查看授权范围内的报表", "内测模块与批量导出", "提交报表模板、编辑自己的配置", "数据审核、配置发布、审计查看"),
 "文档": ("阅读公开文档", "收藏、反馈、订阅更新", "内测文档与离线包", "提交文档修订、编辑自己的条目", "文档审核、版本发布"),
 "社区": ("浏览公开帖子", "发帖、评论、收藏、关注", "内测板块与活动优先报名", "精华投稿、编辑自己的帖子", "帖子审核、版务与评论管理"),
 "政务": ("查询公开办事指南", "预约、收藏事项、查进度", "材料预审与优先窗口", "提交便民信息、编辑自己的申报", "事项审核、公告发布"),
 "教育": ("浏览课程与招生信息", "报名、收藏课程、留言咨询", "内测课程与学习资料包", "分享学习笔记、编辑自己的投稿", "课程审核、学员与内容管理"),
 "医疗": ("查看科室与医生介绍", "在线预约、收藏、查报告入口", "复诊提醒与健康档案", "提交健康问答、编辑自己的记录", "排班/公告审核、咨询管理"),
 "房产": ("浏览房源", "收藏、预约看房、价格提醒", "内测房源与成交数据", "发布房源线索、编辑自己的房源", "房源审核、上下架管理"),
 "餐厅": ("看菜单与门店信息", "订座、点餐、收藏、评价", "内测新菜与会员日活动", "晒单投稿、编辑自己的评价", "菜单/订单/评价审核"),
 "旅行酒店": ("浏览线路与房型", "预订、收藏、查订单", "内测线路与专属房价", "游记投稿、编辑自己的行程", "产品审核、订单管理"),
 "活动": ("浏览活动信息", "报名、收藏、查票务", "内测活动与优先购票", "提交活动方案、编辑自己的活动", "活动审核、票务管理"),
 "招聘": ("浏览职位", "投递、收藏职位、订阅提醒", "内测职位与简历优化", "发布职位线索、编辑自己的简历", "职位审核、企业管理"),
 "作品集": ("浏览公开作品", "收藏、留言、预约合作", "内测作品与源文件", "提交作品、编辑自己的作品集", "作品审核、评论管理"),
 "企业站": ("浏览公司与服务介绍", "留言咨询、下载资料、订阅", "内测方案与行业报告", "提交合作案例、编辑自己的资料", "内容审核、线索管理"),
 "落地页": ("浏览产品介绍", "注册试用、领取资料", "内测资格与优先体验", "提交使用反馈、编辑自己的案例", "页面内容与线索审核"),
 "工具页": ("使用公开功能", "保存记录、收藏、反馈", "内测功能与高级额度", "提交工具/模板、编辑自己的作品", "内容审核、配置发布"),
 "游戏": ("浏览游戏介绍", "预约、收藏、参与测试报名", "内测资格与专属道具", "提交攻略/Mod、编辑自己的作品", "内容审核、活动管理"),
 "音乐": ("试听公开曲目", "收藏、关注、留言", "内测新歌与演出优先票", "上传作品、编辑自己的专辑", "作品审核、演出管理"),
 "汽车": ("浏览车型与报价", "预约试驾、收藏、询价", "内测新车与专属金融方案", "车主投稿、编辑自己的用车记录", "车型/线索审核管理"),
 "家居": ("浏览案例与产品", "收藏、预约量房、询价", "内测新品与设计方案包", "晒家投稿、编辑自己的案例", "案例审核、线索管理"),
}
DEFAULT = ("浏览公开内容", "收藏、评分、评论、改资料", "内测内容与投稿资格", "投稿、编辑自己的投稿", "内容审核与发布管理")

LEVELS = [
 ("L0", "guest", "游客", "未登录默认"),
 ("L1", "user", "注册用户", "自助注册"),
 ("L2", "member", "活跃会员", "积分 ≥ 100 自动升级"),
 ("L3", "contributor", "贡献者", "投稿审核通过自动升级"),
 ("L4", "editor", "编辑", "管理员人工授予"),
 ("L5", "admin", "管理员", "仅超级管理员授予"),
 ("L6", "super_admin", "超级管理员", "仅超级管理员授予"),
]

def adapt(m):
    return ADAPT.get(m["category"]["secondary"], DEFAULT)

def section(m):
    browse, user, member, contrib, editor = adapt(m)
    brand = html.escape(m["brand"]); name = html.escape(m["name"])
    descs = [browse, user, member, contrib, editor,
             "编辑全部权限 + 用户管理、内容删除",
             "全部权限，含授予管理员/超级管理员"]
    cards = "".join(
        f'<div class="r7card"><span class="r7badge">{lv} · {role}</span>'
        f'<h3>{zh}</h3><p class="meta">{html.escape(d)}</p>'
        f'<p class="meta">获得方式：{how}</p>'
        f'<button type="button" class="r7btn" data-role="{lv} {zh}（{role}）">以此等级预览</button></div>'
        for (lv, role, zh, how), d in zip(LEVELS, descs))
    rows_data = [
        (browse, 0), (user, 1), (member, 2), (contrib, 3), (editor, 4),
        ("用户管理、内容删除", 5), ("授予管理员/超级管理员、系统级配置", 6),
    ]
    head = "".join(f"<th>{lv}<br>{zh}</th>" for lv, _, zh, _ in LEVELS)
    rows = ""
    for label, minlv in rows_data:
        cells = "".join(f"<td>{'✓' if i >= minlv else '—'}</td>" for i in range(7))
        rows += f"<tr><th scope=\"row\">{html.escape(label)}</th>{cells}</tr>"
    return f"""{START}
<section id="roles" aria-label="注册分级与权限">
<style>
.r7grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:14px 0}}
.r7card{{border:1px solid var(--ac);border-radius:12px;padding:14px;background:var(--bg)}}
.r7badge{{display:inline-block;background:var(--ac2);color:var(--ink);border:1px solid var(--ac);border-radius:999px;padding:2px 10px;font-size:.82em;font-weight:700}}
.r7btn{{margin-top:8px;cursor:pointer;background:var(--ac2);color:var(--ink);border:1px solid var(--ac);border-radius:8px;padding:6px 12px}}
.r7wrap{{overflow-x:auto;margin:14px 0}}
.r7table{{border-collapse:collapse;min-width:640px;width:100%}}
.r7table th,.r7table td{{border:1px solid var(--ac);padding:8px;text-align:center}}
.r7table th[scope=row]{{text-align:left}}
.r7form{{display:flex;flex-wrap:wrap;gap:10px;align-items:end;margin:14px 0}}
.r7form label{{display:flex;flex-direction:column;gap:4px}}
.r7form input{{padding:9px 12px;border:1px solid var(--ac);border-radius:8px;background:var(--bg);color:var(--ink)}}
</style>
<h2>注册分级与权限</h2>
<p class="sub">{brand}（{name}）七级分级：游客 → 注册用户 → 活跃会员 → 贡献者 → 编辑 → 管理员 → 超级管理员。纯开源免费，荣誉与贡献驱动，不收费、无付费会员；积分自动升级，高权限人工授予。</p>
<p>当前等级标识：<span class="r7badge" id="r7current">L0 游客（guest）</span>
<a class="r7btn" href="#roles-register">注册</a> <a class="r7btn" href="#roles-register">登录</a></p>
<div class="r7grid">{cards}</div>
<div class="r7wrap"><table class="r7table" aria-label="权限矩阵">
<thead><tr><th scope="col">权限 \\ 等级</th>{head}</tr></thead><tbody>{rows}</tbody></table></div>
<p class="meta">升级路径：收藏 +2 分、首次评分 +5 分、投稿审核通过 +50 分；积分 ≥ 100 自动升活跃会员，投稿通过自动升贡献者；编辑及以上人工授予，管理员与超级管理员只能由超级管理员授予。停用账号立即失效并禁止登录，权限在后端逐接口校验，不靠前端隐藏按钮。</p>
<form class="r7form" id="roles-register" aria-label="注册登录入口（演示）">
<label>用户名<input name="r7user" required minlength="3" maxlength="32" pattern="[A-Za-z0-9_\-]+" autocomplete="username" placeholder="3-32 位字母/数字/下划线"></label>
<label>密码<input name="r7pass" type="password" required minlength="8" autocomplete="new-password" placeholder="≥8 位，含字母和数字"></label>
<button type="submit" class="r7btn">注册并登录（演示）</button>
<span class="meta" id="r7msg" aria-live="polite">演示入口：只在本机校验并标记等级，不上传；正式接入仓库后端 POST /api/register 与 /api/roles。</span>
</form>
<script>
(function(){{
var cur=document.getElementById('r7current'),msg=document.getElementById('r7msg');
document.querySelectorAll('[data-role]').forEach(function(b){{b.addEventListener('click',function(){{cur.textContent=b.dataset.role;msg.textContent='已切换预览等级：'+b.dataset.role;}});}});
document.getElementById('roles-register').addEventListener('submit',function(e){{e.preventDefault();
var u=this.r7user.value.trim(),p=this.r7pass.value;
if(!/^[A-Za-z0-9_-]{{3,32}}$/.test(u)){{msg.textContent='用户名需 3-32 位字母/数字/下划线/连字符。';return;}}
if(p.length<8||!/[A-Za-z]/.test(p)||!/[0-9]/.test(p)){{msg.textContent='密码需 ≥8 位且含字母和数字。';return;}}
cur.textContent='L1 注册用户（user）· '+u;msg.textContent='演示注册成功，当前等级 L1 注册用户；正式环境由后端创建账号并下发会话。';}});
}})();
</script>
</section>
{END}
"""

def main():
    cat_path = os.path.join(TPL, "catalog.json")
    cat = json.load(open(cat_path, encoding="utf-8"))
    for m in cat["templates"]:
        slug = m["slug"]; d = os.path.join(TPL, slug)
        hp = os.path.join(d, "index.html")
        h = open(hp, encoding="utf-8").read()
        block = section(m)
        # strip previous injection, then de-duplicate any pre-existing id="roles"
        h = re.sub(re.escape(START) + r".*?" + re.escape(END) + r"\n?", "", h, flags=re.S)
        h = h.replace('id="roles"', 'id="roles-overview"')
        anchor = '<section aria-label="五层构成">'
        if anchor in h:
            h = h.replace(anchor, block + anchor, 1)
        else:
            h = h.replace('<footer class="foot"', block + '<footer class="foot"', 1)
        if 'href="#roles"' not in h and "</nav>" in h:
            h = h.replace("</nav>", '<a href="#roles">注册分级</a></nav>', 1)
        open(hp, "w", encoding="utf-8").write(h)
        # metadata
        browse, user, member, contrib, editor = adapt(m)
        m["version"] = "2.2.0"
        if "auth-roles-7level" not in m["features"]:
            m["features"].append("auth-roles-7level")
        m["authRoles"] = {
            "levels": [f"{lv} {role} {zh}" for lv, role, zh, _ in LEVELS],
            "adapted": {"guest": browse, "user": user, "member": member,
                        "contributor": contrib, "editor": editor},
            "registerEntry": "#roles-register",
            "backend": "POST /api/register · GET /api/roles · GET /api/me",
            "paid": False,
        }
        ly = m.get("layers", {})
        if "backend" in ly:
            ly["backend"]["auth"] = "七级注册分级（guest→super_admin），后端逐接口校验"
        if "admin" in ly:
            ly["admin"]["users"] = "用户列表/等级调整/停用/投稿审核队列"
        json.dump(m, open(os.path.join(d, "template.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        # rebuild ZIP preserving README/LICENSE
        zp = os.path.join(TPL, "downloads", slug + ".zip")
        old = {}
        if os.path.isfile(zp):
            with zipfile.ZipFile(zp) as z:
                for n in z.namelist():
                    if n.endswith(("README.md", "LICENSE")):
                        old[n] = z.read(n)
        readme = old.get(f"{slug}/README.md", b"").decode("utf-8", "ignore")
        if "注册分级" not in readme:
            readme += ("\n- 注册分级：七级 guest→user→member→contributor→editor→admin→super_admin，"
                       "含权限矩阵与注册/登录入口（页面 #roles），纯开源免费\n")
        lic = old.get(f"{slug}/LICENSE") or open(os.path.join(ROOT, "LICENSE"), "rb").read()
        with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(hp, f"{slug}/index.html")
            z.write(os.path.join(d, "template.json"), f"{slug}/template.json")
            z.writestr(f"{slug}/README.md", readme)
            z.writestr(f"{slug}/LICENSE", lic)
    cat["designVersion"] = "2.2.0"
    json.dump(cat, open(cat_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"merged roles7 into {len(cat['templates'])} templates")

if __name__ == "__main__":
    main()
