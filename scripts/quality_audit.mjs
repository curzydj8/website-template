#!/usr/bin/env node
// Batch2 quality audit: breakpoint matrix + axe-core + Lighthouse reps.
//
//   node scripts/quality_audit.mjs [--limit N] [--skip-axe] [--skip-lighthouse]
//
// Phase A: every template x widths [390,640,641,820,1024,1025,1280]
//          (82 x 7 = 574 combos) over file:// in headless Chromium (CDP,
//          same launch style as scripts/browser_zip_check.mjs).
//          Per combo: horizontal overflow (scrollWidth > clientWidth + 1),
//          navigation visibility (visible nav/aside links or menu button),
//          console errors / uncaught exceptions during load.
// Phase B: axe-core on every template at desktop width 1280.
// Phase C: Lighthouse (performance/accessibility/seo/best-practices) on one
//          representative per primary category (12), served over a local
//          static HTTP server (Lighthouse does not audit file:// well).
//
// Tools are NOT vendored into the repo. axe-core / lighthouse are resolved
// from $QA_TOOLS/node_modules, ./node_modules, or /tmp/qa-tools/node_modules
// (e.g. `mkdir -p /tmp/qa-tools && cd /tmp/qa-tools && npm i axe-core lighthouse`).
// If a tool is missing the phase is reported as untested with the reason;
// scores are never fabricated. Chromium: $CHROME_BIN, Playwright cache,
// workspace .playwright-browsers, or /opt/meta-chromium/chrome.
//
// Outputs: templates/quality.json (raw data) + templates/QUALITY.md (report).
// Quality is reported in three dimensions: rule score (catalog static
// qualityScore, as-is), measured score (this audit), business score
// (no business/conversion data exists -> untested).
import { spawn } from 'node:child_process';
import { existsSync, readFileSync, readdirSync, writeFileSync, mkdtempSync } from 'node:fs';
import { createServer } from 'node:http';
import { tmpdir, homedir } from 'node:os';
import { dirname, join, extname } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ROOT = dirname(dirname(fileURLToPath(import.meta.url)));
const TPL = join(ROOT, 'templates');
const WIDTHS = [390, 640, 641, 820, 1024, 1025, 1280];
const args = process.argv.slice(2);
const limit = args.includes('--limit') ? Number(args[args.indexOf('--limit') + 1]) : Infinity;
const skipAxe = args.includes('--skip-axe');
const skipLh = args.includes('--skip-lighthouse');

const catalog = JSON.parse(readFileSync(join(TPL, 'catalog.json'), 'utf8'));
const templates = catalog.templates.slice(0, limit);

// ---------- tool discovery ----------
function findChrome() {
  const cands = [];
  if (process.env.CHROME_BIN) cands.push(process.env.CHROME_BIN);
  for (const base of [join(homedir(), '.cache/ms-playwright'),
                      join(ROOT, '..', '.playwright-browsers')]) {
    try {
      for (const d of readdirSync(base).sort().reverse()) {
        cands.push(join(base, d, 'chrome-linux64', 'chrome'));
        cands.push(join(base, d, 'chrome-headless-shell-linux64', 'chrome-headless-shell'));
      }
    } catch { /* absent */ }
  }
  cands.push('/opt/meta-chromium/chrome', '/usr/bin/chromium', '/usr/bin/google-chrome');
  return cands.find(p => existsSync(p)) || null;
}
function findTools() {
  const bases = [process.env.QA_TOOLS, ROOT, '/tmp/qa-tools'].filter(Boolean);
  for (const b of bases) {
    const nm = join(b, 'node_modules');
    if (existsSync(join(nm, 'axe-core', 'axe.min.js')) || existsSync(join(nm, 'lighthouse'))) return nm;
  }
  return null;
}
const chromeBin = findChrome();
const toolsNm = findTools();
const axePath = toolsNm && existsSync(join(toolsNm, 'axe-core', 'axe.min.js'))
  ? join(toolsNm, 'axe-core', 'axe.min.js') : null;
const axeVersion = axePath
  ? JSON.parse(readFileSync(join(toolsNm, 'axe-core', 'package.json'), 'utf8')).version : null;
const lhDir = toolsNm && existsSync(join(toolsNm, 'lighthouse', 'core', 'index.js'))
  ? join(toolsNm, 'lighthouse') : null;
const lhVersion = lhDir
  ? JSON.parse(readFileSync(join(lhDir, 'package.json'), 'utf8')).version : null;

const startedAt = new Date().toISOString();
const result = {
  generatedAt: startedAt,
  environment: { node: process.version, chrome: chromeBin, axeCore: axeVersion, lighthouse: lhVersion },
  widths: WIDTHS,
  templateCount: templates.length,
  breakpoints: { combos: [], summary: null },
  axe: { status: 'untested', reason: null, perTemplate: [] },
  lighthouse: { status: 'untested', reason: null, representatives: [] },
  scores: [],
};
if (!chromeBin) {
  result.breakpoints.summary = { status: 'untested', reason: 'no Chromium binary found' };
  finish();
  process.exit(1);
}

// ---------- CDP session (mirrors browser_zip_check.mjs) ----------
const profile = mkdtempSync(join(tmpdir(), 'qa-audit-'));
const chrome = spawn(chromeBin, [
  '--headless', '--disable-gpu', '--no-sandbox', '--no-first-run',
  '--remote-debugging-port=0', `--user-data-dir=${profile}`, 'about:blank',
], { stdio: ['ignore', 'pipe', 'pipe'] });
let chromeVersion = '';
try {
  const port = await (async () => {
    for (let i = 0; i < 100; i++) {
      try { return readFileSync(join(profile, 'DevToolsActivePort'), 'utf8').split('\n')[0].trim(); }
      catch { await new Promise(r => setTimeout(r, 100)); }
    }
    throw new Error('chromium did not start');
  })();
  const version = await (await fetch(`http://127.0.0.1:${port}/json/version`)).json();
  chromeVersion = version.Browser || '';
  result.environment.chromeVersion = chromeVersion;
  var ws = new WebSocket(version.webSocketDebuggerUrl);
} catch (e) {
  result.breakpoints.summary = { status: 'untested', reason: String(e.message || e) };
  finish(); chrome.kill(); process.exit(1);
}
await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
let nextId = 1;
const pending = new Map(), listeners = [];
ws.onmessage = (ev) => {
  const msg = JSON.parse(ev.data);
  if (msg.id && pending.has(msg.id)) {
    const { res, rej } = pending.get(msg.id); pending.delete(msg.id);
    msg.error ? rej(new Error(JSON.stringify(msg.error))) : res(msg.result);
  } else for (const fn of listeners) fn(msg);
};
const send = (method, params = {}, sessionId) => new Promise((res, rej) => {
  const id = nextId++;
  pending.set(id, { res, rej });
  ws.send(JSON.stringify({ id, method, params, ...(sessionId ? { sessionId } : {}) }));
});
const { targetId } = await send('Target.createTarget', { url: 'about:blank' });
const { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true });
await send('Page.enable', {}, sessionId);
await send('Runtime.enable', {}, sessionId);
await send('Log.enable', {}, sessionId);

let errors = [];
listeners.push((msg) => {
  if (msg.sessionId !== sessionId) return;
  if (msg.method === 'Runtime.exceptionThrown') {
    errors.push('exception: ' + (msg.params.exceptionDetails?.exception?.description
      || msg.params.exceptionDetails?.text || '').split('\n')[0]);
  } else if (msg.method === 'Runtime.consoleAPICalled' && msg.params.type === 'error') {
    errors.push('console: ' + msg.params.args.map(a => a.value ?? a.description ?? '').join(' '));
  } else if (msg.method === 'Log.entryAdded' && msg.params.entry.level === 'error') {
    errors.push('log: ' + msg.params.entry.text);
  }
});

async function navigate(url) {
  errors = [];
  const loaded = new Promise((res) => {
    const fn = (msg) => {
      if (msg.sessionId === sessionId && msg.method === 'Page.loadEventFired') {
        listeners.splice(listeners.indexOf(fn), 1); res(true);
      }
    };
    listeners.push(fn);
    setTimeout(() => { listeners.splice(listeners.indexOf(fn), 1); res(false); }, 10000);
  });
  await send('Page.navigate', { url }, sessionId);
  // loadEventFired is occasionally missed on same-URL file:// reloads;
  // document.readyState is the ground truth for "page finished loading".
  let ok = await Promise.race([loaded, new Promise(r => setTimeout(() => r(false), 300))]);
  for (let i = 0; !ok && i < 100; i++) {
    try {
      const st = await evaluate('({href: location.href, rs: document.readyState})');
      ok = st.href === url && st.rs === 'complete';
    } catch { /* mid-navigation */ }
    if (!ok) await new Promise(r => setTimeout(r, 100));
  }
  await new Promise(r => setTimeout(r, 100));
  return ok;
}
async function evaluate(expression, awaitPromise = false) {
  const { result: r, exceptionDetails } = await send('Runtime.evaluate',
    { expression, returnByValue: true, awaitPromise }, sessionId);
  if (exceptionDetails) throw new Error(exceptionDetails.exception?.description || exceptionDetails.text);
  return r.value;
}
const setWidth = (w) => send('Emulation.setDeviceMetricsOverride',
  { width: w, height: 900, deviceScaleFactor: 1, mobile: false }, sessionId);

// ---------- Phase A: breakpoint matrix ----------
const PROBE = `(() => {
  const de = document.documentElement;
  const vis = (el) => {
    const r = el.getBoundingClientRect(), s = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && s.display !== 'none'
      && s.visibility !== 'hidden' && r.right > 0 && r.left < innerWidth;
  };
  const navs = [...document.querySelectorAll('nav, aside')].filter(vis);
  const navLinks = navs.flatMap(n => [...n.querySelectorAll('a')]).filter(vis).length;
  const menuBtns = [...document.querySelectorAll('button, [role="button"]')]
    .filter(el => vis(el) && /菜单|menu|☰|≡/i.test(
      (el.textContent || '') + ' ' + (el.getAttribute('aria-label') || '') + ' ' + el.className));
  const overflow = de.scrollWidth > de.clientWidth + 1
    || document.body.scrollWidth > de.clientWidth + 1;
  let offender = null;
  if (overflow) {
    let worst = null;
    for (const el of document.querySelectorAll('body *')) {
      const r = el.getBoundingClientRect();
      if (r.width > 0 && r.right > de.clientWidth + 1 && (!worst || r.right > worst.right)) {
        worst = { tag: el.tagName.toLowerCase(),
          cls: String(el.className || '').slice(0, 60), right: Math.round(r.right) };
      }
    }
    offender = worst;
  }
  return { innerWidth, clientWidth: de.clientWidth, scrollWidth: de.scrollWidth,
    bodyScrollWidth: document.body.scrollWidth, overflow,
    navContainers: navs.length, navLinks, menuButtons: menuBtns.length,
    navOk: navLinks > 0 || menuBtns.length > 0, offender };
})()`;

console.log(`phase A: ${templates.length} templates x ${WIDTHS.length} widths`);
for (const t of templates) {
  const url = pathToFileURL(join(TPL, t.slug, 'index.html')).href;
  for (const w of WIDTHS) {
    await setWidth(w);
    const loaded = await navigate(url);
    let probe = null, probeError = null;
    try { probe = await evaluate(PROBE); } catch (e) { probeError = String(e.message || e); }
    const combo = { slug: t.slug, width: w, loaded, ...probe,
      consoleErrors: [...errors], probeError };
    combo.pass = loaded && !probeError && probe && !probe.overflow
      && probe.navOk && combo.consoleErrors.length === 0;
    result.breakpoints.combos.push(combo);
  }
  const mine = result.breakpoints.combos.filter(c => c.slug === t.slug);
  console.log(`  ${t.slug}: ${mine.filter(c => c.pass).length}/${WIDTHS.length} pass`);
}
{
  const combos = result.breakpoints.combos;
  const failed = combos.filter(c => !c.pass);
  result.breakpoints.summary = {
    total: combos.length, pass: combos.length - failed.length, fail: failed.length,
    overflowFails: failed.filter(c => c.overflow).length,
    navFails: failed.filter(c => c.probeError || !c.navOk).length,
    consoleErrorFails: failed.filter(c => c.consoleErrors.length).length,
    loadFails: failed.filter(c => !c.loaded).length,
  };
}

// ---------- Phase B: axe-core (desktop 1280) ----------
if (skipAxe) {
  result.axe.reason = 'skipped via --skip-axe';
} else if (!axePath) {
  result.axe.reason = 'axe-core not found (install into /tmp/qa-tools or set QA_TOOLS); '
    + 'no substitute score fabricated';
} else {
  console.log(`phase B: axe-core ${axeVersion} x ${templates.length}`);
  await setWidth(1280);
  const { identifier } = await send('Page.addScriptToEvaluateOnNewDocument',
    { source: readFileSync(axePath, 'utf8') }, sessionId);
  result.axe.status = 'tested';
  for (const t of templates) {
    await navigate(pathToFileURL(join(TPL, t.slug, 'index.html')).href);
    try {
      const r = await evaluate(`axe.run(document, { resultTypes: ['violations', 'incomplete'] })
        .then(r => ({
          violations: r.violations.map(v => ({ id: v.id, impact: v.impact,
            nodes: v.nodes.length, help: v.help })),
          incomplete: r.incomplete.map(v => ({ id: v.id, impact: v.impact, nodes: v.nodes.length })),
          passes: r.passes ? r.passes.length : null,
        }))`, true);
      result.axe.perTemplate.push({ slug: t.slug, ...r });
      const byImpact = {};
      for (const v of r.violations) byImpact[v.impact] = (byImpact[v.impact] || 0) + v.nodes;
      console.log(`  ${t.slug}: violations=${r.violations.length} rules, nodes by impact ${JSON.stringify(byImpact)}`);
    } catch (e) {
      result.axe.perTemplate.push({ slug: t.slug, error: String(e.message || e) });
      console.log(`  ${t.slug}: axe ERROR ${e.message || e}`);
    }
  }
  await send('Page.removeScriptToEvaluateOnNewDocument', { identifier }, sessionId);
}
ws.close(); chrome.kill();

// ---------- Phase C: Lighthouse, one rep per primary category ----------
const reps = [];
{
  const seen = new Set();
  for (const t of catalog.templates) {
    const cat = t.category.primary;
    if (!seen.has(cat)) { seen.add(cat); reps.push({ category: cat, slug: t.slug }); }
  }
}
if (skipLh) {
  result.lighthouse.reason = 'skipped via --skip-lighthouse';
} else if (!lhDir) {
  result.lighthouse.reason = 'lighthouse not found (install into /tmp/qa-tools or set QA_TOOLS)';
} else {
  console.log(`phase C: lighthouse ${lhVersion} x ${reps.length} representatives`);
  const MIME = { '.html': 'text/html; charset=utf-8', '.json': 'application/json',
    '.png': 'image/png', '.svg': 'image/svg+xml', '.css': 'text/css', '.js': 'text/javascript' };
  const server = createServer((req, res) => {
    const path = join(TPL, decodeURIComponent(new URL(req.url, 'http://x').pathname));
    if (!path.startsWith(TPL) || !existsSync(path)) { res.writeHead(404); return res.end(); }
    res.writeHead(200, { 'content-type': MIME[extname(path)] || 'application/octet-stream' });
    res.end(readFileSync(path));
  });
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const base = `http://127.0.0.1:${server.address().port}`;
  try {
    const lighthouse = (await import(pathToFileURL(join(lhDir, 'core', 'index.js')).href)).default;
    const { launch } = await import(
      pathToFileURL(join(toolsNm, 'chrome-launcher', 'dist', 'chrome-launcher.js')).href);
    const lhChrome = await launch({ chromePath: chromeBin,
      chromeFlags: ['--headless', '--no-sandbox', '--disable-gpu'] });
    result.lighthouse.status = 'tested';
    result.lighthouse.settings = 'Lighthouse default (mobile emulation, simulated throttling), '
      + 'categories performance/accessibility/seo/best-practices, local static HTTP server';
    for (const rep of reps) {
      const url = `${base}/${rep.slug}/index.html`;
      try {
        const { lhr } = await lighthouse(url, { port: lhChrome.port, logLevel: 'error',
          onlyCategories: ['performance', 'accessibility', 'seo', 'best-practices'] });
        const scores = {};
        for (const [k, c] of Object.entries(lhr.categories)) {
          scores[k] = c.score == null ? null : Math.round(c.score * 100);
        }
        result.lighthouse.representatives.push({ ...rep, url, scores,
          runtimeError: lhr.runtimeError?.message || null });
        console.log(`  ${rep.category} ${rep.slug}: ${JSON.stringify(scores)}`);
      } catch (e) {
        result.lighthouse.representatives.push({ ...rep, url, error: String(e.message || e) });
        console.log(`  ${rep.category} ${rep.slug}: lighthouse ERROR ${e.message || e}`);
      }
    }
    await lhChrome.kill();
  } catch (e) {
    result.lighthouse.status = 'untested';
    result.lighthouse.reason = String(e.message || e);
  } finally { server.close(); }
}

// ---------- three-dimension scores ----------
const AXE_WEIGHT = { critical: 15, serious: 8, moderate: 3, minor: 1 };
for (const t of templates) {
  const mine = result.breakpoints.combos.filter(c => c.slug === t.slug);
  const bpScore = mine.length ? Math.round(mine.filter(c => c.pass).length / mine.length * 100) : null;
  const axeRec = result.axe.perTemplate.find(a => a.slug === t.slug);
  let axeScore = null;
  if (axeRec && !axeRec.error) {
    axeScore = Math.max(0, 100 - axeRec.violations.reduce(
      (s, v) => s + (AXE_WEIGHT[v.impact] ?? 3), 0));
  }
  const measured = bpScore != null && axeScore != null
    ? Math.round(0.5 * bpScore + 0.5 * axeScore) : null;
  result.scores.push({
    slug: t.slug, category: t.category.primary,
    ruleScore: t.metrics?.qualityScore ?? null,       // catalog static score, as-is
    breakpointScore: bpScore, axeScore, measuredScore: measured,
    businessScore: null,                               // no business data: untested
  });
}
result.finishedAt = new Date().toISOString();
finish();

function finish() {
  writeFileSync(join(TPL, 'quality.json'), JSON.stringify(result, null, 1));
  writeFileSync(join(TPL, 'QUALITY.md'), renderReport(result));
  console.log('wrote templates/quality.json + templates/QUALITY.md');
}

function renderReport(r) {
  const L = [];
  const s = r.breakpoints.summary || {};
  L.push('# 模板质量实测报告（Batch2）', '');
  L.push(`- 生成时间：${r.generatedAt} ~ ${r.finishedAt || ''}`);
  L.push(`- 环境：node ${r.environment.node}；Chromium ${r.environment.chromeVersion || r.environment.chrome || '未找到'}；`
    + `axe-core ${r.environment.axeCore || '未安装'}；lighthouse ${r.environment.lighthouse || '未安装'}`);
  L.push(`- 范围：${r.templateCount} 模板 × ${r.widths.length} 视口宽度（${r.widths.join('/')}）`
    + ` = ${r.templateCount * r.widths.length} 组合；axe 全量（桌面 1280）；Lighthouse 12 大类各 1 代表`);
  L.push('- 复跑：`node scripts/quality_audit.mjs`（axe/lighthouse 需装到 /tmp/qa-tools 或 $QA_TOOLS，见脚本头注释）');
  L.push('- 原始数据：templates/quality.json', '');

  L.push('## 1. 断点实测（574 组合）', '');
  if (s.status === 'untested') {
    L.push(`未测：${s.reason}`, '');
  } else {
    L.push('判据（每组合 file:// 加载）：无横向溢出（scrollWidth ≤ clientWidth+1）、'
      + '导航可见（可见 nav/aside 内链接或菜单按钮）、无控制台错误/未捕获异常。三项全过才算通过。', '');
    L.push(`- 通过 ${s.pass}/${s.total}，失败 ${s.fail}`);
    L.push(`- 失败构成：横向溢出 ${s.overflowFails}，导航不可见 ${s.navFails}，`
      + `控制台错误 ${s.consoleErrorFails}，加载失败 ${s.loadFails}（一组合可多因）`, '');
    const failed = r.breakpoints.combos.filter(c => !c.pass);
    if (!failed.length) L.push('失败清单：无。', '');
    else {
      L.push('| 模板 | 宽度 | 溢出 scroll/client | 最宽元素 | 导航链接/菜单钮 | 控制台错误 |');
      L.push('|---|---|---|---|---|---|');
      for (const c of failed) {
        L.push(`| ${c.slug} | ${c.width} | ${c.overflow ? `${c.scrollWidth}/${c.clientWidth}` : '-'} `
          + `| ${c.offender ? `${c.offender.tag}.${c.offender.cls} right=${c.offender.right}` : '-'} `
          + `| ${c.navLinks ?? '-'}/${c.menuButtons ?? '-'} `
          + `| ${(c.consoleErrors || []).join('; ').slice(0, 120) || (c.probeError || '-')} |`);
      }
      L.push('');
    }
  }

  L.push('## 2. axe 无障碍（全量，桌面 1280）', '');
  if (r.axe.status !== 'tested') {
    L.push(`未测：${r.axe.reason}`, '');
  } else {
    const byImpact = { critical: 0, serious: 0, moderate: 0, minor: 0 };
    const nodesByImpact = { critical: 0, serious: 0, moderate: 0, minor: 0 };
    const byRule = new Map();
    let clean = 0;
    for (const a of r.axe.perTemplate) {
      if (a.error) continue;
      if (!a.violations.length) clean++;
      for (const v of a.violations) {
        byImpact[v.impact] = (byImpact[v.impact] || 0) + 1;
        nodesByImpact[v.impact] = (nodesByImpact[v.impact] || 0) + v.nodes;
        const rec = byRule.get(v.id) || { impact: v.impact, templates: 0, nodes: 0, help: v.help };
        rec.templates++; rec.nodes += v.nodes; byRule.set(v.id, rec);
      }
    }
    L.push(`- 零 violations 模板：${clean}/${r.axe.perTemplate.length}`);
    L.push(`- violations 规则实例按 impact：critical ${byImpact.critical}，serious ${byImpact.serious}，`
      + `moderate ${byImpact.moderate}，minor ${byImpact.minor}`);
    L.push(`- 受影响节点按 impact：critical ${nodesByImpact.critical}，serious ${nodesByImpact.serious}，`
      + `moderate ${nodesByImpact.moderate}，minor ${nodesByImpact.minor}`, '');
    L.push('| 规则 | impact | 涉及模板数 | 节点总数 | 说明 |');
    L.push('|---|---|---|---|---|');
    for (const [id, rec] of [...byRule.entries()].sort((a, b) => b[1].templates - a[1].templates)) {
      L.push(`| ${id} | ${rec.impact} | ${rec.templates} | ${rec.nodes} | ${rec.help} |`);
    }
    L.push('');
    const errs = r.axe.perTemplate.filter(a => a.error);
    if (errs.length) L.push(`axe 执行失败（未测）：${errs.map(a => `${a.slug}（${a.error}）`).join('；')}`, '');
  }

  L.push('## 3. Lighthouse（12 大类代表）', '');
  if (r.lighthouse.status !== 'tested') {
    L.push(`未测：${r.lighthouse.reason}`, '');
  } else {
    L.push(`设置：${r.lighthouse.settings}`, '');
    L.push('| 大类 | 代表模板 | performance | accessibility | seo | best-practices |');
    L.push('|---|---|---|---|---|---|');
    for (const rep of r.lighthouse.representatives) {
      if (rep.error) { L.push(`| ${rep.category} | ${rep.slug} | 未测（${rep.error}） | | | |`); continue; }
      const sc = rep.scores;
      L.push(`| ${rep.category} | ${rep.slug} | ${sc.performance ?? '未测'} | ${sc.accessibility ?? '未测'} `
        + `| ${sc.seo ?? '未测'} | ${sc['best-practices'] ?? '未测'} |`);
    }
    L.push('');
  }

  L.push('## 4. 质量三维分（每模板）', '');
  L.push('- 规则分：catalog.json 现有 metrics.qualityScore（静态规则分，原样引用，本轮未重算、未改 catalog）。');
  L.push('- 实测分：本轮实测 = 0.5×断点分（7 组合通过率×100）+ 0.5×axe 分'
    + '（100 − Σ violations 规则权重 critical15/serious8/moderate3/minor1，下限 0）。'
    + 'Lighthouse 只测 12 代表，不计入每模板实测分。');
  L.push('- 业务分：无业务/转化数据，未测（不冒充）。', '');
  L.push('| 模板 | 大类 | 规则分 | 断点分 | axe 分 | 实测分 | 业务分 |');
  L.push('|---|---|---|---|---|---|---|');
  for (const sc of r.scores) {
    L.push(`| ${sc.slug} | ${sc.category} | ${sc.ruleScore ?? '未测'} | ${sc.breakpointScore ?? '未测'} `
      + `| ${sc.axeScore ?? '未测'} | ${sc.measuredScore ?? '未测'} | 未测 |`);
  }
  L.push('', '## 5. 未测项', '');
  const untested = [];
  if (r.axe.status !== 'tested') untested.push(`axe 全量：${r.axe.reason}`);
  if (r.lighthouse.status !== 'tested') untested.push(`Lighthouse：${r.lighthouse.reason}`);
  untested.push('业务分（全部模板）：无业务/转化数据，未测');
  untested.push('Lighthouse 非代表模板（其余 70 个）：本轮只测 12 大类代表，未测');
  untested.push('真实设备/真实浏览器矩阵（Safari/Firefox/真机触控）：本轮仅 headless Chromium，未测');
  for (const u of untested) L.push(`- ${u}`);
  L.push('');
  return L.join('\n');
}
