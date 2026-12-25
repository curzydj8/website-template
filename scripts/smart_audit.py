#!/usr/bin/env python3
"""Deterministic smart audit over all catalog templates (phase 1, optional).

Checks each template on five 20-point dimensions — files, metadata
(incl. design-palette WCAG contrast), external resources, security,
delivery labeling — with pure file/string inspection: no network, no
clock, no randomness, so identical input yields byte-identical reports
(the JSON carries no timestamp on purpose).

    python3 scripts/smart_audit.py                      # summary to stdout
    python3 scripts/smart_audit.py --out-dir reports    # + JSON & MD reports
    python3 scripts/smart_audit.py --slug blog-personal
    python3 scripts/smart_audit.py --min-score 90       # CI gate, exit 1 below
"""
import argparse
import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "sdk", "python"))
from website_template_sdk import Catalog  # noqa: E402

DIMS = ("files", "metadata", "external", "security", "delivery")
DIM_LABEL = {"files": "文件", "metadata": "元数据", "external": "外链",
             "security": "安全", "delivery": "交付标注"}


def render_markdown(report):
    s = report["summary"]
    lines = [
        "# 智能审计报告（确定性）",
        "",
        f"- 模板数：{s['checked']}，均分 {s['scoreAvg']}，"
        f"最低 {s['scoreMin']}，最高 {s['scoreMax']}",
        f"- 等级分布：{s['grades']}（A≥90 B≥80 C≥70 D≥60 F<60）",
        "- 维度均分（各 20 分）：" + "，".join(
            f"{DIM_LABEL[d]} {s['dimensionAvg'][d]}" for d in DIMS),
        f"- 发现：{s['findings'] or '无'}",
        "- 重复品牌/标语/描述：" + (
            "无" if not any(s["duplicates"].values()) else str(s["duplicates"])),
        "",
        "## 最低分 10 个",
        "",
        "| slug | 名称 | 分数 | 等级 | " + " | ".join(DIM_LABEL[d] for d in DIMS) + " |",
        "|---|---|---|---|" + "---|" * len(DIMS),
    ]
    for r in sorted(report["results"], key=lambda r: (r["score"], r["slug"]))[:10]:
        lines.append(
            f"| {r['slug']} | {r['name']} | {r['score']} | {r['grade']} | "
            + " | ".join(str(r["dimensions"][d]) for d in DIMS) + " |")
    findings = [(r["slug"], f) for r in report["results"] for f in r["findings"]]
    lines += ["", f"## 全部发现（{len(findings)} 条）", ""]
    if not findings:
        lines.append("无。")
    else:
        by_code = Counter((f["level"], f["dimension"], f["code"])
                          for _, f in findings)
        lines += ["| 级别 | 维度 | 代码 | 条数 |", "|---|---|---|---|"]
        lines += [f"| {lv} | {DIM_LABEL[dim]} | {code} | {n} |"
                  for (lv, dim, code), n in sorted(by_code.items())]
        lines += ["", "| slug | 级别 | 维度 | 说明 |", "|---|---|---|---|"]
        lines += [f"| {slug} | {f['level']} | {DIM_LABEL[f['dimension']]} | "
                  f"{f['message']} |" for slug, f in findings]
    lines += ["", "## 全部模板分数", "",
              "| slug | 名称 | 分数 | 等级 |", "|---|---|---|---|"]
    lines += [f"| {r['slug']} | {r['name']} | {r['score']} | {r['grade']} |"
              for r in sorted(report["results"],
                              key=lambda r: (-r["score"], r["slug"]))]
    lines += ["", "评分口径：五维度各 20 分，纯文件/字符串检查，"
              "无网络、无时钟、无随机；同输入必同输出。"]
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", help="repo root (default: auto-detect)")
    parser.add_argument("--slug", help="audit one template only")
    parser.add_argument("--out-dir",
                        help="write smart-audit.json and smart-audit.md here")
    parser.add_argument("--min-score", type=float,
                        help="exit 1 if any template scores below this")
    args = parser.parse_args(argv)

    cat = Catalog(root=args.root)
    report = cat.audit(args.slug)
    report = {"tool": "smart_audit", "catalogCount": len(cat),
              "summary": report["summary"], "results": report["results"]}
    s = report["summary"]
    print(f"audited {s['checked']} template(s): avg {s['scoreAvg']} "
          f"min {s['scoreMin']} max {s['scoreMax']} grades {s['grades']}")
    print("dimension avg: " + ", ".join(f"{d}={s['dimensionAvg'][d]}"
                                         for d in DIMS))
    print(f"findings: {s['findings'] or 'none'}")
    if args.out_dir:
        os.makedirs(args.out_dir, exist_ok=True)
        json_path = os.path.join(args.out_dir, "smart-audit.json")
        md_path = os.path.join(args.out_dir, "smart-audit.md")
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2, sort_keys=True)
            f.write("\n")
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(render_markdown(report))
        print(f"wrote {json_path} and {md_path}")
    if args.min_score is not None and (s["scoreMin"] or 0) < args.min_score:
        print(f"FAIL: min score {s['scoreMin']} < {args.min_score}",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
