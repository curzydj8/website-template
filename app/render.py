"""Stage 7/8/9: rendering with error isolation, fingerprint cache, component build, static release."""
import json, os, html, hashlib, shutil, time
from .db import ROOT, DIST, get_site
from .domain import token_value, resolved_config
def esc(x): return html.escape(str(x or ''), quote=True)
def _color(c, v): return esc(token_value(c, v or '#111827'))

def render_children(c, b):
    out = ''
    for ch in b.get('children', []):
        try: out += _render_component(c, ch)
        except Exception as e:  # error isolation: one component must not crash page
            out += f'<!-- component {esc(ch.get("id"))} error: {esc(e)} -->'
    return out
def _render_component(c, ch):
    p = ch.get('props', {})
    style = f"color:{_color(c,p.get('color'))};font-size:{int(p.get('fontSize',16))}px;margin:{int(p.get('spacing',8))}px"
    if ch['type'] == 'button':
        return f'<a class="btn" style="{style};background:{_color(c,p.get("color"))};color:#fff" href="{esc(p.get("href","#"))}">{esc(p.get("text"))}</a>'
    if ch['type'] == 'image':
        if p.get('src'):
            return f'<img loading="lazy" src="{esc(p["src"])}" alt="{esc(p.get("alt"))}" style="width:{int(p.get("width",640))}px;max-width:100%;margin:{int(p.get("spacing",12))}px">'
        return ''
    return f'<p style="{style}">{esc(p.get("text"))}</p>'

def published_posts(c):
    return [dict(r) for r in c.execute(
        "select * from posts where status='published' and (publish_at is null or publish_at<=datetime('now')) order by id desc")]

def render_page(c, slug='home', static=False, site=None):
    s = site or resolved_config(c, slug)
    row = c.execute('select schema from pages where slug=?', (slug,)).fetchone()
    pg = json.loads(row['schema']) if row else {'blocks': []}
    posts = published_posts(c); body = ''
    for b in pg.get('blocks', []):
        try: body += _render_block(c, b, posts, static)
        except Exception as e:
            body += f'<!-- block {esc(b.get("id"))} error: {esc(e)} -->'
    return shell(c, s, body, static)
def _render_block(c, b, posts, static):
    p = b.get('props', {}); pad = int(p.get('spacing', 24))
    if b['type'] == 'hero':
        return (f'<section class="block" style="text-align:{esc(p.get("align","center"))};padding:{pad}px">'
                f'<h1 style="color:{_color(c,p.get("color"))};font-size:{int(p.get("fontSize",40))}px">{esc(p.get("title"))}</h1>'
                f'<p>{esc(p.get("subtitle"))}</p>{render_children(c,b)}</section>')
    if b['type'] == 'posts':
        links = ''.join(f'<p><a href="{"post-"+str(x["id"])+".html" if static else "/post/"+str(x["id"])}">{esc(x["title"])}</a></p>'
                        for x in posts[:int(p.get('limit', 3))])
        return f'<section class="block" style="padding:{pad}px"><h2>{esc(p.get("title"))}</h2>{links}{render_children(c,b)}</section>'
    return (f'<section class="block" style="padding:{pad}px"><h2 style="color:{_color(c,p.get("color"))}">{esc(p.get("title"))}</h2>'
            f'<p>{esc(p.get("body"))}</p>{render_children(c,b)}</section>')

def shell(c, s, body, static=False, title=None):
    css = open(os.path.join(ROOT, 'public', 'style.css')).read()
    nav = ''.join(f'<a href="{esc(n["href"])}">{esc(n["label"])}</a>' for n in s.get('nav', []))
    logo = (f'<img src="{esc(s["logoImage"])}" style="height:32px;vertical-align:middle"> ' if s.get('logoImage') else '') + esc(s.get('logoText'))
    t, f, l = s['theme'], s['font'], s['layout']
    vars_ = (f":root{{--primary:{t['primary']};--bg:{t['bg']};--text:{t['text']};--accent:{t.get('accent','#f59e0b')};"
             f"--font:{f['family']};--fs:{f['size']}px;--lh:{f['lineHeight']};--mw:{l['maxWidth']}px;--sp:{l['spacing']}px;--radius:{l['radius']}px}}")
    return (f'<!doctype html><html lang="zh"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{esc(title or s.get("logoText"))}</title><meta name="description" content="{esc(s.get("footer"))}">'
            f'<style>{vars_}{css}</style></head><body><header><div class="logo">{logo}</div><nav>{nav}</nav></header>'
            f'<main>{body}</main><footer>{esc(s.get("footer"))}</footer></body></html>')

# ---- Stage 7: fingerprint cache (inputs versioned; preview != formal) ----
def fingerprint(c, slug):
    parts = []
    r = c.execute('select schema,document_version from pages where slug=?', (slug,)).fetchone()
    parts.append(r['schema'] + str(r['document_version']) if r else 'none')
    parts.append(json.dumps(resolved_config(c, slug), sort_keys=True, ensure_ascii=False))
    parts.append(json.dumps([(p['id'], p['version']) for p in published_posts(c)]))
    parts.append(json.dumps([tuple(x) for x in c.execute('select name,value,version from design_tokens order by name')]))
    return hashlib.sha256('|'.join(parts).encode()).hexdigest()[:24]
def render_cached(c, slug='home'):
    fp = fingerprint(c, slug); key = f'page:{slug}'
    row = c.execute('select fingerprint,html from render_cache where key=?', (key,)).fetchone()
    if row and row['fingerprint'] == fp:
        return row['html'], fp, True
    html_out = render_page(c, slug)
    c.execute("insert or replace into render_cache values(?,?,?,datetime('now'))", (key, fp, html_out)); c.commit()
    return html_out, fp, False

# ---- Stage 8: component independent build (manifest + hash + atomic replace) ----
def build_component(c, name):
    src = os.path.join(ROOT, 'components', name)
    manifest_path = os.path.join(src, 'manifest.json')
    if not os.path.isdir(src) or not os.path.exists(manifest_path):
        return None, f'components/{name}/manifest.json not found'
    manifest = json.load(open(manifest_path, encoding='utf-8'))
    files = {}
    for fn in sorted(os.listdir(src)):
        p = os.path.join(src, fn)
        if os.path.isfile(p): files[fn] = open(p, encoding='utf-8').read()
    digest = hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()[:16]
    out_dir = os.path.join(ROOT, 'build', 'components', name); os.makedirs(out_dir, exist_ok=True)
    tmp = os.path.join(out_dir, f'.bundle.{digest}.tmp')
    bundle = {'name': name, 'version': manifest.get('version', '0.1.0'), 'hash': digest, 'files': files}
    with open(tmp, 'w', encoding='utf-8') as fh: json.dump(bundle, fh, ensure_ascii=False)
    os.replace(tmp, os.path.join(out_dir, 'bundle.json'))  # atomic
    c.execute("insert or replace into component_defs values(?,?,?,?,datetime('now'))",
              (name, json.dumps(manifest, ensure_ascii=False), manifest.get('version', '0.1.0'), digest))
    c.commit()
    return bundle, None

# ---- Stage 9: static release with manifest, sitemap/robots/404, atomic current ----
def export_release(c, base_url=''):
    s = resolved_config(c); posts = published_posts(c)
    stamp = time.strftime('%Y%m%d%H%M%S')
    rel_dir = os.path.join(ROOT, 'releases', stamp); os.makedirs(rel_dir, exist_ok=True)
    files = {}
    def w(name, content):
        with open(os.path.join(rel_dir, name), 'w', encoding='utf-8') as fh: fh.write(content)
        files[name] = hashlib.sha256(content.encode()).hexdigest()[:16]
    w('index.html', render_page(c, 'home', static=True, site=s))
    w('list.html', shell(c, s, '<h1>文章列表</h1>' + ''.join(
        f'<div class="block"><a href="post-{p["id"]}.html">{esc(p["title"])}</a><p>{esc(p["body"])}</p></div>' for p in posts), True))
    for p in posts:
        cover = f'<img src="{esc(p["cover"])}" style="max-width:100%">' if p.get('cover') else ''
        w(f'post-{p["id"]}.html', shell(c, s, f'<h1>{esc(p["title"])}</h1>{cover}<p>{esc(p["body"])}</p><p><a href="list.html">返回列表</a></p>', True, p['title']))
    w('404.html', shell(c, s, '<h1>404</h1><p>页面不存在</p><p><a href="index.html">回首页</a></p>', True, '404'))
    urls = ['index.html', 'list.html'] + [f'post-{p["id"]}.html' for p in posts]
    w('sitemap.xml', '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' +
      ''.join(f'<url><loc>{base_url}/{u}</loc></url>' for u in urls) + '</urlset>')
    w('robots.txt', f'User-agent: *\nAllow: /\nSitemap: {base_url}/sitemap.xml\n')
    manifest = {'release': stamp, 'created': time.strftime('%Y-%m-%d %H:%M:%S'),
                'inputs': {'siteVersion': get_site(c)['_version'],
                           'pages': [dict(r) for r in c.execute('select slug,schema_version,document_version from pages')],
                           'posts': [{'id': p['id'], 'version': p['version']} for p in posts]},
                'files': files}
    w('release-manifest.json', json.dumps(manifest, ensure_ascii=False, indent=2))
    # atomic publish: dist/ mirrors current release via temp dir swap
    tmp = os.path.join(ROOT, '.dist.tmp'); shutil.rmtree(tmp, ignore_errors=True)
    shutil.copytree(rel_dir, tmp); shutil.rmtree(DIST, ignore_errors=True); os.replace(tmp, DIST)
    cur = os.path.join(ROOT, 'releases', 'current')
    try:
        if os.path.islink(cur) or os.path.exists(cur): os.remove(cur)
        os.symlink(stamp, cur)
    except OSError: pass
    cur_id = c.execute('insert into releases(manifest,path,created) values(?,?,datetime(\'now\'))',
                       (json.dumps(manifest, ensure_ascii=False), rel_dir)).lastrowid
    c.commit()
    return {'ok': True, 'releaseId': cur_id, 'release': stamp, 'dist': 'dist/', 'files': sorted(files), 'manifest': manifest}
