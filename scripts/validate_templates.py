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
    checks["responsive"]='name="viewport"' in h and "@media(max-width:640px)" in h
    checks["no external refs"]=not re.search(r'(src|href)="https?://',h)
    checks["no mojibake"]="�" not in h
    checks["faq+contact"]=("常见问题" in h and 'id="contact"' in h)
    checks["3-device breakpoints"]=("@media(max-width:1024px)" in h and "@media(max-width:640px)" in h)
    ly=meta.get("layers",{})
    checks["five layers"]=all(k in ly for k in ("frontend","backend","database","admin","deploy"))
    checks["layer subdivision"]=(
        all(k in ly.get("frontend",{}) for k in ("pages","components","styles","interaction")) and
        all(k in ly.get("backend",{}) for k in ("api","auth","business","jobs")) and
        all(k in ly.get("database",{}) for k in ("schema","indexes","migration","backup")) and
        all(k in ly.get("admin",{}) for k in ("users","content","data","settings")) and
        all(k in ly.get("deploy",{}) for k in ("build","release","monitor","logs","rollback")))
    checks["devices meta"]=all(k in meta.get("devices",{}) for k in ("desktop","tablet","mobile"))
    checks["five-layer section"]="五层构成" in h
    cl=meta.get("contentLevels",{})
    checks["content levels"]=isinstance(cl.get("level"),int) and len(cl.get("structure",[]))==cl["level"] and cl.get("baseline")==8
    checks["detail finest"]=bool(meta.get("detail",{}).get("frontend",{}).get("components",{}).get("nav"))
    checks["about section"]='id="about"' in h and "关于我们" in h
    checks["process 4 steps"]=h.count('class="step"')==4
    checks["reviews 3"]=h.count("<blockquote")>=3
    checks["guarantee"]="保障承诺" in h
    checks["faq >=6"]=h.count("<details>")>=6
    checks["form intent+consent"]=('name="intent"' in h and 'name="consent"' in h and 'aria-live="polite"' in h)
    checks["footer columns"]=('class="foot"' in h and "快速导航" in h and "核心服务" in h)
    checks["seo keywords+twitter"]=('name="keywords"' in h and 'name="twitter:card"' in h and "FAQPage" in h and "BreadcrumbList" in h)
    lvl=meta.get("contentLevels",{}).get("level",8)
    checks["level sections"]=(lvl<9 or "案例与数据" in h) and (lvl<10 or "安全与集成" in h)
    checks["nav anchors"]=all(x in h for x in ('href="#about"','href="#process"','href="#reviews"','href="#faq"')) or 'class="side"' in h
    checks["roles7 merged"]=h.count('id="roles"')==1 and "super_admin" in h and "权限矩阵" in h and 'id="roles-register"' in h and "当前等级标识" in h
    checks["roles7 meta"]="auth-roles-7level" in meta.get("features",[]) and len(meta.get("authRoles",{}).get("levels",[]))==7
    dv=meta.get("delivery",{})
    checks["delivery labels"]=(dv.get("backendStatus") in ("frontend-only","spec-only")
        and dv.get("authMode")=="local-demo" and dv.get("formMode")=="local-demo"
        and dv.get("requiresServer") is False and isinstance(dv.get("browserTested"),bool))
    checks["delivery backend matches layers"]=(
        (dv.get("backendStatus")=="spec-only")==(ly.get("backend",{}).get("status")=="included-spec"))
    checks["delivery catalog sync"]=m.get("delivery")==dv
    checks["download sha256"]=len(m.get("downloadSha256",""))==64 and isinstance(m.get("downloadBytes"),int)
    bad=[k for k,v in checks.items() if not v]
    if bad: fails.append((slug,bad))
idx=open(os.path.join(TPL,"index.html"),encoding="utf-8").read()
for token in ("fPrimary","fSecondary","fStyle","tpl-favs","compare","SYN","preview.html?slug="):
    if token not in idx: fails.append(("index",[f"missing {token}"]))
for fname,tokens in (("preview.html",("1280","820","390")),("STACK.md",("前端","后端","数据库","管理后台","部署运维")),("TAXONOMY.md",("分类树","内容层级","组件"))):
    fp=os.path.join(TPL,fname)
    if not os.path.isfile(fp): fails.append((fname,["missing file"]))
    else:
        txt=open(fp,encoding="utf-8").read()
        for token in tokens:
            if token not in txt: fails.append((fname,[f"missing {token}"]))
for token in ():
    if token not in idx: fails.append(("index",[f"missing {token}"]))
print(f"templates={cat['count']} primary={len(cat['taxonomy'])} fails={len(fails)}")
for slug,bad in fails: print("FAIL",slug,bad)
sys.exit(1 if fails else 0)
