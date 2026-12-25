#!/usr/bin/env python3
"""Batch 1 acceptance: every downloads/<slug>.zip usable standalone.

For each of the 82 templates:
  static  ZIP entries exact; SHA-256 matches catalog.json and
          downloads/SHA256SUMS.txt; extracted LICENSE is the full MIT
          text; template.json delivery labels match catalog; README
          carries the capability badges; index.html has no escaping
          relative refs (../) and no external resources.
  browser Extract to a temp dir, open index.html in headless Chromium
          via file://, exercise theme/lang/filter/cookie/contact-form/
          register-form, require zero console errors, all in-page
          anchors resolvable, no local resources missing from the ZIP.

Writes templates/zip-acceptance.json + templates/ZIP_ACCEPTANCE.md.
Exit 1 on any failure. Chromium discovery: $CHROMIUM_BIN, then the
Playwright cache, then PATH. No browser found = hard failure (the
browserTested label must never be set without a real run).
"""
import glob, hashlib, json, os, re, shutil, subprocess, sys, tempfile, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TPL = os.path.join(ROOT, "templates")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from label_delivery import badge_text  # noqa: E402


def find_chromium():
    if os.environ.get("CHROMIUM_BIN"):
        return os.environ["CHROMIUM_BIN"]
    pats = ["~/.cache/ms-playwright/chromium_headless_shell-*/"
            "chrome-headless-shell-linux64/chrome-headless-shell",
            "~/.cache/ms-playwright/chromium-*/chrome-linux64/chrome"]
    for p in pats:
        hits = sorted(glob.glob(os.path.expanduser(p)))
        if hits:
            return hits[-1]
    for name in ("chromium", "chromium-browser", "google-chrome"):
        if shutil.which(name):
            return shutil.which(name)
    return None


def main():
    cat = json.load(open(os.path.join(TPL, "catalog.json"), encoding="utf-8"))
    license_text = open(os.path.join(ROOT, "LICENSE"), encoding="utf-8").read()
    sums = {}
    for line in open(os.path.join(TPL, "downloads", "SHA256SUMS.txt"), encoding="utf-8"):
        digest, name = line.split()
        sums[name] = digest

    rows, jobs = [], []
    tmp = tempfile.mkdtemp(prefix="zip-accept-")
    for m in cat["templates"]:
        slug, bad = m["slug"], []
        zpath = os.path.join(TPL, "downloads", slug + ".zip")
        blob = open(zpath, "rb").read()
        digest = hashlib.sha256(blob).hexdigest()
        if digest != m.get("downloadSha256"):
            bad.append("catalog sha256 mismatch")
        if sums.get(slug + ".zip") != digest:
            bad.append("SHA256SUMS mismatch")
        if len(blob) != m.get("downloadBytes"):
            bad.append("catalog bytes mismatch")
        with zipfile.ZipFile(zpath) as z:
            names = sorted(z.namelist())
            want = sorted(f"{slug}/{f}" for f in
                          ("index.html", "template.json", "README.md", "LICENSE"))
            if names != want:
                bad.append(f"zip entries {names}")
            page = z.read(f"{slug}/index.html").decode("utf-8")
            meta = json.loads(z.read(f"{slug}/template.json"))
            readme = z.read(f"{slug}/README.md").decode("utf-8")
            lic = z.read(f"{slug}/LICENSE").decode("utf-8")
            z.extractall(tmp)
        if lic != license_text or "Permission is hereby granted" not in lic:
            bad.append("LICENSE not full MIT text")
        if meta.get("delivery") != m.get("delivery"):
            bad.append("zip template.json delivery != catalog")
        if badge_text(m["delivery"]) not in readme:
            bad.append("README badges missing/stale")
        if "../" in page:
            bad.append("escaping ../ ref in standalone page")
        if re.search(r'<(?:script|link|img|iframe)[^>]+(?:src|href)="https?://', page):
            bad.append("external resource ref")
        if "fetch(" in page or "XMLHttpRequest" in page:
            bad.append("page makes network calls (labels would be wrong)")
        rows.append({"slug": slug, "staticBad": bad, "sha256": digest,
                     "bytes": len(blob), "backendStatus": m["delivery"]["backendStatus"]})
        jobs.append({"slug": slug,
                     "url": "file://" + os.path.join(tmp, slug, "index.html")})

    chromium = find_chromium()
    if not chromium:
        print("FAIL no chromium found; browserTested cannot be verified")
        sys.exit(1)
    jobs_path = os.path.join(tmp, "jobs.json")
    json.dump(jobs, open(jobs_path, "w"))
    proc = subprocess.run(
        ["node", os.path.join(ROOT, "scripts", "browser_zip_check.mjs"),
         chromium, jobs_path],
        capture_output=True, text=True, timeout=600)
    if proc.returncode != 0:
        print("FAIL browser driver:", proc.stderr[-2000:])
        sys.exit(1)
    browser = {}
    for line in proc.stdout.splitlines():
        if line.strip():
            r = json.loads(line)
            browser[r["slug"]] = r

    fails = 0
    for row in rows:
        b = browser.get(row["slug"], {})
        bad = list(row["staticBad"])
        if not b:
            bad.append("no browser result")
        else:
            if b.get("errors"):
                bad.append(f"console errors {b['errors'][:2]}")
            if b.get("interactError"):
                bad.append(f"interact error {b['interactError']}")
            for key in ("h1", "themeToggle", "langToggle", "formDemo", "registerDemo"):
                if b.get(key) is not True:
                    bad.append(f"browser {key}={b.get(key)}")
            for key in ("filter", "cookie"):
                if b.get(key) not in (True, "n/a"):
                    bad.append(f"browser {key}={b.get(key)}")
            if b.get("badAnchors"):
                bad.append(f"dead anchors {b['badAnchors']}")
            if b.get("escapingRefs"):
                bad.append(f"escaping refs {b['escapingRefs']}")
            if b.get("externalResources"):
                bad.append(f"external resources {b['externalResources']}")
            if b.get("localResources"):
                bad.append(f"local resources not in zip {b['localResources']}")
        row["browserOk"] = not bad
        row["bad"] = bad
        row["title"] = b.get("title", "")
        fails += bool(bad)

    report = {"templates": len(rows), "passed": len(rows) - fails,
              "chromium": chromium, "rows": rows}
    with open(os.path.join(TPL, "zip-acceptance.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=1)
    md = ["# ZIP 独立可用验收（第 1 批标注）\n",
          f"- {len(rows)} 个 ZIP 逐个解压，静态查路径/许可/徽章/SHA-256，"
          f"再用无头 Chromium 以 file:// 打开实测交互（主题/中英/筛选/Cookie/联系表单/注册表单），控制台零报错才算过",
          f"- 结果：{len(rows) - fails}/{len(rows)} 通过",
          "- 校验清单：`downloads/SHA256SUMS.txt`（`cd downloads && sha256sum -c SHA256SUMS.txt`）\n",
          "| 模板 | 后端标注 | ZIP 字节 | SHA-256（前 12） | 结果 |",
          "|---|---|---|---|---|"]
    for r in rows:
        md.append(f"| {r['slug']} | {r['backendStatus']} | {r['bytes']} | "
                  f"{r['sha256'][:12]} | {'✓' if r['browserOk'] else '✗ ' + '; '.join(r['bad'])} |")
    with open(os.path.join(TPL, "ZIP_ACCEPTANCE.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(md) + "\n")
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"zip standalone acceptance {len(rows) - fails}/{len(rows)} "
          f"chromium={chromium}")
    for r in rows:
        if r["bad"]:
            print("FAIL", r["slug"], r["bad"])
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
