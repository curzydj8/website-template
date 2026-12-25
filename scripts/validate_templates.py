#!/usr/bin/env python3
"""Validate every template: completeness / clarity / professionalism checks."""
import json, os, re, sys
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TPL=os.path.join(ROOT,"templates")
cat=json.load(open(os.path.join(TPL,"catalog.json"),encoding="utf-8"))
assert cat["count"]==len(cat["templates"]), "catalog count mismatch"
fails=[]
for m in cat["templates"]:
    slug=m["slug"]; d=os.path.join(TPL,slug)
    html_path=os.path.join(d,"index.html"); meta_path=os.path.join(d,"template.json")
    checks={}
    checks["index exists"]=os.path.isfile(html_path)
    checks["template.json exists"]=os.path.isfile(meta_path)
    if not all(checks.values()):
        fails.append((slug,[k for k,v in checks.items() if not v])); continue
    h=open(html_path,encoding="utf-8").read()
    meta=json.load(open(meta_path,encoding="utf-8"))
    checks["meta id/version/license"]=bool(meta.get("id") and meta.get("version") and meta.get("license")=="MIT")
    checks["taxonomy 3 levels"]=all(meta["category"].get(k) for k in ("primary","secondary","tertiary"))
    checks["quality score"]=isinstance(meta["metrics"].get("qualityScore"),int)
    checks["title+description"]=("<title>" in h and 'name="description"' in h)
    checks["seo json-ld"]="application/ld+json" in h
    checks["og meta"]='property="og:title"' in h
    checks["dark mode"]="themeBtn" in h and "prefers-color-scheme" in h
    checks["i18n toggle"]="langBtn" in h and "data-i18n" in h
    checks["a11y skip+focus"]=('class="skip"' in h and ":focus-visible" in h)
    checks["print css"]="@media print" in h
    checks["cookie consent"]="cookieOk" in h
    checks["form honeypot"]='class="hp"' in h
    checks["responsive"]='name="viewport"' in h and "@media(max-width:760px)" in h
    checks["no external refs"]=not re.search(r'(src|href)="https?://',h)
    checks["no mojibake"]="�" not in h
    checks["faq+contact"]=("常见问题" in h and 'id="contact"' in h)
    bad=[k for k,v in checks.items() if not v]
    if bad: fails.append((slug,bad))
idx=open(os.path.join(TPL,"index.html"),encoding="utf-8").read()
for token in ("fPrimary","fSecondary","fStyle","tpl-favs","compare","SYN"):
    if token not in idx: fails.append(("index",[f"missing {token}"]))
print(f"templates={cat['count']} primary={len(cat['taxonomy'])} fails={len(fails)}")
for slug,bad in fails: print("FAIL",slug,bad)
sys.exit(1 if fails else 0)
