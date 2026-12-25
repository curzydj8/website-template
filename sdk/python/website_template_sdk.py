"""website-template Python SDK (phase 1, optional, zero third-party deps).

Read-only catalog access + validation + deterministic audit + install.
Nothing here is imported by server.py by default; opting in is explicit.

    from website_template_sdk import Catalog
    cat = Catalog()                      # auto-locates templates/catalog.json
    cat.search("博客")                    # synonym-aware, deterministic ranking
    cat.get("blog-personal")
    cat.validate()                       # structural errors/warnings
    cat.audit()                          # scored audit of every template
    cat.install("blog-personal", "/tmp/my-site")
"""
import hashlib
import json
import os
import re
import shutil
from collections import Counter

__all__ = ["Catalog", "find_root", "validate_template", "audit_template",
           "REQUIRED_FIELDS", "SLUG_RE"]
__version__ = "0.1.0"

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")
HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
REQUIRED_FIELDS = ("id", "slug", "name", "brand", "tagline", "description",
                   "version", "author", "license", "category", "tags",
                   "features", "preview", "metaFile", "delivery")
DELIVERY_BACKEND = {"frontend-only", "spec-only"}
DELIVERY_MODES = {"local-demo", "real", "none"}


def find_root(start=None):
    """Walk up from start (default: this file / cwd) to find templates/catalog.json."""
    starts = [start] if start else [os.path.dirname(os.path.abspath(__file__)), os.getcwd()]
    for s in starts:
        d = os.path.abspath(s)
        for _ in range(6):
            if os.path.isfile(os.path.join(d, "templates", "catalog.json")):
                return d
            parent = os.path.dirname(d)
            if parent == d:
                break
            d = parent
    raise FileNotFoundError("templates/catalog.json not found; pass root= explicitly")


def _issue(level, code, message, slug=None):
    return {"level": level, "code": code, "message": message, "slug": slug}


class Catalog:
    """In-memory view of templates/catalog.json under a repo root."""

    def __init__(self, root=None, catalog_path=None):
        if catalog_path:
            self.catalog_path = os.path.abspath(catalog_path)
            self.root = root or os.path.dirname(os.path.dirname(self.catalog_path))
        else:
            self.root = os.path.abspath(root) if root else find_root()
            self.catalog_path = os.path.join(self.root, "templates", "catalog.json")
        with open(self.catalog_path, encoding="utf-8") as f:
            self.data = json.load(f)
        self.templates = list(self.data.get("templates", []))
        self._by_slug = {t.get("slug"): t for t in self.templates}
        self._by_id = {t.get("id"): t for t in self.templates}
        self.synonyms = self.data.get("synonyms", {}) or {}

    # ---- directory query -------------------------------------------------
    def __len__(self):
        return len(self.templates)

    def get(self, slug_or_id):
        """Look up by slug or id; returns the entry dict or None."""
        return self._by_slug.get(slug_or_id) or self._by_id.get(slug_or_id)

    def list(self, category=None, tag=None, feature=None, backend=None,
             limit=None, offset=0):
        """Filtered listing, catalog order preserved (deterministic)."""
        out = []
        for t in self.templates:
            cat = t.get("category") or {}
            if category and category not in (cat.get("primary"), cat.get("secondary"),
                                             cat.get("tertiary")):
                continue
            if tag and tag not in (t.get("tags") or []):
                continue
            if feature and feature not in (t.get("features") or []):
                continue
            if backend and (t.get("delivery") or {}).get("backendStatus") != backend:
                continue
            out.append(t)
        return out[offset: offset + limit if limit else None]

    def _expand(self, query):
        terms = [w for w in re.split(r"[\s,，、/]+", query.strip().lower()) if w]
        expanded = list(terms)
        for term in terms:
            for key, syns in self.synonyms.items():
                group = [key.lower()] + [str(s).lower() for s in syns]
                if term in group:
                    expanded.extend(g for g in group if g not in expanded)
        return expanded

    def search(self, query, category=None, limit=20):
        """Synonym-aware search. Returns [{template, score, matched}] best first.

        Scoring is pure string matching (no network, no randomness): exact
        slug/name/tag hits outweigh description hits; ties keep catalog order.
        """
        terms = self._expand(query or "")
        if not terms:
            return []
        results = []
        for idx, t in enumerate(self.templates):
            cat = t.get("category") or {}
            if category and category not in (cat.get("primary"), cat.get("secondary"),
                                             cat.get("tertiary")):
                continue
            fields = [
                (10, [t.get("slug", ""), t.get("name", ""), t.get("brand", "")]),
                (8, list(t.get("tags") or [])),
                (6, [cat.get("primary", ""), cat.get("secondary", ""),
                     cat.get("tertiary", ""), t.get("style", "")]),
                (4, list(t.get("features") or [])),
                (2, [t.get("tagline", ""), t.get("description", "")]),
            ]
            score, matched = 0, []
            for term in terms:
                best = 0
                for weight, values in fields:
                    if any(term in str(v).lower() for v in values):
                        best = max(best, weight)
                if best:
                    score += best
                    matched.append(term)
            if score:
                results.append((score, -idx, t, matched))
        results.sort(key=lambda r: (r[0], r[1]), reverse=True)
        return [{"template": t, "score": s, "matched": m}
                for s, _, t, m in results[:limit]]

    def stats(self):
        cats = Counter((t.get("category") or {}).get("primary", "?")
                       for t in self.templates)
        backends = Counter((t.get("delivery") or {}).get("backendStatus", "?")
                           for t in self.templates)
        grades = Counter((t.get("metrics") or {}).get("qualityGrade", "?")
                         for t in self.templates)
        scores = [(t.get("metrics") or {}).get("qualityScore") for t in self.templates]
        scores = [s for s in scores if isinstance(s, (int, float))]
        return {
            "count": len(self.templates),
            "catalogCountField": self.data.get("count"),
            "schemaVersion": self.data.get("schemaVersion"),
            "license": self.data.get("license"),
            "categories": dict(sorted(cats.items())),
            "backendStatus": dict(sorted(backends.items())),
            "qualityGrades": dict(sorted(grades.items())),
            "qualityScoreAvg": round(sum(scores) / len(scores), 2) if scores else None,
            "browserTested": sum(1 for t in self.templates
                                 if (t.get("delivery") or {}).get("browserTested")),
            "requiresServer": sum(1 for t in self.templates
                                  if (t.get("delivery") or {}).get("requiresServer")),
        }

    # ---- validation / audit ---------------------------------------------
    def validate(self, slug=None):
        """Structural validation. Returns {ok, errors, warnings, checked}."""
        entries = [self.get(slug)] if slug else self.templates
        if slug and entries[0] is None:
            return {"ok": False, "checked": 0, "warnings": [],
                    "errors": [_issue("error", "not-found", f"no template: {slug}", slug)]}
        issues = []
        if not slug:
            for field in ("slug", "id"):
                seen = Counter(t.get(field) for t in self.templates)
                for value, n in sorted(seen.items(), key=lambda kv: str(kv[0])):
                    if n > 1:
                        issues.append(_issue("error", f"duplicate-{field}",
                                             f"{field} {value!r} appears {n} times"))
            if self.data.get("count") != len(self.templates):
                issues.append(_issue("warn", "count-mismatch",
                                     f"catalog count={self.data.get('count')} "
                                     f"but {len(self.templates)} entries"))
        for t in entries:
            issues.extend(validate_template(t, self.root))
        errors = [i for i in issues if i["level"] == "error"]
        warnings = [i for i in issues if i["level"] == "warn"]
        return {"ok": not errors, "checked": len(entries),
                "errors": errors, "warnings": warnings}

    def audit(self, slug=None):
        """Deterministic scored audit (see audit_template)."""
        entries = [self.get(slug)] if slug else self.templates
        if slug and entries[0] is None:
            raise KeyError(f"no template: {slug}")
        results = [audit_template(t, self.root) for t in entries]
        dims = ("files", "metadata", "external", "security", "delivery")
        summary = {
            "checked": len(results),
            "scoreAvg": round(sum(r["score"] for r in results) / len(results), 2)
                        if results else None,
            "scoreMin": min((r["score"] for r in results), default=None),
            "scoreMax": max((r["score"] for r in results), default=None),
            "grades": dict(sorted(Counter(r["grade"] for r in results).items())),
            "dimensionAvg": {d: round(sum(r["dimensions"][d] for r in results)
                                      / len(results), 2) if results else None
                             for d in dims},
            "findings": dict(sorted(Counter(f["level"] for r in results
                                            for f in r["findings"]).items())),
            "duplicates": {field: sorted(v for v, n in
                                         Counter(t.get(field) for t in entries).items()
                                         if v and n > 1)
                           for field in ("brand", "tagline", "description")},
        }
        return {"summary": summary, "results": results}

    # ---- install ---------------------------------------------------------
    def install(self, slug, dest, force=False):
        """Copy a template directory to dest. Refuses non-empty dest unless force.

        Returns {slug, dest, files:[relative paths]}. Never writes outside dest.
        """
        t = self.get(slug)
        if t is None:
            raise KeyError(f"no template: {slug}")
        slug = t["slug"]
        if not SLUG_RE.match(slug):
            raise ValueError(f"unsafe slug: {slug!r}")
        src = os.path.join(self.root, "templates", slug)
        if not os.path.isdir(src):
            raise FileNotFoundError(f"template dir missing: {src}")
        dest = os.path.abspath(dest)
        if os.path.isdir(dest) and os.listdir(dest) and not force:
            raise FileExistsError(f"destination not empty (use force): {dest}")
        os.makedirs(dest, exist_ok=True)
        copied = []
        for name in sorted(os.listdir(src)):
            s = os.path.join(src, name)
            if os.path.isfile(s):
                shutil.copy2(s, os.path.join(dest, name))
                copied.append(name)
        return {"slug": slug, "dest": dest, "files": copied}


def _safe_join(root, rel):
    """Join rel under root; return None if it escapes (path traversal guard)."""
    p = os.path.normpath(os.path.join(root, rel or ""))
    return p if p == root or p.startswith(root + os.sep) else None


def validate_template(t, root):
    """Structural checks for one catalog entry. Returns a list of issues."""
    slug = t.get("slug")
    issues = []
    for field in REQUIRED_FIELDS:
        if t.get(field) in (None, "", [], {}):
            issues.append(_issue("error", "missing-field",
                                 f"required field missing/empty: {field}", slug))
    if slug and not SLUG_RE.match(str(slug)):
        issues.append(_issue("error", "bad-slug", f"slug not kebab-case: {slug!r}", slug))
    if t.get("version") and not SEMVER_RE.match(str(t["version"])):
        issues.append(_issue("warn", "bad-version",
                             f"version not semver: {t['version']!r}", slug))
    if t.get("accent") and not HEX_RE.match(str(t["accent"])):
        issues.append(_issue("warn", "bad-accent",
                             f"accent not #rrggbb: {t['accent']!r}", slug))
    cat = t.get("category") or {}
    for level in ("primary", "secondary", "tertiary"):
        if not cat.get(level):
            issues.append(_issue("warn", "category-incomplete",
                                 f"category.{level} empty", slug))
    templates_dir = os.path.join(root, "templates")
    for field in ("preview", "metaFile", "download", "thumbnail"):
        rel = t.get(field)
        if not rel:
            continue
        p = _safe_join(templates_dir, rel)
        if p is None:
            issues.append(_issue("error", "path-escape",
                                 f"{field} escapes templates/: {rel}", slug))
        elif not os.path.isfile(p):
            issues.append(_issue("error", "missing-file",
                                 f"{field} file missing: {rel}", slug))
    delivery = t.get("delivery") or {}
    if delivery.get("backendStatus") not in DELIVERY_BACKEND:
        issues.append(_issue("error", "delivery-backend",
                             f"delivery.backendStatus invalid: "
                             f"{delivery.get('backendStatus')!r}", slug))
    for mode in ("authMode", "formMode"):
        if delivery.get(mode) not in DELIVERY_MODES:
            issues.append(_issue("warn", "delivery-mode",
                                 f"delivery.{mode} unlabeled: {delivery.get(mode)!r}", slug))
    if not isinstance(delivery.get("requiresServer"), bool):
        issues.append(_issue("warn", "delivery-requires-server",
                             "delivery.requiresServer must be bool", slug))
    # catalog <-> template.json consistency
    meta_rel = t.get("metaFile")
    meta_path = _safe_join(templates_dir, meta_rel) if meta_rel else None
    if meta_path and os.path.isfile(meta_path):
        try:
            with open(meta_path, encoding="utf-8") as f:
                meta = json.load(f)
            for field in ("id", "slug", "name", "version"):
                if meta.get(field) != t.get(field):
                    issues.append(_issue("error", "meta-mismatch",
                                         f"template.json {field}={meta.get(field)!r} "
                                         f"!= catalog {t.get(field)!r}", slug))
        except (OSError, ValueError) as e:
            issues.append(_issue("error", "meta-unparseable",
                                 f"template.json unreadable: {e}", slug))
    return issues


# ---- deterministic audit --------------------------------------------------
# Five dimensions x 20 points. Pure file/string inspection: no network,
# no clock, no randomness, so identical input always yields identical scores.

_RESOURCE_RE = re.compile(
    r"<(?:script|link|img|iframe|source|video|audio|embed)\b[^>]*?"
    r"(?:src|href)\s*=\s*[\"']([^\"']+)[\"']", re.I)
_ANCHOR_RE = re.compile(r"<a\b[^>]*?href\s*=\s*[\"']([^\"']+)[\"']", re.I)
_BLANK_RE = re.compile(r"<a\b[^>]*target\s*=\s*[\"']_blank[\"'][^>]*>", re.I)
_HANDLER_RE = re.compile(r"\son[a-z]+\s*=", re.I)
_SECRET_RE = re.compile(
    r"(?:api[_-]?key|secret|password|passwd|access[_-]?token)\s*[:=]\s*"
    r"[\"'][A-Za-z0-9_\-]{12,}[\"']", re.I)


def _luminance(hex_color):
    channels = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
              for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _contrast_ratio(a, b):
    la, lb = _luminance(a), _luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def _grade(score):
    return ("A" if score >= 90 else "B" if score >= 80 else
            "C" if score >= 70 else "D" if score >= 60 else "F")


def audit_template(t, root):
    slug = t.get("slug")
    templates_dir = os.path.join(root, "templates")
    findings = []

    def add(level, dim, code, message):
        findings.append({"level": level, "dimension": dim,
                         "code": code, "message": message})

    # files (20)
    files = 0
    index_path = os.path.join(templates_dir, slug or "", "index.html")
    html = ""
    if os.path.isfile(index_path):
        files += 6
        size = os.path.getsize(index_path)
        if size >= 10240:
            files += 3
        elif size >= 2048:
            files += 1
            add("warn", "files", "index-small", f"index.html only {size} bytes")
        else:
            add("error", "files", "index-tiny", f"index.html only {size} bytes")
        with open(index_path, encoding="utf-8", errors="ignore") as f:
            html = f.read()
        basics = [("<!doctype", "doctype"), ("lang=", "html lang"),
                  ('name="viewport"', "viewport meta"), ("<title>", "title"),
                  ('name="description"', "description meta")]
        low = html.lower()
        missing = [label for needle, label in basics if needle not in low]
        files += round(3 * (len(basics) - len(missing)) / len(basics), 2)
        for label in missing:
            add("warn", "files", "html-basic-missing", f"missing {label}")
    else:
        add("error", "files", "index-missing", "index.html missing")
    meta_path = _safe_join(templates_dir, t.get("metaFile") or "")
    if meta_path and os.path.isfile(meta_path):
        try:
            with open(meta_path, encoding="utf-8") as f:
                json.load(f)
            files += 4
        except ValueError:
            add("error", "files", "meta-unparseable", "template.json is not valid JSON")
    else:
        add("error", "files", "meta-missing", "template.json missing")
    zip_path = _safe_join(templates_dir, t.get("download") or "")
    if zip_path and os.path.isfile(zip_path):
        files += 2
    else:
        add("warn", "files", "download-missing", "download zip missing")
    thumb_path = _safe_join(templates_dir, t.get("thumbnail") or "")
    if thumb_path and os.path.isfile(thumb_path):
        files += 2
    else:
        add("warn", "files", "thumbnail-missing", "thumbnail missing")

    # metadata (20)
    present = sum(1 for f in REQUIRED_FIELDS if t.get(f) not in (None, "", [], {}))
    metadata = round(8 * present / len(REQUIRED_FIELDS), 2)
    if present < len(REQUIRED_FIELDS):
        add("error", "metadata", "fields-missing",
            f"{len(REQUIRED_FIELDS) - present} required fields missing")
    cat = t.get("category") or {}
    metadata += sum(1 for lv in ("primary", "secondary", "tertiary") if cat.get(lv))
    if len(t.get("tags") or []) >= 3:
        metadata += 2
    else:
        add("warn", "metadata", "tags-few", "fewer than 3 tags")
    if len(t.get("features") or []) >= 5:
        metadata += 2
    else:
        add("warn", "metadata", "features-few", "fewer than 5 features")
    if SEMVER_RE.match(str(t.get("version", ""))):
        metadata += 1
    else:
        add("warn", "metadata", "version-not-semver", f"version={t.get('version')!r}")
    if t.get("license"):
        metadata += 0.5
    if t.get("original") is True:
        metadata += 0.5
    else:
        add("warn", "metadata", "not-original", "original flag is not true")
    # Design palette contrast (WCAG relative luminance, accent on bg).
    palette = (t.get("design") or {}).get("palette") or {}
    accent, bg = palette.get("accent") or t.get("accent"), palette.get("bg")
    if accent and bg and HEX_RE.match(str(accent)) and HEX_RE.match(str(bg)):
        ratio = _contrast_ratio(accent, bg)
        if ratio >= 4.5:
            metadata += 3
        elif ratio >= 3.0:
            metadata += 1.5
            add("warn", "metadata", "accent-contrast",
                f"accent/bg contrast {ratio:.2f}:1 (< 4.5:1; ok for large text only)")
        else:
            add("warn", "metadata", "accent-contrast-low",
                f"accent/bg contrast {ratio:.2f}:1 (< 3:1)")
    else:
        metadata += 1.5
        add("info", "metadata", "palette-missing",
            "design palette incomplete; contrast not checked")
    metadata = min(20.0, metadata)

    # external resources (20): loaded resources only; plain anchors are info.
    external = 20.0
    resources = _RESOURCE_RE.findall(html)
    ext_loaded = [u for u in resources
                  if u.startswith(("http://", "https://", "//"))]
    insecure = [u for u in resources if u.startswith("http://")]
    if insecure:
        deduct = min(10, 5 * len(insecure))
        external -= deduct
        add("error", "external", "http-resource",
            f"{len(insecure)} resource(s) loaded over http://")
    secure_ext = [u for u in ext_loaded if not u.startswith("http://")]
    if secure_ext:
        external -= min(12, 4 * len(secure_ext))
        add("warn", "external", "external-resource",
            f"{len(secure_ext)} external resource(s) loaded: "
            + ", ".join(sorted(set(secure_ext))[:3]))
    anchors = [u for u in _ANCHOR_RE.findall(html) if u.startswith(("http://", "https://"))]
    if anchors:
        add("info", "external", "external-anchors",
            f"{len(anchors)} external anchor link(s) (not loaded resources)")
    external = max(0.0, external)

    # security (20)
    security = 20.0
    checks = [
        ("eval(", 6, "eval", "eval() usage"),
        ("document.write", 6, "document-write", "document.write usage"),
        ("javascript:", 6, "javascript-url", "javascript: URL"),
    ]
    for needle, deduct, code, label in checks:
        if needle in html.lower():
            security -= deduct
            add("error", "security", code, label)
    # innerHTML with a pure string literal is safe; flag dynamic RHS only.
    dynamic_inner = [rhs for rhs in
                     re.findall(r"innerHTML\s*\+?=\s*([^;\n]+)", html)
                     if not re.fullmatch(r"'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"",
                                         rhs.strip().rstrip("}").strip())]
    if dynamic_inner:
        security -= min(4, len(dynamic_inner))
        add("warn", "security", "innerhtml-dynamic",
            f"innerHTML assigned a dynamic value {len(dynamic_inner)} time(s); "
            "ensure values are escaped")
    n_handler = len(_HANDLER_RE.findall(html))
    if n_handler:
        security -= min(6, 2 * n_handler)
        add("warn", "security", "inline-handler",
            f"{n_handler} inline on* event handler(s) (CSP-hostile)")
    blank_unsafe = [tag for tag in _BLANK_RE.findall(html)
                    if "noopener" not in tag.lower()]
    if blank_unsafe:
        security -= min(3, len(blank_unsafe))
        add("warn", "security", "blank-noopener",
            f"{len(blank_unsafe)} target=_blank link(s) without rel=noopener")
    if _SECRET_RE.search(html):
        security -= 10
        add("error", "security", "possible-secret",
            "possible hardcoded secret in index.html")
    security = max(0.0, security)

    # delivery labeling (20)
    delivery_score = 0.0
    delivery = t.get("delivery") or {}
    if delivery:
        delivery_score += 4
    else:
        add("error", "delivery", "delivery-missing", "no delivery labeling")
    if delivery.get("backendStatus") in DELIVERY_BACKEND:
        delivery_score += 4
    elif delivery:
        add("error", "delivery", "backend-unlabeled",
            f"backendStatus={delivery.get('backendStatus')!r}")
    for mode in ("authMode", "formMode"):
        if delivery.get(mode) in DELIVERY_MODES:
            delivery_score += 2
        elif delivery:
            add("warn", "delivery", f"{mode}-unlabeled",
                f"{mode}={delivery.get(mode)!r}")
    if isinstance(delivery.get("requiresServer"), bool):
        delivery_score += 2
    if delivery.get("browserTested") is True:
        delivery_score += 3
    else:
        add("warn", "delivery", "not-browser-tested",
            "browserTested is not true")
    expected_sha = t.get("downloadSha256")
    if expected_sha and zip_path and os.path.isfile(zip_path):
        h = hashlib.sha256()
        with open(zip_path, "rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
        if h.hexdigest() == expected_sha:
            delivery_score += 3
        else:
            add("error", "delivery", "sha256-mismatch",
                "download zip sha256 != catalog downloadSha256")
    elif expected_sha:
        add("warn", "delivery", "sha256-unverifiable",
            "downloadSha256 present but zip missing")
    else:
        add("warn", "delivery", "sha256-missing", "no downloadSha256 in catalog")
    delivery_score = min(20.0, delivery_score)

    dimensions = {"files": round(files, 2), "metadata": round(metadata, 2),
                  "external": round(external, 2), "security": round(security, 2),
                  "delivery": round(delivery_score, 2)}
    score = round(sum(dimensions.values()), 2)
    return {"slug": slug, "name": t.get("name"), "score": score,
            "grade": _grade(score), "dimensions": dimensions,
            "findings": findings}
