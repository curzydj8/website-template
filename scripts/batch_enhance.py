#!/usr/bin/env python3
"""Batch 1-3 enhancements (pure open source, free, no monetization).

Batch 1: per-template ZIP download + auto thumbnails (SVG 3-device mock;
         real PNG screenshots added by scripts/screenshot_thumbs.py when a
         headless browser is available) + privacy-local analytics
         (localStorage only, exportable, no external tracking).
Batch 2: category hub pages + encyclopedia referral links (crozz.me books).
Batch 3: feedback widget (local + GitHub issue link) + star ratings (local).
Acceptance pipeline lives in scripts/accept_templates.py.
Run after build_templates.py + redesign_templates.py. Idempotent-ish:
index injections are marker-guarded; run build+redesign first for a clean index.
"""
import html, json, os, re, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TPL = os.path.join(ROOT, "templates")
esc = lambda s: html.escape(str(s))

# category -> related crozz.me encyclopedia / section (referral, batch 2)
ENCYC = {
 "SaaS 官网": [("REST API 百科", "https://crozz.me/rest-api/"), ("Node.js 百科", "https://crozz.me/nodejs/")],
 "个人作品集": [("GlobalHub 资源导航", "https://crozz.me/globalhub/")],
 "博客资讯": [("WordPress 百科", "https://crozz.me/wordpress/"), ("亚洲新闻", "https://crozz.me/news/")],
 "后台控制台": [("Prometheus+Grafana 百科", "https://crozz.me/prometheus-grafana/"), ("PostgreSQL 百科", "https://crozz.me/postgresql/")],
 "工具状态页": [("GlobalHub 工具导航", "https://crozz.me/globalhub/")],
 "政务门户": [("Ubuntu 企业手册", "https://crozz.me/ubuntu-enterprise/")],
 "文档帮助": [("Git 百科", "https://crozz.me/git/"), ("Docker+K8s 百科", "https://crozz.me/docker-k8s/")],
 "电商独立站": [("Redis 百科", "https://crozz.me/redis/"), ("MySQL/SQL 百科", "https://crozz.me/sql/")],
 "社区门户": [("GlobalHub 资源导航", "https://crozz.me/globalhub/")],
 "营销官网": [("Nginx 百科", "https://crozz.me/nginx/"), ("Cloudflare 百科", "https://crozz.me/cloudflare/")],
 "营销落地页": [("WebSocket 百科", "https://crozz.me/websocket/")],
 "行业服务站": [("crozz.me 首页", "https://crozz.me/"), ("GlobalHub 资源导航", "https://crozz.me/globalhub/")],
}
HUB_SLUG = {"SaaS 官网":"saas","个人作品集":"portfolio","博客资讯":"blog","后台控制台":"admin",
 "工具状态页":"utility","政务门户":"gov","文档帮助":"docs","电商独立站":"shop","社区门户":"community",
 "营销官网":"corp","营销落地页":"landing","行业服务站":"industry"}

def thumb_svg(m):
    p = m["design"]["palette"]; glyph = esc(m["design"]["glyph"])
    name = esc(m["brand"]); style = esc(m["design"]["styleName"])
    def frame(x, y, w, h, r):
        return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{p["bg"]}" stroke="{p["accent"]}" stroke-width="3"/>'
                f'<rect x="{x+10}" y="{y+10}" width="{w*0.45:.0f}" height="10" rx="5" fill="{p["accent"]}"/>'
                f'<rect x="{x+10}" y="{y+28}" width="{w-20}" height="{h*0.34:.0f}" rx="8" fill="{p["accent2"]}"/>'
                f'<rect x="{x+10}" y="{y+h-34}" width="{w*0.4:.0f}" height="14" rx="7" fill="{p["accent"]}"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 360">'
            f'<rect width="640" height="360" fill="{p["accent2"]}"/>'
            + frame(28, 36, 380, 250, 14) + frame(428, 70, 110, 216, 12) + frame(552, 96, 62, 190, 10)
            + f'<circle cx="86" cy="316" r="26" fill="{p["accent"]}"/>'
              f'<text x="86" y="327" font-size="26" font-weight="900" fill="#fff" text-anchor="middle" font-family="sans-serif">{glyph}</text>'
              f'<text x="126" y="312" font-size="24" font-weight="800" fill="{p["ink"]}" font-family="sans-serif">{name}</text>'
              f'<text x="126" y="336" font-size="15" fill="{p["ink"]}" opacity="0.7" font-family="sans-serif">{style} · 桌面/平板/手机三端</text></svg>')

def main():
    cat = json.load(open(os.path.join(TPL, "catalog.json"), encoding="utf-8"))
    os.makedirs(os.path.join(TPL, "downloads"), exist_ok=True)
    os.makedirs(os.path.join(TPL, "thumbs"), exist_ok=True)
    os.makedirs(os.path.join(TPL, "hub"), exist_ok=True)
    for m in cat["templates"]:
        slug = m["slug"]
        m["download"] = f"downloads/{slug}.zip"
        m["thumbnail"] = f"thumbs/{slug}.svg"
        m["screenshot"] = f"thumbs/{slug}.png"
        with open(os.path.join(TPL, "thumbs", slug + ".svg"), "w", encoding="utf-8") as fh:
            fh.write(thumb_svg(m))
        readme = (f"# {m['brand']} · {m['name']}模板\n\n{m['tagline']}\n\n{m['description']}\n\n"
                  f"- 设计：{m['design']['styleName']}（原创，风格方向参考 globalhub 各类官网，不复制）\n"
                  f"- 分类：{m['category']['primary']} › {m['category']['secondary']} › {m['category']['tertiary']}\n"
                  f"- 三端同步：桌面 >1024 / 平板 641-1024 / 手机 ≤640\n"
                  f"- 许可：MIT，纯开源免费\n\n直接打开 index.html 即可预览，改文案与配色变量即可使用。\n")
        zpath = os.path.join(TPL, "downloads", slug + ".zip")
        page = open(os.path.join(TPL, slug, "index.html"), encoding="utf-8").read()
        page = page.replace('href="../index.html"',
                            'href="https://curzydj8.github.io/website-template/templates/"')
        with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr(f"{slug}/index.html", page)
            z.writestr(f"{slug}/template.json", json.dumps(m, ensure_ascii=False, indent=1))
            z.writestr(f"{slug}/README.md", readme)
            z.writestr(f"{slug}/LICENSE",
                       open(os.path.join(ROOT, "LICENSE"), encoding="utf-8").read())
        with open(os.path.join(TPL, slug, "template.json"), "w", encoding="utf-8") as fh:
            json.dump(m, fh, ensure_ascii=False, indent=1)
    with open(os.path.join(TPL, "catalog.json"), "w", encoding="utf-8") as fh:
        json.dump(cat, fh, ensure_ascii=False, indent=1)

    # ---- hub pages (batch 2) ----
    primaries = sorted({m["category"]["primary"] for m in cat["templates"]})
    for prim in primaries:
        items = [m for m in cat["templates"] if m["category"]["primary"] == prim]
        cards = "".join(
            f'<div class="card"><img src="../thumbs/{m["slug"]}.svg" alt="{esc(m["brand"])} 三端缩略图" loading="lazy" style="width:100%;border-radius:12px">'
            f'<p class="meta">{esc(m["category"]["secondary"])} › {esc(m["category"]["tertiary"])} · {esc(m["design"]["styleName"])}</p>'
            f'<h3>{esc(m["name"])} · {esc(m["brand"])}</h3><p class="meta">{esc(m["tagline"])}</p>'
            f'<p><a href="../preview.html?slug={m["slug"]}">三端预览</a> · <a href="../{m["slug"]}/index.html">打开模板</a> · '
            f'<a href="../downloads/{m["slug"]}.zip" download>下载 ZIP</a></p></div>' for m in items)
        enc = "".join(f'<li><a href="{u}">{esc(n)}</a></li>' for n, u in ENCYC.get(prim, []))
        page = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(prim)}模板 · 开源模板库</title><meta name="description" content="{esc(prim)}分类下的原创开源模板，纯免费，MIT 许可。">
<style>body{{font-family:-apple-system,'PingFang SC','Microsoft YaHei',sans-serif;margin:0;background:#f7f7f5;color:#1c2430;line-height:1.65}}
.wrap{{max-width:1120px;margin:0 auto;padding:28px 20px 60px}}a{{color:#2563eb;text-decoration:none}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:18px}}
.card{{background:#fff;border:1px solid #e4e4e0;border-radius:18px;padding:20px}}.meta{{opacity:.72;font-size:14px}}
@media(max-width:640px){{.grid{{grid-template-columns:1fr}}}}</style></head><body><div class="wrap">
<p><a href="../index.html">← 模板库首页</a></p><h1>{esc(prim)}模板（{len(items)} 个）</h1>
<p>全部原创、纯开源免费（MIT）。每个模板桌面/平板/手机三端同步，可下载 ZIP 直接使用。</p>
<div class="grid">{cards}</div>
<h2>相关百科（crozz.me）</h2><ul>{enc}</ul>
</div></body></html>"""
        with open(os.path.join(TPL, "hub", HUB_SLUG[prim] + ".html"), "w", encoding="utf-8") as fh:
            fh.write(page)

    # ---- index injections: thumbs+zip on cards, hub links, analytics, feedback ----
    idx_path = os.path.join(TPL, "index.html")
    idx = open(idx_path, encoding="utf-8").read()
    if "batch-enhance" not in idx:
        for m in cat["templates"]:
            marker = f'data-slug="{m["slug"]}"'
            pos = idx.find(marker)
            if pos < 0: continue
            card_end = idx.find("</h3>", pos)
            img = (f'<img src="thumbs/{m["slug"]}.svg" alt="{esc(m["brand"])} 三端缩略图" loading="lazy" '
                   f'style="width:100%;border-radius:12px;margin-bottom:12px">')
            # insert img right after opening card div tag
            gt = idx.find(">", pos)
            idx = idx[:gt+1] + img + idx[gt+1:]
            # download link after style-name paragraph
            pos2 = idx.find("dx-style-name", pos)
            endp = idx.find("</p>", pos2)
            dl = (f'<p class="meta"><a href="downloads/{m["slug"]}.zip" download data-dl="{m["slug"]}">⬇ 下载 ZIP（免费）</a>'
                  f' · <span class="stars" data-star="{m["slug"]}" role="group" aria-label="评分">'
                  + "".join(f'<button type="button" data-v="{i}" aria-label="{i} 星" style="border:0;background:none;cursor:pointer;font-size:16px;padding:0 1px">☆</button>' for i in range(1, 6))
                  + "</span></p>")
            idx = idx[:endp+4] + dl + idx[endp+4:]
        hub_links = " · ".join(f'<a href="hub/{HUB_SLUG[p]}.html">{esc(p)}</a>' for p in primaries)
        enc_all = " · ".join(f'<a href="{u}">{esc(n)}</a>' for v in ENCYC.values() for n, u in v[:1])
        widget = f"""
<section id="batch-enhance" style="padding:44px 0">
<h2>分类 Hub</h2><p class="sub">{hub_links}</p>
<h2>相关百科导流（crozz.me）</h2><p class="sub">{enc_all}</p>
<h2>反馈</h2><p class="sub">纯开源免费项目。意见可存本地，或去 GitHub 提 Issue。</p>
<form id="fbForm" style="display:grid;gap:10px;max-width:520px">
<label>你希望增加哪类模板 / 改进什么？<textarea id="fbText" rows="3" style="width:100%;padding:12px;border-radius:12px"></textarea></label>
<p><button class="btn" type="submit">保存反馈（本地）</button>
<a class="btn ghost" href="https://github.com/curzydj8/website-template/issues/new" target="_blank" rel="noopener">GitHub 提 Issue</a></p>
<p class="meta" id="fbMsg" role="status"></p></form>
<h2>本地埋点（隐私）</h2>
<p class="sub">只统计本机浏览/下载/评分，存浏览器 localStorage，不上传任何服务器。</p>
<p class="meta" id="analyticsOut">—</p>
<p><button class="toolbtn" id="analyticsExport" type="button">导出埋点 JSON</button>
<button class="toolbtn" id="analyticsClear" type="button">清空</button></p>
</section>
<script>
(function(){{
function load(){{try{{return JSON.parse(localStorage.getItem('tpl-analytics')||'{{}}')}}catch(e){{return {{}}}}}}
function save(a){{try{{localStorage.setItem('tpl-analytics',JSON.stringify(a))}}catch(e){{}}}}
var a=load();a.views=(a.views||0)+1;a.lastView=new Date().toISOString();save(a);
document.querySelectorAll('[data-dl]').forEach(function(el){{el.addEventListener('click',function(){{
 var a=load();a.downloads=a.downloads||{{}};a.downloads[el.dataset.dl]=(a.downloads[el.dataset.dl]||0)+1;save(a);render()}})}});
document.querySelectorAll('.stars').forEach(function(g){{var slug=g.dataset.star;
 function paint(){{var a=load();var v=(a.ratings||{{}})[slug]||0;
  g.querySelectorAll('button').forEach(function(b){{b.textContent=(+b.dataset.v<=v?'★':'☆')}})}}
 g.querySelectorAll('button').forEach(function(b){{b.onclick=function(){{var a=load();a.ratings=a.ratings||{{}};
  a.ratings[slug]=+b.dataset.v;save(a);paint();render()}}}});paint()}});
function render(){{var a=load();var dl=Object.values(a.downloads||{{}}).reduce(function(s,n){{return s+n}},0);
 var rt=Object.keys(a.ratings||{{}}).length;
 document.getElementById('analyticsOut').textContent='本机浏览 '+a.views+' 次 · 下载 '+dl+' 次 · 已评分 '+rt+' 个模板'}}
render();
document.getElementById('analyticsExport').onclick=function(){{var blob=new Blob([JSON.stringify(load(),null,1)],{{type:'application/json'}});
 var aEl=document.createElement('a');aEl.href=URL.createObjectURL(blob);aEl.download='tpl-analytics.json';aEl.click()}};
document.getElementById('analyticsClear').onclick=function(){{try{{localStorage.removeItem('tpl-analytics')}}catch(e){{}}render()}};
document.getElementById('fbForm').onsubmit=function(e){{e.preventDefault();
 var t=document.getElementById('fbText').value.trim();if(!t)return;
 var a=load();a.feedback=a.feedback||[];a.feedback.push({{text:t,at:new Date().toISOString()}});save(a);
 document.getElementById('fbMsg').textContent='已保存到本地（共 '+a.feedback.length+' 条）。想让作者看到，请用 GitHub Issue。';
 document.getElementById('fbText').value=''}};
}})();
</script>"""
        idx = idx.replace("</main>", widget + "</main>", 1) if "</main>" in idx else idx.replace("</body>", widget + "</body>", 1)
        open(idx_path, "w", encoding="utf-8").write(idx)
    print("note: run scripts/label_delivery.py to refresh delivery labels/badges/SHA256SUMS")
    print(f"batch enhance done: templates={len(cat['templates'])} hubs={len(primaries)} zips+thumbs generated")

if __name__ == "__main__":
    main()
