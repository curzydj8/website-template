#!/usr/bin/env node
// Build script: validate first (fail fast), then delegate the Pages static
// build to scripts/build_pages.py so there is exactly one generator.
// Usage: node build.mjs [--out dist] [--base-url https://...] [--skip-validate]
import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { join } from "node:path";
import { defaultRoot, validateTemplates } from "./lib/catalog.js";

const args = process.argv.slice(2);
const root = defaultRoot();
const passthrough = [];
for (let i = 0; i < args.length; i++) {
  if (args[i] === "--skip-validate") continue;
  passthrough.push(args[i]);
  if (args[i] === "--out" || args[i] === "--base-url") passthrough.push(args[++i]);
}

if (!args.includes("--skip-validate")) {
  const r = validateTemplates(root);
  console.log(`validate: templates=${r.count} primary=${r.primary} fails=${r.fails.length}`);
  if (!r.ok) {
    for (const f of r.fails) console.error("FAIL", f.slug, f.bad.join(", "));
    console.error("build aborted: fix validation failures first");
    process.exit(1);
  }
}

const script = join(root, "scripts", "build_pages.py");
if (!existsSync(script)) {
  console.error(`build script not found: ${script}`);
  process.exit(1);
}
const python = process.env.PYTHON || "python3";
const run = spawnSync(python, [script, ...passthrough], { cwd: root, stdio: "inherit" });
if (run.error) {
  console.error(`cannot run ${python}: ${run.error.message} (set PYTHON=... to override)`);
  process.exit(1);
}
process.exit(run.status ?? 1);
