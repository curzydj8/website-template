#!/usr/bin/env node
// Zero-dependency Node CLI mirroring the Python tools:
//   search <query>   同义词扩展搜索模板库(同 templates/index.html)
//   list             列出模板(可按分类/风格/质量过滤)
//   validate         校验全部模板(镜像 scripts/validate_templates.py 核心项)
// Options: --root <dir> --primary <x> --secondary <x> --style <x>
//          --min-quality <n> --limit <n> --json
import { defaultRoot, listTemplates, loadCatalog, searchTemplates,
         summarize, validateTemplates } from "./lib/catalog.js";

const HELP = `wt-templates — website-template 模板库 CLI(零依赖)

用法:
  node cli.js search <关键词...> [--primary 分类] [--style 风格] [--limit n] [--json]
  node cli.js list [--primary 分类] [--secondary 子类] [--style 风格] [--min-quality n] [--json]
  node cli.js validate [--json]
  node cli.js help

通用: --root <仓库目录>(默认 node/ 的上级, 或环境变量 WT_ROOT)`;

function parseArgs(argv) {
  const opts = { _: [] };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === "--json") opts.json = true;
    else if (a.startsWith("--")) {
      const key = a.slice(2).replace(/-([a-z])/g, (_, c) => c.toUpperCase());
      opts[key] = argv[++i];
    } else opts._.push(a);
  }
  return opts;
}

function filtersFrom(opts) {
  return {
    primary: opts.primary, secondary: opts.secondary, style: opts.style,
    minQuality: opts.minQuality != null ? Number(opts.minQuality) : undefined,
  };
}

function printRows(rows, opts) {
  const limit = opts.limit != null ? Number(opts.limit) : rows.length;
  const shown = rows.slice(0, limit);
  if (opts.json) {
    console.log(JSON.stringify(shown.map(summarize), null, 2));
    return;
  }
  for (const t of shown) {
    console.log(`${t.slug}\t${t.name}\t${t.category?.primary}/${t.category?.secondary}\t${t.style}\t质量${t.metrics?.qualityScore}`);
  }
  console.log(`共 ${rows.length} 个${shown.length < rows.length ? `, 显示前 ${shown.length} 个` : ""}`);
}

function main(argv) {
  const [cmd, ...rest] = argv;
  const opts = parseArgs(rest);
  const root = opts.root || defaultRoot();
  if (!cmd || cmd === "help" || cmd === "--help" || cmd === "-h") {
    console.log(HELP);
    return 0;
  }
  if (cmd === "validate") {
    const r = validateTemplates(root);
    if (opts.json) console.log(JSON.stringify(r, null, 2));
    else {
      console.log(`templates=${r.count} primary=${r.primary} fails=${r.fails.length}`);
      for (const f of r.fails) console.log("FAIL", f.slug, f.bad.join(", "));
    }
    return r.ok ? 0 : 1;
  }
  const catalog = loadCatalog(root);
  if (cmd === "list") {
    printRows(listTemplates(catalog, filtersFrom(opts)), opts);
    return 0;
  }
  if (cmd === "search") {
    const query = opts._.join(" ");
    if (!query) { console.error("search 需要关键词\n\n" + HELP); return 2; }
    printRows(searchTemplates(catalog, query, filtersFrom(opts)), opts);
    return 0;
  }
  console.error(`未知命令: ${cmd}\n\n${HELP}`);
  return 2;
}

try {
  process.exit(main(process.argv.slice(2)));
} catch (e) {
  console.error("error:", e.message);
  process.exit(1);
}
