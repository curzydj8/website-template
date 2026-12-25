#!/usr/bin/env python3
"""Batch 1 delivery-capability labeling (honest capability metadata).

Derives per-template delivery metadata from the actual shipped code
(not from marketing copy) and syncs it everywhere a user can see it:

  delivery.backendStatus  "frontend-only" | "spec-only"
      frontend-only: ZIP is a single-file frontend; backend is optional
                     and must be wired up by the adopter.
      spec-only:     five-layer backend/database/admin/deploy spec is
                     documented in template.json layers, but the ZIP
                     contains NO runnable server code.
  delivery.authMode       "local-demo"
      Seven-level role matrix + register/login form are a front-end
      demo (preventDefault, no account/session is created). A real
      deployment needs a backend (see authRoles.backend).
  delivery.formMode       "local-demo"
      Contact form validates locally (honeypot + consent) and shows a
      success state; nothing is sent anywhere.
  delivery.requiresServer false
      Extract the ZIP and open index.html (file://) or drop it on any
      static host. A server is only needed if you wire real
      form/auth backends yourself.
  delivery.browserTested  true only when scripts/accept_zip_standalone.py
      has opened the extracted ZIP in headless Chromium via file://
      and exercised theme/lang/filter/form/register interactions with
      zero console errors (see templates/zip-acceptance.json).

Sync targets: templates/catalog.json, templates/<slug>/template.json,
the template.json + README.md inside each downloads/<slug>.zip,
capability badges on templates/index.html cards, and the legend
sections in templates/README.md and the root README.md.

ZIP fixes applied while repacking (deterministic: fixed timestamps):
  * LICENSE inside the ZIP is the full MIT text (was a 2-line stub).
  * The nav link back to the template library ("../index.html",
    which escapes the extracted folder) is rewritten to the online
    library URL so the extracted copy has no broken relative path.

Integrity: templates/downloads/SHA256SUMS.txt (sha256sum format) plus
downloadSha256/downloadBytes in catalog.json. The hash cannot live in
the ZIP's own template.json (self-reference), so it lives outside it.

Idempotent. Run order: label_delivery -> accept_zip_standalone ->
label_delivery (flips browserTested from the acceptance report and
repacks) -> accept_zip_standalone (verifies final artifacts).
"""
import hashlib, html, json, os, re, sys, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TPL = os.path.join(ROOT, "templates")
LIB_URL = "https://curzydj8.github.io/website-template/templates/"
ZIP_DATE = (2026, 12, 25, 0, 0, 0)

BADGES = {
    "frontend-only": "纯前端 · 无后端",
    "spec-only": "后端仅规格 · 无可运行服务端",
    "auth:local-demo": "登录/注册：本地演示",
    "form:local-demo": "表单：本地演示不发送",
    "no-server": "免服务器 · 解压双击打开",
    "browser-ok": "浏览器实测 ✓",
    "browser-pending": "浏览器实测：待测",
}

LEGEND_MD = """<!-- delivery-labels -->
## 交付能力标注（每个模板如实标注，不夸大）

每个模板的 `template.json` / `catalog.json` 含 `delivery` 字段，索引页卡片、
ZIP 内 README 同步显示徽章：

| 字段 | 取值 | 含义 |
|---|---|---|
| `backendStatus` | `frontend-only` | 纯前端单文件，后端可选、需自行接入 |
| `backendStatus` | `spec-only` | 五层（后端/数据库/后台/部署）规格已标注，但 ZIP 内**没有可运行的服务端代码** |
| `authMode` | `local-demo` | 七级权限矩阵与注册/登录表单为前端演示，不创建真实账号/会话；正式环境需自接后端 |
| `formMode` | `local-demo` | 联系表单只做本地校验（蜜罐+隐私同意）与成功态演示，**不发送到任何服务器** |
| `requiresServer` | `false` | 解压后直接打开 `index.html`（file://）或放任意静态托管即可；接真实表单/账号时才需服务器 |
| `browserTested` | `true` | 已把 ZIP 解压后用无头 Chromium 以 file:// 打开实测（主题/语言/筛选/表单/注册交互，控制台零报错），见 `templates/ZIP_ACCEPTANCE.md` |

下载完整性：`templates/downloads/SHA256SUMS.txt` 为 82 个 ZIP 的 SHA-256
校验清单（`sha256sum -c SHA256SUMS.txt`），`catalog.json` 每条另含
`downloadSha256` / `downloadBytes`。ZIP 内含完整 MIT 许可文本（LICENSE）。
<!-- /delivery-labels -->
"""


def derive(m, page_html, browser_ok):
    """Capability labels from shipped code; fail loud if code changes."""
    assert "fetch(" not in page_html and "XMLHttpRequest" not in page_html, \
        f"{m['slug']}: page now talks to a network API; re-derive labels"
    assert page_html.count("preventDefault") >= 2, \
        f"{m['slug']}: form/register no longer local-only; re-derive labels"
    backend = m["layers"]["backend"]["status"]
    assert backend in ("optional", "included-spec"), (m["slug"], backend)
    return {
        "backendStatus": "spec-only" if backend == "included-spec" else "frontend-only",
        "authMode": "local-demo",
        "formMode": "local-demo",
        "requiresServer": False,
        "browserTested": bool(browser_ok),
    }


def badge_text(d):
    return " · ".join([
        BADGES[d["backendStatus"]], BADGES["auth:" + d["authMode"]],
        BADGES["form:" + d["formMode"]], BADGES["no-server"],
        BADGES["browser-ok" if d["browserTested"] else "browser-pending"],
    ])


def zip_readme(m):
    d = m["delivery"]
    return (
        f"# {m['brand']} · {m['name']}模板\n\n{m['tagline']}\n\n{m['description']}\n\n"
        f"- 设计：{m['design']['styleName']}（原创，风格方向参考 globalhub 各类官网，不复制）\n"
        f"- 分类：{m['category']['primary']} › {m['category']['secondary']} › {m['category']['tertiary']}\n"
        f"- 三端同步：桌面 >1024 / 平板 641-1024 / 手机 ≤640\n"
        f"- 许可：MIT，纯开源免费（完整文本见同目录 LICENSE）\n\n"
        f"## 交付能力（如实标注）\n\n"
        f"{badge_text(d)}\n\n"
        f"- 后端：{'五层规格见 template.json 的 layers，ZIP 内无可运行服务端代码，需按规格自建或接入' if d['backendStatus'] == 'spec-only' else '纯前端，后端可选，需自行接入表单/账号接口'}\n"
        f"- 登录/注册：七级 guest→user→member→contributor→editor→admin→super_admin 权限矩阵与注册入口（页面 #roles）为本地演示，不创建真实账号；正式环境由后端创建账号并下发会话\n"
        f"- 表单：本地校验演示（蜜罐+隐私同意），不发送到任何服务器；上线需自接接口\n"
        f"- 运行：解压后直接打开 index.html 即可（免服务器、无外部依赖），改文案与配色变量即可使用；也可放任意静态托管\n"
        f"- 完整性：本 ZIP 的 SHA-256 见模板库 downloads/SHA256SUMS.txt 与 catalog.json 的 downloadSha256\n"
    )


def write_zip(zpath, slug, page_html, meta, readme, license_text):
    entries = [
        (f"{slug}/index.html", page_html.encode("utf-8")),
        (f"{slug}/template.json", json.dumps(meta, ensure_ascii=False, indent=1).encode("utf-8")),
        (f"{slug}/README.md", readme.encode("utf-8")),
        (f"{slug}/LICENSE", license_text.encode("utf-8")),
    ]
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in entries:
            info = zipfile.ZipInfo(name, date_time=ZIP_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, data)


def sync_legend(path):
    txt = open(path, encoding="utf-8").read()
    if "<!-- delivery-labels -->" in txt:
        txt = re.sub(r"<!-- delivery-labels -->.*?<!-- /delivery-labels -->\n?",
                     LEGEND_MD, txt, flags=re.S)
    else:
        txt = txt.rstrip() + "\n\n" + LEGEND_MD
    open(path, "w", encoding="utf-8").write(txt)


def main():
    cat_path = os.path.join(TPL, "catalog.json")
    cat = json.load(open(cat_path, encoding="utf-8"))
    license_text = open(os.path.join(ROOT, "LICENSE"), encoding="utf-8").read()
    assert "Permission is hereby granted" in license_text

    browser_ok = {}
    acc_path = os.path.join(TPL, "zip-acceptance.json")
    if os.path.isfile(acc_path):
        acc = json.load(open(acc_path, encoding="utf-8"))
        browser_ok = {r["slug"]: bool(r.get("browserOk")) for r in acc.get("rows", [])}

    sums = []
    for m in cat["templates"]:
        slug = m["slug"]
        page = open(os.path.join(TPL, slug, "index.html"), encoding="utf-8").read()
        m["delivery"] = derive(m, page, browser_ok.get(slug, False))
        # standalone copy: library nav link must not escape the folder
        standalone = page.replace('href="../index.html"', f'href="{LIB_URL}"')
        assert "../" not in standalone, f"{slug}: other escaping relative refs"
        meta = {k: v for k, v in m.items()
                if k not in ("downloadSha256", "downloadBytes")}
        with open(os.path.join(TPL, slug, "template.json"), "w", encoding="utf-8") as fh:
            json.dump(meta, fh, ensure_ascii=False, indent=1)
        zpath = os.path.join(TPL, "downloads", slug + ".zip")
        write_zip(zpath, slug, standalone, meta, zip_readme(m), license_text)
        blob = open(zpath, "rb").read()
        m["downloadSha256"] = hashlib.sha256(blob).hexdigest()
        m["downloadBytes"] = len(blob)
        sums.append(f"{m['downloadSha256']}  {slug}.zip")

    cat["deliveryLegend"] = {
        "backendStatus": {"frontend-only": "纯前端，后端可选自接",
                          "spec-only": "五层规格已标注，ZIP 内无可运行服务端"},
        "authMode": {"local-demo": "注册/登录前端演示，无真实账号/会话"},
        "formMode": {"local-demo": "表单本地校验演示，不发送"},
        "requiresServer": "false=解压打开 index.html 即可",
        "browserTested": "true=ZIP 解压后无头 Chromium file:// 实测通过",
        "sha256Sums": "downloads/SHA256SUMS.txt",
    }
    with open(cat_path, "w", encoding="utf-8") as fh:
        json.dump(cat, fh, ensure_ascii=False, indent=1)
    with open(os.path.join(TPL, "downloads", "SHA256SUMS.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(sorted(sums, key=lambda s: s.split("  ")[1])) + "\n")

    # index card badges (marker-guarded, replace on re-run)
    idx_path = os.path.join(TPL, "index.html")
    idx = open(idx_path, encoding="utf-8").read()
    for m in cat["templates"]:
        slug = m["slug"]
        badge = (f'<p class="meta cap-badges" data-cap="{slug}">'
                 f'{html.escape(badge_text(m["delivery"]))}</p>')
        pat = re.compile(r'<p class="meta cap-badges" data-cap="' + re.escape(slug) + r'">.*?</p>')
        if pat.search(idx):
            idx = pat.sub(badge, idx, count=1)
        else:
            anchor = f'data-dl="{slug}"'
            pos = idx.find(anchor)
            assert pos >= 0, f"index card anchor missing: {slug}"
            endp = idx.find("</p>", pos)
            idx = idx[:endp + 4] + badge + idx[endp + 4:]
    open(idx_path, "w", encoding="utf-8").write(idx)

    sync_legend(os.path.join(TPL, "README.md"))
    sync_legend(os.path.join(ROOT, "README.md"))

    from collections import Counter
    print("labeled", len(cat["templates"]),
          Counter(m["delivery"]["backendStatus"] for m in cat["templates"]),
          "browserTested", sum(m["delivery"]["browserTested"] for m in cat["templates"]))


if __name__ == "__main__":
    main()
