#!/usr/bin/env python3
"""wt — website-template CLI (phase 1, optional, zero third-party deps).

    python3 tools/wt.py search 博客
    python3 tools/wt.py list --category 行业服务站 --limit 10
    python3 tools/wt.py info blog-personal
    python3 tools/wt.py install blog-personal ./my-site
    python3 tools/wt.py validate [--slug X]     # exit 1 on errors
    python3 tools/wt.py audit [--slug X] [--min-score 80]
    python3 tools/wt.py stats

Global flags: --root DIR (repo root), --json (machine-readable output).
Reads templates/catalog.json via sdk/python/website_template_sdk.py.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "sdk", "python"))
from website_template_sdk import Catalog  # noqa: E402


def _emit(args, payload, human):
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(human)


def _brief(t):
    cat = (t.get("category") or {}).get("primary", "")
    return f"{t['slug']:<28} {t.get('name', '')}  [{cat}]  v{t.get('version', '')}"


def cmd_search(args, cat):
    hits = cat.search(args.query, category=args.category, limit=args.limit)
    payload = [{"slug": h["template"]["slug"], "name": h["template"].get("name"),
                "score": h["score"], "matched": h["matched"]} for h in hits]
    human = "\n".join(f"{h['score']:>4}  {_brief(h['template'])}" for h in hits) \
        or "no matches"
    _emit(args, payload, human)
    return 0 if hits else 1


def cmd_list(args, cat):
    items = cat.list(category=args.category, tag=args.tag, feature=args.feature,
                     backend=args.backend, limit=args.limit, offset=args.offset)
    _emit(args, [{"slug": t["slug"], "name": t.get("name"),
                  "category": (t.get("category") or {}).get("primary"),
                  "version": t.get("version")} for t in items],
          "\n".join(_brief(t) for t in items) or "no templates")
    return 0


def cmd_info(args, cat):
    t = cat.get(args.slug)
    if t is None:
        print(f"no template: {args.slug}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(t, ensure_ascii=False, indent=2))
    else:
        d = t.get("delivery") or {}
        print(f"{t['name']} ({t['slug']}) v{t.get('version')} — {t.get('brand')}")
        print(t.get("description", ""))
        print("category:", " / ".join(str((t.get("category") or {}).get(k, ""))
                                      for k in ("primary", "secondary", "tertiary")))
        print("tags:", ", ".join(t.get("tags") or []))
        print("features:", ", ".join(t.get("features") or []))
        print(f"delivery: backend={d.get('backendStatus')} auth={d.get('authMode')} "
              f"form={d.get('formMode')} requiresServer={d.get('requiresServer')} "
              f"browserTested={d.get('browserTested')}")
        print("preview:", t.get("preview"), " download:", t.get("download"))
    return 0


def cmd_install(args, cat):
    try:
        result = cat.install(args.slug, args.dest, force=args.force)
    except (KeyError, ValueError, FileNotFoundError, FileExistsError) as e:
        print(f"install failed: {e}", file=sys.stderr)
        return 1
    _emit(args, result,
          f"installed {result['slug']} -> {result['dest']} "
          f"({', '.join(result['files'])})\n"
          f"open {os.path.join(result['dest'], 'index.html')} in a browser")
    return 0


def cmd_validate(args, cat):
    result = cat.validate(args.slug)
    lines = [f"checked {result['checked']} template(s): "
             f"{len(result['errors'])} error(s), {len(result['warnings'])} warning(s)"]
    lines += [f"  ERROR {i['slug']} {i['code']}: {i['message']}"
              for i in result["errors"]]
    lines += [f"  warn  {i['slug']} {i['code']}: {i['message']}"
              for i in result["warnings"]]
    _emit(args, result, "\n".join(lines))
    return 0 if result["ok"] else 1


def cmd_audit(args, cat):
    try:
        result = cat.audit(args.slug)
    except KeyError as e:
        print(str(e), file=sys.stderr)
        return 1
    s = result["summary"]
    lines = [f"audited {s['checked']} template(s): avg {s['scoreAvg']} "
             f"min {s['scoreMin']} max {s['scoreMax']} grades {s['grades']}",
             "dimension avg: " + ", ".join(f"{k}={v}"
                                            for k, v in s["dimensionAvg"].items())]
    worst = sorted(result["results"], key=lambda r: (r["score"], r["slug"]))[:10]
    lines += [f"  {r['score']:>6} {r['grade']} {r['slug']}"
              + (f"  ({len(r['findings'])} finding(s))" if r["findings"] else "")
              for r in worst]
    _emit(args, result, "\n".join(lines))
    if args.min_score is not None and (s["scoreMin"] or 0) < args.min_score:
        return 1
    return 0


def cmd_stats(args, cat):
    s = cat.stats()
    human = "\n".join([f"templates: {s['count']}  license: {s['license']}  "
                       f"schema: {s['schemaVersion']}",
                       f"quality avg: {s['qualityScoreAvg']}  grades: {s['qualityGrades']}",
                       f"browserTested: {s['browserTested']}/{s['count']}  "
                       f"requiresServer: {s['requiresServer']}",
                       "categories: " + ", ".join(f"{k}={v}" for k, v
                                                   in s["categories"].items()),
                       "backend: " + ", ".join(f"{k}={v}" for k, v
                                                in s["backendStatus"].items())])
    _emit(args, s, human)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="wt", description=__doc__.splitlines()[0])
    parser.add_argument("--root", help="repo root (default: auto-detect)")
    parser.add_argument("--json", action="store_true", help="JSON output")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("search", help="synonym-aware search")
    p.add_argument("query")
    p.add_argument("--category")
    p.add_argument("--limit", type=int, default=20)
    p.set_defaults(fn=cmd_search)

    p = sub.add_parser("list", help="list templates")
    p.add_argument("--category")
    p.add_argument("--tag")
    p.add_argument("--feature")
    p.add_argument("--backend", choices=["frontend-only", "spec-only"])
    p.add_argument("--limit", type=int)
    p.add_argument("--offset", type=int, default=0)
    p.set_defaults(fn=cmd_list)

    p = sub.add_parser("info", help="show one template")
    p.add_argument("slug")
    p.set_defaults(fn=cmd_info)

    p = sub.add_parser("install", help="copy a template to a directory")
    p.add_argument("slug")
    p.add_argument("dest")
    p.add_argument("--force", action="store_true",
                   help="allow non-empty destination (overwrites same names)")
    p.set_defaults(fn=cmd_install)

    p = sub.add_parser("validate", help="structural validation")
    p.add_argument("--slug")
    p.set_defaults(fn=cmd_validate)

    p = sub.add_parser("audit", help="deterministic scored audit")
    p.add_argument("--slug")
    p.add_argument("--min-score", type=float,
                   help="exit 1 if any template scores below this")
    p.set_defaults(fn=cmd_audit)

    p = sub.add_parser("stats", help="catalog statistics")
    p.set_defaults(fn=cmd_stats)

    args = parser.parse_args(argv)
    try:
        cat = Catalog(root=args.root)
    except FileNotFoundError as e:
        print(str(e), file=sys.stderr)
        return 2
    return args.fn(args, cat)


if __name__ == "__main__":
    raise SystemExit(main())
