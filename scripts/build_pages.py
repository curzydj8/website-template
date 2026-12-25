#!/usr/bin/env python3
"""Pages 静态构建(阶段3): 生成 dist/ 供 GitHub Pages 托管。

产出结构(全部相对路径, 可挂在任意子路径下):
  dist/index.html       首页(入口 + 统计)
  dist/dashboard.html   看板(catalog 真实数据: 分类/风格/质量/交付状态)
  dist/templates/       模板库原样拷贝(索引/预览/hub/downloads/catalog.json)
  dist/docs/            文档(docs/*.md + README + templates/*.md 渲染为 HTML)
  dist/404.html         Pages 404 页
  dist/sitemap.xml      站点地图(绝对 URL, base 见 --base-url)
  dist/robots.txt / .nojekyll / build-manifest.json

与旧 scripts/export_static.py 的区别: 不种 DB、不导文章页, 只做模板库 +
看板 + 文档; 后台/API/登录仍需本地运行 server.py, Pages 上没有(页面里明说)。
构建先写临时目录并校验关键页, 通过后才原子替换 dist/, 失败不毁旧产物。

用法: python3 scripts/build_pages.py [--out dist] [--base-url URL]
      python3 scripts/build_pages.py --check-only [--out dist]
"""
import argparse
import collections
import html
import json
import os
import re
import shutil
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_BASE = "https://curzydj8.github.io/website-template"

CSS = """
:root{--bg:#fff;--fg:#111827;--mut:#5b6472;--card:#f6f7f9;--line:#e2e5ea;--acc:#2563eb}
@media(prefers-color-scheme:dark){:root{--bg:#0f1216;--fg:#e8ebef;--mut:#9aa3af;--card:#171c22;--line:#262d36;--acc:#60a5fa}}
*{box-sizing:border-box}body{margin:0;font:16px/1.65 system-ui,-apple-system,"Segoe UI",sans-serif;background:var(--bg);color:var(--fg)}
header{border-bottom:1px solid var(--line);padding:14px 20px;display:flex;gap:18px;flex-wrap:wrap;align-items:center}
header .logo{font-weight:700}header a{color:var(--fg);text-decoration:none}header nav a{color:var(--mut);margin-right:14px}
header nav a:hover{color:var(--acc)}main{max-width:1080px;margin:0 auto;padding:28px 20px 56px}
footer{border-top:1px solid var(--line);padding:18px 20px;color:var(--mut);font-size:14px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:14px;margin:18px 0}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px}
.card h3{margin:0 0 6px}.card p{margin:0;color:var(--mut);font-size:14px}
.stat{font-size:30px;font-weight:700}.mut{color:var(--mut)}a{color:var(--acc)}
table{border-collapse:collapse;width:100%;margin:14px 0}th,td{border:1px solid var(--line);padding:7px 10px;text-align:left;font-size:14px}
.bar{height:8px;background:var(--line);border-radius:4px;min-width:90px}.bar i{display:block;height:8px;background:var(--acc);border-radius:4px}
pre{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:12px;overflow:auto}
code{font-family:ui-monospace,Menlo,Consolas,monospace;font-size:.92em}
blockquote{border-left:3px solid var(--line);margin:12px 0;padding:2px 14px;color:var(--mut)}
.note{border:1px solid var(--line);border-radius:12px;padding:14px 16px;background:var(--card)}
"""


def esc(x):
    return html.escape(str(x if x is not None else ""), quote=True)


def shell(title, body, prefix=""):
    nav = "".join(
        f'<a href="{prefix}{href}">{label}</a>'
        for href, label in [("index.html", "首页"), ("templates/index.html", "模板库"),
                            ("dashboard.html", "看板"), ("docs/index.html", "文档")])
    return (
        '<!doctype html><html lang="zh"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{esc(title)} · website-template</title>"
        '<meta name="description" content="原创开源网站模板库: 模板预览、分类看板与文档">'
        f"<style>{CSS}</style></head><body>"
        f'<header><a class="logo" href="{prefix}index.html">website-template</a>'
        f"<nav>{nav}</nav></header><main>{body}</main>"
        "<footer>纯开源不收费 · MIT · 模板为原创单文件页面; 后台/API/登录需本地运行 "
        "server.py, 本静态站不含后端。</footer></body></html>")


# ---- 极简 Markdown 渲染(只够本站文档: 标题/列表/代码/表格/链接/引用) ----

def _inline(text, link_map, src_dir):
    text = esc(text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)

    def link(m):
        label, href = m.group(1), m.group(2)
        if href.endswith(".md") and not href.startswith(("http://", "https://")):
            target = os.path.normpath(os.path.join(src_dir, href))
            if target in link_map:
                href = link_map[target]
        return f'<a href="{href}">{label}</a>'

    return re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, text)


def md_to_html(md, link_map, src_dir):
    out, lines, i = [], md.splitlines(), 0
    while i < len(lines):
        line = lines[i]
        if line.strip().startswith("```"):
            buf = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                buf.append(lines[i]); i += 1
            i += 1
            out.append("<pre><code>" + esc("\n".join(buf)) + "</code></pre>")
            continue
        if re.match(r"^\s*\|.*\|\s*$", line) and i + 1 < len(lines) \
                and re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i + 1]):
            head = [c.strip() for c in line.strip().strip("|").split("|")]
            i += 2
            rows = []
            while i < len(lines) and re.match(r"^\s*\|.*\|\s*$", lines[i]):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            thead = "".join(f"<th>{_inline(c, link_map, src_dir)}</th>" for c in head)
            tbody = "".join(
                "<tr>" + "".join(f"<td>{_inline(c, link_map, src_dir)}</td>" for c in r) + "</tr>"
                for r in rows)
            out.append(f"<table><thead><tr>{thead}</tr></thead><tbody>{tbody}</tbody></table>")
            continue
        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m:
            lvl = len(m.group(1))
            out.append(f"<h{lvl}>{_inline(m.group(2), link_map, src_dir)}</h{lvl}>")
            i += 1
            continue
        if re.match(r"^\s*([-*+]|\d+[.)])\s+", line):
            ordered = bool(re.match(r"^\s*\d+[.)]\s+", line))
            items = []
            while i < len(lines) and re.match(r"^\s*([-*+]|\d+[.)])\s+", lines[i]):
                items.append(re.sub(r"^\s*([-*+]|\d+[.)])\s+", "", lines[i]))
                i += 1
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>" + "".join(
                f"<li>{_inline(x, link_map, src_dir)}</li>" for x in items) + f"</{tag}>")
            continue
        if line.strip().startswith(">"):
            buf = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                buf.append(lines[i].strip().lstrip(">").strip()); i += 1
            out.append(f"<blockquote>{_inline(' '.join(buf), link_map, src_dir)}</blockquote>")
            continue
        if re.match(r"^\s*(-{3,}|\*{3,})\s*$", line):
            out.append("<hr>"); i += 1; continue
        if not line.strip():
            i += 1; continue
        buf = [line.strip()]
        i += 1
        while i < len(lines) and lines[i].strip() and not re.match(
                r"^(#{1,6}\s|```|\s*([-*+]|\d+[.)])\s+|\s*\||>)", lines[i]):
            buf.append(lines[i].strip()); i += 1
        out.append(f"<p>{_inline(' '.join(buf), link_map, src_dir)}</p>")
    return "\n".join(out)


def doc_sources():
    """(源相对路径, 输出文件名, 标题) 列表。"""
    docs = []
    docs_dir = os.path.join(ROOT, "docs")
    for name in sorted(os.listdir(docs_dir)):
        if name.endswith(".md"):
            docs.append((os.path.join("docs", name), name[:-3].lower() + ".html"))
    docs.append(("README.md", "readme.html"))
    tpl_dir = os.path.join(ROOT, "templates")
    for name in sorted(os.listdir(tpl_dir)):
        if name.endswith(".md"):
            docs.append((os.path.join("templates", name),
                         "templates-" + name[:-3].lower() + ".html"))
    if os.path.isfile(os.path.join(ROOT, "node", "README.md")):
        docs.append((os.path.join("node", "README.md"), "node-tools.html"))
    return [(src, out) for src, out in docs
            if os.path.isfile(os.path.join(ROOT, src))]


def first_heading(path, fallback):
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            m = re.match(r"^#\s+(.*)$", line)
            if m:
                return m.group(1).strip()
    return fallback


# ---- 页面生成 ----

def load_catalog():
    with open(os.path.join(ROOT, "templates", "catalog.json"), encoding="utf-8") as fh:
        return json.load(fh)


def stats(catalog):
    t = catalog["templates"]
    quality = [x["metrics"]["qualityScore"] for x in t]
    return {
        "count": len(t),
        "primary": collections.Counter(x["category"]["primary"] for x in t),
        "style": collections.Counter(x.get("style", "") for x in t),
        "delivery": collections.Counter(
            x.get("delivery", {}).get("backendStatus", "unknown") for x in t),
        "levels": collections.Counter(
            x.get("contentLevels", {}).get("level") for x in t),
        "quality_min": min(quality), "quality_max": max(quality),
        "quality_avg": round(sum(quality) / len(quality), 1),
        "download_bytes": sum(x.get("downloadBytes", 0) for x in t),
    }


def index_page(catalog, st):
    cards = "".join(
        f'<div class="card"><div class="stat">{esc(v)}</div><p>{esc(k)}</p></div>'
        for k, v in [("原创模板", st["count"]), ("一级分类", len(st["primary"])),
                     ("平均质量分", st["quality_avg"]),
                     ("ZIP 总大小", f"{st['download_bytes'] / 1048576:.1f} MB")])
    cats = "".join(
        f'<div class="card"><h3>{esc(name)}</h3><p>{n} 个模板</p>'
        f'<p><a href="templates/index.html">去模板库筛选</a></p></div>'
        for name, n in st["primary"].most_common())
    body = f"""
<h1>website-template 原创模板库</h1>
<p class="mut">纯开源不收费(MIT)。每个模板是差异化设计的单文件页面,
可在线预览、三端切换、免费下载 ZIP。网络模板只作分类/功能参考, 代码文案素材全部原创。</p>
<div class="grid">{cards}</div>
<div class="grid">
<div class="card"><h3><a href="templates/index.html">模板库</a></h3>
<p>同义词搜索、多维筛选、收藏对比、三端预览、ZIP 下载。</p></div>
<div class="card"><h3><a href="dashboard.html">看板</a></h3>
<p>分类/风格/质量/交付状态的真实统计(源自 catalog.json)。</p></div>
<div class="card"><h3><a href="docs/index.html">文档</a></h3>
<p>API、路线图、规范、分类体系、OAuth 与 Node 工具链说明。</p></div>
</div>
<h2>一级分类</h2><div class="grid">{cats}</div>
<div class="note">本页是 GitHub Pages 静态预览: 只有模板库、看板与文档。
后台编辑器、API、注册登录(含可选 OAuth)需本地运行 <code>python3 server.py</code>。</div>
"""
    return shell("首页", body)


def _counter_table(title, counter):
    top = max(counter.values()) if counter else 1
    rows = "".join(
        f"<tr><td>{esc(k)}</td><td>{v}</td>"
        f'<td><div class="bar"><i style="width:{round(v / top * 100)}%"></i></div></td></tr>'
        for k, v in counter.most_common())
    return f"<h2>{esc(title)}</h2><table><thead><tr><th>项</th><th>数量</th><th></th></tr></thead><tbody>{rows}</tbody></table>"


def dashboard_page(catalog, st):
    top = sorted(catalog["templates"],
                 key=lambda x: (-x["metrics"]["qualityScore"], x["slug"]))[:10]
    top_rows = "".join(
        f'<tr><td><a href="templates/{esc(x["slug"])}/index.html">{esc(x["name"])}</a></td>'
        f"<td>{esc(x['category']['primary'])}/{esc(x['category']['secondary'])}</td>"
        f"<td>{esc(x.get('style', ''))}</td><td>{x['metrics']['qualityScore']}</td>"
        f'<td><a href="templates/downloads/{esc(x["slug"])}.zip">ZIP</a></td></tr>'
        for x in top)
    hubs = sorted(f for f in os.listdir(os.path.join(ROOT, "templates", "hub"))
                  if f.endswith(".html"))
    hub_links = " · ".join(f'<a href="templates/hub/{esc(h)}">{esc(h[:-5])}</a>' for h in hubs)
    body = f"""
<h1>看板</h1>
<p class="mut">数据实时取自 templates/catalog.json(构建时), 不是手写数字。</p>
<div class="grid">
<div class="card"><div class="stat">{st['count']}</div><p>模板总数</p></div>
<div class="card"><div class="stat">{len(st['primary'])}</div><p>一级分类</p></div>
<div class="card"><div class="stat">{st['quality_avg']}</div>
<p>平均质量分({st['quality_min']}–{st['quality_max']})</p></div>
<div class="card"><div class="stat">{st['download_bytes'] / 1048576:.1f} MB</div><p>ZIP 总大小</p></div>
</div>
{_counter_table("一级分类分布", st["primary"])}
{_counter_table("设计风格分布", st["style"])}
{_counter_table("交付状态(backendStatus)", st["delivery"])}
{_counter_table("内容层级(level, 基准 8)", collections.Counter(
    {f"level {k}": v for k, v in st["levels"].items()}))}
<h2>质量分前 10</h2>
<table><thead><tr><th>模板</th><th>分类</th><th>风格</th><th>质量分</th><th>下载</th></tr></thead>
<tbody>{top_rows}</tbody></table>
<h2>分类 Hub</h2><p>{hub_links}</p>
<p class="mut">校验: <code>python3 scripts/validate_templates.py</code> 或
<code>node node/cli.js validate</code>。</p>
"""
    return shell("看板", body)


def not_found_page():
    body = """
<h1>404</h1><p>页面不存在, 或链接已移动。</p>
<p><a href="index.html">回首页</a> · <a href="templates/index.html">模板库</a> ·
<a href="docs/index.html">文档</a></p>
<script>
// Pages 的 404 会在任意深度被返回, 相对链接在深路径下会错位;
// 在 github.io 上按第一段路径(仓库名)修正链接前缀, 其余环境保持相对。
if (location.hostname.endsWith(".github.io")) {
  var seg = location.pathname.split("/").filter(Boolean)[0];
  if (seg) document.querySelectorAll("a[href]").forEach(function (a) {
    var href = a.getAttribute("href");
    if (href && !href.startsWith("/") && !href.startsWith("http")) {
      a.setAttribute("href", "/" + seg + "/" + href);
    }
  });
}
</script>
"""
    return shell("404", body)


def build(out_dir, base_url):
    catalog = load_catalog()
    st = stats(catalog)
    os.makedirs(out_dir, exist_ok=True)

    def write(rel, content):
        path = os.path.join(out_dir, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(content)

    write("index.html", index_page(catalog, st))
    write("dashboard.html", dashboard_page(catalog, st))
    write("404.html", not_found_page())
    write(".nojekyll", "")

    # 模板库原样拷贝(索引/预览/hub/downloads/thumbs/catalog.json)
    shutil.copytree(os.path.join(ROOT, "templates"),
                    os.path.join(out_dir, "templates"), dirs_exist_ok=True)

    # 文档: md -> html, 内部 .md 链接改写到对应 html
    sources = doc_sources()
    link_map = {os.path.normpath(src): out for src, out in sources}
    doc_rows = []
    for src, out in sources:
        src_path = os.path.join(ROOT, src)
        title = first_heading(src_path, out)
        with open(src_path, encoding="utf-8") as fh:
            body = md_to_html(fh.read(), link_map, os.path.dirname(src))
        write(os.path.join("docs", out), shell(title, body, prefix="../"))
        doc_rows.append((out, title, src))
    openapi_src = os.path.join(ROOT, "docs", "openapi.json")
    if os.path.isfile(openapi_src):
        shutil.copyfile(openapi_src, os.path.join(out_dir, "docs", "openapi.json"))
    docs_index = "<h1>文档</h1><div class=\"grid\">" + "".join(
        f'<div class="card"><h3><a href="{esc(out)}">{esc(title)}</a></h3>'
        f'<p class="mut">{esc(src)}</p></div>' for out, title, src in doc_rows) + "</div>"
    if os.path.isfile(openapi_src):
        docs_index += '<p>机器可读规格: <a href="openapi.json">openapi.json</a></p>'
    write(os.path.join("docs", "index.html"), shell("文档", docs_index, prefix="../"))

    # sitemap(绝对 URL) + robots
    base = base_url.rstrip("/")
    urls = ["index.html", "dashboard.html", "templates/index.html", "docs/index.html"]
    urls += [f"docs/{out}" for out, _, _ in doc_rows]
    urls += [f"templates/{t['slug']}/index.html" for t in catalog["templates"]]
    hub_dir = os.path.join(ROOT, "templates", "hub")
    urls += [f"templates/hub/{f}" for f in sorted(os.listdir(hub_dir))
             if f.endswith(".html")]
    write("sitemap.xml",
          '<?xml version="1.0" encoding="UTF-8"?>\n'
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
          + "".join(f"<url><loc>{esc(base)}/{esc(u)}</loc></url>" for u in urls)
          + "</urlset>\n")
    write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {base}/sitemap.xml\n")

    manifest = {
        "generated": time.strftime("%Y-%m-%d %H:%M:%S"),
        "baseUrl": base,
        "templates": st["count"],
        "primaryCategories": len(st["primary"]),
        "docs": [out for out, _, _ in doc_rows],
        "sitemapUrls": len(urls),
        "builder": "scripts/build_pages.py",
    }
    write("build-manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
    return manifest


KEY_PAGES = ["index.html", "dashboard.html", "404.html", "sitemap.xml",
             "robots.txt", ".nojekyll", "build-manifest.json",
             "templates/index.html", "templates/catalog.json",
             "templates/preview.html", "docs/index.html"]


def verify(out_dir):
    """校验关键页存在且非空、生成页无根绝对链接、catalog 数量对得上。"""
    problems = []
    for rel in KEY_PAGES:
        path = os.path.join(out_dir, rel)
        if not os.path.isfile(path):
            problems.append(f"missing {rel}")
        elif rel != ".nojekyll" and os.path.getsize(path) == 0:
            problems.append(f"empty {rel}")
    catalog_path = os.path.join(out_dir, "templates", "catalog.json")
    if os.path.isfile(catalog_path):
        with open(catalog_path, encoding="utf-8") as fh:
            catalog = json.load(fh)
        for t in catalog["templates"]:
            for rel in (f"templates/{t['slug']}/index.html",
                        f"templates/downloads/{t['slug']}.zip"):
                if not os.path.isfile(os.path.join(out_dir, rel)):
                    problems.append(f"missing {rel}")
        sitemap_path = os.path.join(out_dir, "sitemap.xml")
        if os.path.isfile(sitemap_path):
            with open(sitemap_path, encoding="utf-8") as fh:
                sitemap = fh.read()
            if sitemap.count("<url>") < catalog["count"]:
                problems.append("sitemap has fewer urls than templates")
    # 生成页(非模板拷贝)不许根绝对 href/src, 保证子路径可挂
    for rel in ["index.html", "dashboard.html", "404.html", "docs/index.html"]:
        path = os.path.join(out_dir, rel)
        if os.path.isfile(path):
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
            if re.search(r'(?:href|src)="/', text):
                problems.append(f"root-absolute link in {rel}")
    return problems


def main(argv=None):
    ap = argparse.ArgumentParser(description="Build the GitHub Pages static site into dist/")
    ap.add_argument("--out", default=os.path.join(ROOT, "dist"))
    ap.add_argument("--base-url", default=os.environ.get("BASE_URL")
                    or os.environ.get("PAGES_BASE_URL") or DEFAULT_BASE)
    ap.add_argument("--check-only", action="store_true",
                    help="only verify an existing output dir")
    args = ap.parse_args(argv)
    out = os.path.abspath(args.out)

    if args.check_only:
        problems = verify(out)
        if problems:
            print("check FAILED:", "; ".join(problems))
            return 1
        print(f"check ok: {out} key pages present")
        return 0

    tmp = f"{out}.tmp-{os.getpid()}"
    shutil.rmtree(tmp, ignore_errors=True)
    try:
        manifest = build(tmp, args.base_url)
        problems = verify(tmp)
        if problems:
            print("build FAILED verification:", "; ".join(problems))
            return 1
        # 原子替换: 旧 dist 先挪开, 新的就位后再删旧的
        old = f"{out}.old-{os.getpid()}"
        shutil.rmtree(old, ignore_errors=True)
        if os.path.isdir(out):
            os.replace(out, old)
        os.replace(tmp, out)
        shutil.rmtree(old, ignore_errors=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"pages built: {out}")
    print(f"templates={manifest['templates']} primary={manifest['primaryCategories']} "
          f"docs={len(manifest['docs'])} sitemapUrls={manifest['sitemapUrls']} "
          f"base={manifest['baseUrl']}")
    print("key pages: index.html dashboard.html templates/index.html "
          "docs/index.html 404.html sitemap.xml")
    return 0


if __name__ == "__main__":
    sys.exit(main())
