// Zero-dependency catalog access: mirrors the Python tools
// (templates/index.html search + scripts/validate_templates.py checks).
import { existsSync, readFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

export function defaultRoot() {
  if (process.env.WT_ROOT) return resolve(process.env.WT_ROOT);
  // node/ lives at repo root, so the repo is one level up.
  return resolve(dirname(fileURLToPath(import.meta.url)), "..", "..");
}

export function loadCatalog(root = defaultRoot()) {
  const path = join(root, "templates", "catalog.json");
  if (!existsSync(path)) throw new Error(`catalog not found: ${path} (use --root)`);
  return JSON.parse(readFileSync(path, "utf8"));
}

function haystack(t) {
  return [
    t.slug, t.name, t.brand, t.tagline, t.description, t.style,
    t.category?.primary, t.category?.secondary, t.category?.tertiary,
    ...(t.tags || []), ...(t.features || []),
  ].filter(Boolean).join(" ").toLowerCase();
}

// Expand a query term through catalog synonyms (both directions), like the
// template library page does.
function expand(term, synonyms) {
  const out = new Set([term]);
  for (const [key, words] of Object.entries(synonyms || {})) {
    if (key.toLowerCase() === term || words.some((w) => w.toLowerCase() === term)) {
      out.add(key.toLowerCase());
      for (const w of words) out.add(w.toLowerCase());
    }
  }
  return [...out];
}

export function searchTemplates(catalog, query, filters = {}) {
  const terms = String(query || "").toLowerCase().split(/\s+/).filter(Boolean);
  let rows = (catalog.templates || []).map((t) => {
    const hay = haystack(t);
    let score = 0;
    for (const term of terms) {
      const variants = expand(term, catalog.synonyms);
      if (variants.some((v) => hay.includes(v))) score += 1;
      if ((t.name || "").toLowerCase().includes(term)) score += 2;
      if ((t.slug || "").toLowerCase().includes(term)) score += 2;
    }
    return { template: t, score };
  });
  if (terms.length) rows = rows.filter((r) => r.score > 0);
  rows = applyFilters(rows.map((r) => ({ ...r.template, _score: r.score })), filters)
    .map((t) => ({ template: t, score: t._score }));
  rows.sort((a, b) => b.score - a.score
    || (b.template.metrics?.qualityScore || 0) - (a.template.metrics?.qualityScore || 0)
    || a.template.slug.localeCompare(b.template.slug));
  return rows.map((r) => r.template);
}

export function applyFilters(templates, filters = {}) {
  return templates.filter((t) => {
    if (filters.primary && t.category?.primary !== filters.primary) return false;
    if (filters.secondary && t.category?.secondary !== filters.secondary) return false;
    if (filters.style && t.style !== filters.style) return false;
    if (filters.minQuality != null
        && (t.metrics?.qualityScore || 0) < filters.minQuality) return false;
    return true;
  });
}

export function listTemplates(catalog, filters = {}) {
  return applyFilters([...(catalog.templates || [])], filters)
    .sort((a, b) => a.slug.localeCompare(b.slug));
}

// Mirror of scripts/validate_templates.py core checks. Keep the two in sync:
// Python remains the full gate (30+ checks); this covers the structural ones
// so Node users get the same pass/fail on real breakage.
export function validateTemplates(root = defaultRoot()) {
  const catalog = loadCatalog(root);
  const tplDir = join(root, "templates");
  const fails = [];
  if (catalog.count !== (catalog.templates || []).length) {
    fails.push({ slug: "catalog", bad: ["catalog count mismatch"] });
  }
  for (const m of catalog.templates || []) {
    const slug = m.slug;
    const htmlPath = join(tplDir, slug, "index.html");
    const metaPath = join(tplDir, slug, "template.json");
    const checks = {
      "index exists": existsSync(htmlPath),
      "template.json exists": existsSync(metaPath),
    };
    if (!Object.values(checks).every(Boolean)) {
      fails.push({ slug, bad: Object.keys(checks).filter((k) => !checks[k]) });
      continue;
    }
    const h = readFileSync(htmlPath, "utf8");
    let meta;
    try { meta = JSON.parse(readFileSync(metaPath, "utf8")); }
    catch { fails.push({ slug, bad: ["template.json invalid JSON"] }); continue; }
    checks["meta id/version/license"] = Boolean(meta.id && meta.version && meta.license === "MIT");
    checks["taxonomy 3 levels"] = ["primary", "secondary", "tertiary"]
      .every((k) => meta.category?.[k]);
    checks["quality score"] = Number.isInteger(meta.metrics?.qualityScore);
    checks["title+description"] = h.includes("<title>") && h.includes('name="description"');
    checks["seo json-ld"] = h.includes("application/ld+json");
    checks["og meta"] = h.includes('property="og:title"');
    checks["dark mode"] = h.includes("themeBtn") && h.includes("prefers-color-scheme");
    checks["i18n toggle"] = h.includes("langBtn") && h.includes("data-i18n");
    checks["a11y skip+focus"] = h.includes('class="skip"') && h.includes(":focus-visible");
    checks["print css"] = h.includes("@media print");
    checks["cookie consent"] = h.includes("cookieOk");
    checks["form honeypot"] = h.includes('class="hp"');
    checks["responsive"] = h.includes('name="viewport"') && h.includes("@media(max-width:640px)");
    checks["no external refs"] = !/(src|href)="https?:\/\//.test(h);
    checks["no mojibake"] = !h.includes("�");
    checks["faq+contact"] = h.includes("常见问题") && h.includes('id="contact"');
    checks["3-device breakpoints"] = h.includes("@media(max-width:1024px)")
      && h.includes("@media(max-width:640px)");
    const ly = meta.layers || {};
    checks["five layers"] = ["frontend", "backend", "database", "admin", "deploy"]
      .every((k) => k in ly);
    checks["devices meta"] = ["desktop", "tablet", "mobile"].every((k) => k in (meta.devices || {}));
    checks["five-layer section"] = h.includes("五层构成");
    const cl = meta.contentLevels || {};
    checks["content levels"] = Number.isInteger(cl.level)
      && (cl.structure || []).length === cl.level && cl.baseline === 8;
    checks["roles7 meta"] = (meta.features || []).includes("auth-roles-7level")
      && (meta.authRoles?.levels || []).length === 7;
    const dv = meta.delivery || {};
    checks["delivery labels"] = ["frontend-only", "spec-only"].includes(dv.backendStatus)
      && dv.authMode === "local-demo" && dv.formMode === "local-demo"
      && dv.requiresServer === false && typeof dv.browserTested === "boolean";
    checks["delivery catalog sync"] = canonical(m.delivery) === canonical(dv);
    checks["download sha256"] = (m.downloadSha256 || "").length === 64
      && Number.isInteger(m.downloadBytes);
    const bad = Object.keys(checks).filter((k) => !checks[k]);
    if (bad.length) fails.push({ slug, bad });
  }
  const idxPath = join(tplDir, "index.html");
  if (!existsSync(idxPath)) {
    fails.push({ slug: "index", bad: ["missing file"] });
  } else {
    const idx = readFileSync(idxPath, "utf8");
    for (const token of ["fPrimary", "fSecondary", "fStyle", "tpl-favs", "compare", "SYN", "preview.html?slug="]) {
      if (!idx.includes(token)) fails.push({ slug: "index", bad: [`missing ${token}`] });
    }
  }
  return {
    ok: fails.length === 0,
    count: catalog.count,
    primary: Object.keys(catalog.taxonomy || {}).length,
    fails,
  };
}

// Key-order-insensitive JSON, matching Python dict equality.
function canonical(v) {
  if (Array.isArray(v)) return `[${v.map(canonical).join(",")}]`;
  if (v && typeof v === "object") {
    return `{${Object.keys(v).sort().map((k) => `${JSON.stringify(k)}:${canonical(v[k])}`).join(",")}}`;
  }
  return JSON.stringify(v);
}

export function summarize(t) {
  return {
    slug: t.slug, name: t.name, brand: t.brand,
    primary: t.category?.primary, secondary: t.category?.secondary,
    style: t.style, qualityScore: t.metrics?.qualityScore,
    preview: t.preview, download: t.download,
  };
}
