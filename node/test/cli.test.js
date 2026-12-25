// node --test: catalog search/list/validate + CLI smoke, zero dependencies.
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdtempSync, mkdirSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";
import { defaultRoot, listTemplates, loadCatalog, searchTemplates,
         validateTemplates } from "../lib/catalog.js";

const root = defaultRoot();
const catalog = loadCatalog(root);
const cli = join(dirname(fileURLToPath(import.meta.url)), "..", "cli.js");

test("catalog loads and count matches", () => {
  assert.equal(catalog.count, catalog.templates.length);
  assert.ok(catalog.count > 0);
});

test("search finds by name and by synonym", () => {
  const byName = searchTemplates(catalog, "餐厅");
  assert.ok(byName.length > 0);
  assert.ok(byName.some((t) => t.slug.startsWith("restaurant")));
  // 同义词: 美食 -> 餐厅/餐饮/咖啡
  const bySynonym = searchTemplates(catalog, "美食");
  assert.ok(bySynonym.length > 0);
  assert.equal(searchTemplates(catalog, "zzz-no-such-template-zzz").length, 0);
});

test("list filters by primary and quality", () => {
  const all = listTemplates(catalog);
  assert.equal(all.length, catalog.count);
  const primary = catalog.templates[0].category.primary;
  const filtered = listTemplates(catalog, { primary });
  assert.ok(filtered.length > 0 && filtered.length < all.length);
  assert.ok(filtered.every((t) => t.category.primary === primary));
  const top = listTemplates(catalog, { minQuality: 999 });
  assert.equal(top.length, 0);
});

test("validate passes on the real repo", () => {
  const r = validateTemplates(root);
  assert.deepEqual(r.fails, []);
  assert.equal(r.ok, true);
  assert.equal(r.count, catalog.count);
});

test("validate reports a broken fixture instead of passing it", () => {
  const tmp = mkdtempSync(join(tmpdir(), "wt-node-test-"));
  mkdirSync(join(tmp, "templates", "broken-one"), { recursive: true });
  writeFileSync(join(tmp, "templates", "index.html"),
    "fPrimary fSecondary fStyle tpl-favs compare SYN preview.html?slug=");
  writeFileSync(join(tmp, "templates", "broken-one", "index.html"),
    "<html><head><title>x</title></head><body>bare</body></html>");
  writeFileSync(join(tmp, "templates", "catalog.json"), JSON.stringify({
    count: 1, taxonomy: { "测试": ["测试"] },
    templates: [{ slug: "broken-one", downloadSha256: "", downloadBytes: 0 }],
  }));
  const r = validateTemplates(tmp);
  assert.equal(r.ok, false);
  assert.ok(r.fails.some((f) => f.slug === "broken-one"
    && f.bad.includes("template.json exists")));
});

test("CLI search --json and validate exit codes", () => {
  const out = execFileSync(process.execPath,
    [cli, "search", "博客", "--json", "--limit", "3"], { encoding: "utf8" });
  const rows = JSON.parse(out);
  assert.ok(rows.length > 0 && rows.length <= 3);
  assert.ok(rows[0].slug && rows[0].name);
  const v = execFileSync(process.execPath, [cli, "validate"], { encoding: "utf8" });
  assert.match(v, /fails=0/);
});
