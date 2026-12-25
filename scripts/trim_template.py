#!/usr/bin/env python3
"""Batch4 模块按需裁剪: 行业必需 + 可选模块, 导出可关非必要区块。

每个模板的 <section> 按 id/aria-label 映射到模块:
  必需(core, 不可关): hero/services/contact + 行业必需(见 INDUSTRY_REQUIRED)
  可选(optional, 可关): about/items/process/reviews/guarantee/cases/security/faq/roles/stack/cookie

用法:
  python3 scripts/trim_template.py --list saas-ai
  python3 scripts/trim_template.py saas-ai --without roles,faq,reviews --out /tmp/saas-trim.zip
  python3 scripts/trim_template.py saas-ai --only-core --out /tmp/saas-core.zip
导出 ZIP 含裁剪后 index.html + template.json(标注 trimmedModules) + README + LICENSE。
裁剪同时去掉指向被删区块的导航锚点链接, 不留死链。
"""
import argparse, json, os, re, sys, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TPL = os.path.join(ROOT, 'templates')

# section 标识 -> 模块名 (id 优先, 其次 aria-label)
SECTION_MODULE = [
    ('about', '关于我们', 'about'), ('items', '精选推荐', 'items'),
    ('process', '服务流程', 'process'), ('reviews', '客户评价', 'reviews'),
    (None, '保障承诺', 'guarantee'), (None, '案例与数据', 'cases'),
    (None, '安全与集成', 'security'), ('faq', '常见问题', 'faq'),
    ('roles', '注册分级与权限', 'roles'), (None, '五层构成', 'stack'),
]
CORE = ['hero', 'services', 'contact']
# 行业必需: 这些类目里对应模块不可关(业务必需), 其余类目为可选
INDUSTRY_REQUIRED = {
    '电商': ['items'], '政务': ['faq'], '医疗': ['faq', 'process'],
    '房产': ['items'], '教育': ['items', 'faq'], '后台': ['stack'],
    '文档': ['faq'], '社区': ['roles'], 'SaaS': ['faq'],
    '法律金融': ['guarantee', 'faq'], '招聘': ['items'],
}
OPTIONAL = ['about', 'items', 'process', 'reviews', 'guarantee', 'cases',
            'security', 'faq', 'roles', 'stack', 'cookie']


def load_meta(slug):
    with open(os.path.join(TPL, slug, 'template.json'), encoding='utf-8') as f:
        return json.load(f)


def modules_of(slug):
    """返回 (required, optional, present) 三组模块名。"""
    meta = load_meta(slug)
    html = open(os.path.join(TPL, slug, 'index.html'), encoding='utf-8').read()
    present = []
    for sid, label, mod in SECTION_MODULE:
        if (sid and f'id="{sid}"' in html) or f'aria-label="{label}"' in html:
            present.append(mod)
    if 'id="cookie"' in html:
        present.append('cookie')
    cat = meta.get('category') or ''
    if isinstance(cat, dict):
        cat = cat.get('secondary') or cat.get('primary') or ''
    req_extra = [m for m in INDUSTRY_REQUIRED.get(cat, []) if m in present]
    required = CORE + req_extra
    optional = [m for m in present if m not in req_extra]
    return required, optional, present


def trim_html(html, remove):
    """删除 remove 模块的 section 与指向它的锚点链接。返回 (html, removed)。"""
    removed = []
    for sid, label, mod in SECTION_MODULE:
        if mod not in remove:
            continue
        pat = re.compile(r'<section[^>]*(?:id="%s"|aria-label="%s")[^>]*>.*?</section>'
                         % (re.escape(sid or '\0'), re.escape(label)), re.S)
        html, n = pat.subn('', html)
        if n:
            removed.append(mod)
        if sid:
            html = re.sub(r'<a[^>]*href="#%s"[^>]*>.*?</a>' % re.escape(sid), '', html, flags=re.S)
    if 'cookie' in remove:
        html, n = re.subn(r'<div[^>]*id="cookie"[^>]*>.*?</div>', '', html, flags=re.S)
        if n:
            removed.append('cookie')
    return html, removed


def export(slug, remove, out):
    required, optional, present = modules_of(slug)
    bad = [m for m in remove if m in required]
    if bad:
        sys.exit(f'必需模块不可关: {bad} (必需={required})')
    unknown = [m for m in remove if m not in OPTIONAL]
    if unknown:
        sys.exit(f'未知模块: {unknown} (可选={OPTIONAL})')
    html = open(os.path.join(TPL, slug, 'index.html'), encoding='utf-8').read()
    html, removed = trim_html(html, set(remove))
    meta = load_meta(slug)
    meta['trimmedModules'] = removed
    meta['modules'] = {'required': required, 'optional': optional}
    readme = (f"# {meta.get('name', slug)}（裁剪版）\n\n"
              f"已关闭可选模块: {', '.join(removed) or '无'}。\n"
              f"必需模块保留: {', '.join(required)}。\n"
              "纯开源免费（MIT），直接打开 index.html 即可。\n")
    lic = open(os.path.join(ROOT, 'LICENSE'), encoding='utf-8').read()
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('index.html', html)
        z.writestr('template.json', json.dumps(meta, ensure_ascii=False, indent=1))
        z.writestr('README.md', readme)
        z.writestr('LICENSE', lic)
    return removed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('slug', nargs='?')
    ap.add_argument('--list', metavar='SLUG')
    ap.add_argument('--without', default='')
    ap.add_argument('--only-core', action='store_true')
    ap.add_argument('--out')
    a = ap.parse_args()
    slug = a.list or a.slug
    if not slug:
        ap.error('需要模板 slug')
    required, optional, present = modules_of(slug)
    if a.list:
        print(json.dumps({'slug': slug, 'required': required, 'optional': optional},
                         ensure_ascii=False))
        return
    remove = optional if a.only_core else [x for x in a.without.split(',') if x]
    out = a.out or f'/tmp/{slug}-trimmed.zip'
    removed = export(slug, remove, out)
    print(f'exported {out} removed={removed}')


if __name__ == '__main__':
    main()
