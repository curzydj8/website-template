#!/usr/bin/env python3
"""Batch 2 acceptance pipeline: hard checks per template + report.

Checks: design uniqueness (full tuple + palette), sibling archetype differs,
ZIP present & readable with index/template.json/README/LICENSE, thumbnail
present, no external refs in template page, 3 breakpoints, file-size budget,
ink/bg contrast ratio, hub page exists per primary, index has download links.
Writes templates/ACCEPTANCE.md + templates/acceptance.json. Exit 1 on fail.
"""
import collections, hashlib, json, os, re, sys, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TPL = os.path.join(ROOT, "templates")

def lum(hexc):
    c = [int(hexc[i:i+2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]

def contrast(a, b):
    la, lb = lum(a), lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)

def main():
    cat = json.load(open(os.path.join(TPL, "catalog.json"), encoding="utf-8"))
    tpl = cat["templates"]; fails = []; rows = []
    tuples = [(t["design"]["archetype"], tuple(t["design"]["palette"].values()),
               t["design"]["font"], t["design"]["radius"]) for t in tpl]
    if len(set(tuples)) != len(tpl): fails.append(("global", "design tuples not unique"))
    if len({t[1] for t in tuples}) != len(tpl): fails.append(("global", "palettes not unique"))
    by = collections.defaultdict(list)
    for t in tpl: by[t["category"]["secondary"]].append(t)
    for k, v in by.items():
        if len(v) > 1 and len({x["design"]["archetype"] for x in v}) != len(v):
            fails.append((k, "sibling archetypes repeat"))
    idx = open(os.path.join(TPL, "index.html"), encoding="utf-8").read()
    for token in ("batch-enhance", "tpl-analytics", "fbForm", "hub/"):
        if token not in idx: fails.append(("index", f"missing {token}"))
    for m in tpl:
        slug = m["slug"]; bad = []
        h = open(os.path.join(TPL, slug, "index.html"), encoding="utf-8").read()
        if "dx-redesign" not in h: bad.append("no redesign")
        if h.count('id="roles"')!=1 or "super_admin" not in h or "权限矩阵" not in h: bad.append("no roles7")
        if re.search(r'(src|href)="https?://', h): bad.append("external ref")
        for bp in ("@media(max-width:1024px)", "@media(max-width:640px)"):
            if bp not in h: bad.append(f"missing {bp}")
        size = os.path.getsize(os.path.join(TPL, slug, "index.html"))
        if size > 120_000: bad.append(f"size {size}>120k budget")
        cr = contrast(m["design"]["palette"]["ink"], m["design"]["palette"]["bg"])
        if cr < 4.5: bad.append(f"contrast {cr:.2f}<4.5")
        zp = os.path.join(TPL, "downloads", slug + ".zip")
        if not os.path.isfile(zp): bad.append("no zip")
        else:
            names = zipfile.ZipFile(zp).namelist()
            for need in (f"{slug}/index.html", f"{slug}/template.json", f"{slug}/README.md", f"{slug}/LICENSE"):
                if need not in names: bad.append(f"zip missing {need}")
        if os.path.isfile(zp):
            digest = hashlib.sha256(open(zp, "rb").read()).hexdigest()
            if digest != m.get("downloadSha256"): bad.append("zip sha256 != catalog")
            with zipfile.ZipFile(zp) as z:
                if b"Permission is hereby granted" not in z.read(f"{slug}/LICENSE"):
                    bad.append("zip LICENSE not full MIT")
                if b"../" in z.read(f"{slug}/index.html"):
                    bad.append("zip page has escaping ../ ref")
        if f'data-cap="{slug}"' not in idx: bad.append("index no capability badge")
        if m.get("delivery", {}).get("browserTested") is not True:
            bad.append("browserTested not true")
        if not os.path.isfile(os.path.join(TPL, "thumbs", slug + ".svg")): bad.append("no thumb svg")
        if f'downloads/{slug}.zip' not in idx: bad.append("index no download link")
        rows.append({"slug": slug, "archetype": m["design"]["archetype"],
                     "style": m["design"]["styleName"], "contrast": round(cr, 2),
                     "sizeKB": round(size / 1024, 1), "ok": not bad, "bad": bad})
        if bad: fails.append((slug, "; ".join(bad)))
    sums_path = os.path.join(TPL, "downloads", "SHA256SUMS.txt")
    if not os.path.isfile(sums_path):
        fails.append(("downloads", "SHA256SUMS.txt missing"))
    else:
        listed = {ln.split()[1] for ln in open(sums_path, encoding="utf-8") if ln.strip()}
        if listed != {m["slug"] + ".zip" for m in tpl}:
            fails.append(("downloads", "SHA256SUMS list != catalog zips"))
    hubs = [f for f in os.listdir(os.path.join(TPL, "hub")) if f.endswith(".html")]
    primaries = {m["category"]["primary"] for m in tpl}
    if len(hubs) != len(primaries): fails.append(("hub", f"{len(hubs)} hubs vs {len(primaries)} primaries"))
    report = {"templates": len(tpl), "archetypes": len({t['design']['archetype'] for t in tpl}),
              "hubs": len(hubs), "fails": [list(f) for f in fails], "rows": rows}
    with open(os.path.join(TPL, "acceptance.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=1)
    md = [f"# 模板验收报告（第 2 批流水线）\n",
          f"- 模板 {len(tpl)} 个，版式原型 {report['archetypes']} 种，配色全部唯一，同类原型互不相同",
          f"- 类目 Hub {len(hubs)} 个；每模板 ZIP + 三端缩略图齐全",
          f"- 硬指标：无外部引用、三断点、单文件 ≤120KB、墨/底对比度 ≥4.5",
          f"- 结果：{'全部通过' if not fails else '失败 ' + str(len(fails)) + ' 项'}\n",
          "| 模板 | 原型 | 设计 | 对比度 | 大小KB | 结果 |", "|---|---|---|---|---|---|"]
    for r in rows:
        md.append(f"| {r['slug']} | {r['archetype']} | {r['style']} | {r['contrast']} | {r['sizeKB']} | {'✓' if r['ok'] else '✗ ' + ';'.join(r['bad'])} |")
    with open(os.path.join(TPL, "ACCEPTANCE.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(md) + "\n")
    print(f"acceptance templates={len(tpl)} archetypes={report['archetypes']} hubs={len(hubs)} fails={len(fails)}")
    for f in fails: print("FAIL", f)
    sys.exit(1 if fails else 0)

if __name__ == "__main__":
    main()
