// Real-browser check of extracted template ZIPs via file:// (CDP).
// Usage: node browser_zip_check.mjs <chromium-binary> <jobs.json>
// jobs.json: [{slug, url}]  -> stdout: one JSON object per slug.
// Exercises: load + console errors, theme toggle, i18n toggle, card
// filter, contact form (local-demo success), register form (local-demo
// success), cookie consent, in-page anchor targets, escaping refs.
import { spawn } from 'node:child_process';
import { readFileSync, mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const [bin, jobsPath] = process.argv.slice(2);
const jobs = JSON.parse(readFileSync(jobsPath, 'utf8'));
const profile = mkdtempSync(join(tmpdir(), 'zipcheck-'));
const chrome = spawn(bin, [
  '--headless', '--disable-gpu', '--no-sandbox', '--no-first-run',
  '--remote-debugging-port=0', `--user-data-dir=${profile}`, 'about:blank',
], { stdio: ['ignore', 'pipe', 'pipe'] });

async function devtoolsPort() {
  for (let i = 0; i < 100; i++) {
    try {
      const txt = readFileSync(join(profile, 'DevToolsActivePort'), 'utf8');
      return txt.split('\n')[0].trim();
    } catch { await new Promise(r => setTimeout(r, 100)); }
  }
  throw new Error('chromium did not start');
}

const port = await devtoolsPort();
const version = await (await fetch(`http://127.0.0.1:${port}/json/version`)).json();
const ws = new WebSocket(version.webSocketDebuggerUrl);
await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });

let nextId = 1;
const pending = new Map();
const listeners = [];
ws.onmessage = (ev) => {
  const msg = JSON.parse(ev.data);
  if (msg.id && pending.has(msg.id)) {
    const { res, rej } = pending.get(msg.id);
    pending.delete(msg.id);
    msg.error ? rej(new Error(JSON.stringify(msg.error))) : res(msg.result);
  } else {
    for (const fn of listeners) fn(msg);
  }
};
function send(method, params = {}, sessionId) {
  const id = nextId++;
  return new Promise((res, rej) => {
    pending.set(id, { res, rej });
    ws.send(JSON.stringify({ id, method, params, ...(sessionId ? { sessionId } : {}) }));
  });
}

const { targetId } = await send('Target.createTarget', { url: 'about:blank' });
const { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true });
await send('Page.enable', {}, sessionId);
await send('Runtime.enable', {}, sessionId);
await send('Log.enable', {}, sessionId);

let errors = [];
listeners.push((msg) => {
  if (msg.sessionId !== sessionId) return;
  if (msg.method === 'Runtime.exceptionThrown') {
    errors.push('exception: ' + (msg.params.exceptionDetails?.text || ''));
  } else if (msg.method === 'Runtime.consoleAPICalled' && msg.params.type === 'error') {
    errors.push('console: ' + msg.params.args.map(a => a.value ?? a.description ?? '').join(' '));
  } else if (msg.method === 'Log.entryAdded' && msg.params.entry.level === 'error') {
    errors.push('log: ' + msg.params.entry.text);
  }
});

const INTERACT = `(() => {
  const out = {};
  out.title = document.title;
  out.h1 = !!document.querySelector('h1');
  const before = document.documentElement.classList.contains('dark');
  document.getElementById('themeBtn').click();
  out.themeToggle = document.documentElement.classList.contains('dark') !== before;
  document.getElementById('langBtn').click();
  out.langToggle = document.documentElement.lang === 'en';
  document.getElementById('langBtn').click();
  const fb = document.querySelectorAll('.filters button');
  if (fb.length > 1) {
    fb[1].click();
    out.filter = fb[1].classList.contains('on');
    fb[0].click();
  } else out.filter = 'n/a';
  const ck = document.getElementById('cookie');
  if (ck && ck.classList.contains('show')) {
    document.getElementById('cookieOk').click();
    out.cookie = !ck.classList.contains('show');
  } else out.cookie = 'n/a';
  const fm = document.querySelector('form:not(#roles-register)');
  fm.querySelector('[name=name]').value = '验收测试';
  fm.querySelector('[name=contact]').value = 'test@example.com';
  const intent = fm.querySelector('[name=intent]');
  if (intent && intent.tagName === 'SELECT' && intent.options.length > 1) intent.selectedIndex = 1;
  else if (intent) intent.value = '咨询';
  fm.querySelector('[name=consent]').checked = true;
  const urlBefore = location.href;
  fm.requestSubmit ? fm.requestSubmit() : fm.dispatchEvent(new Event('submit', {cancelable: true}));
  out.formDemo = fm.textContent.includes('已收到') && location.href === urlBefore;
  const rf = document.getElementById('roles-register');
  rf.querySelector('[name=r7user]').value = 'zipcheck01';
  rf.querySelector('[name=r7pass]').value = 'pass1234';
  rf.requestSubmit ? rf.requestSubmit() : rf.dispatchEvent(new Event('submit', {cancelable: true}));
  out.registerDemo = document.getElementById('r7msg').textContent.includes('演示注册成功')
    && location.href === urlBefore;
  out.badAnchors = [...document.querySelectorAll('a[href^="#"]')]
    .map(a => a.getAttribute('href'))
    .filter(h => h.length > 1 && !document.getElementById(h.slice(1)));
  out.escapingRefs = [...document.querySelectorAll('[src],[href]')]
    .map(e => e.getAttribute('src') || e.getAttribute('href'))
    .filter(u => u && (u.startsWith('../') || u.startsWith('/')));
  out.externalResources = [...document.querySelectorAll('script[src],link[href],img[src],iframe[src]')]
    .map(e => e.getAttribute('src') || e.getAttribute('href'))
    .filter(u => u && /^https?:/.test(u));
  out.localResources = [...document.querySelectorAll('script[src],link[href],img[src],iframe[src]')]
    .map(e => e.getAttribute('src') || e.getAttribute('href'))
    .filter(u => u && !/^(https?:|data:)/.test(u));
  return out;
})()`;

for (const job of jobs) {
  errors = [];
  const loaded = new Promise((res) => {
    const fn = (msg) => {
      if (msg.sessionId === sessionId && msg.method === 'Page.loadEventFired') {
        listeners.splice(listeners.indexOf(fn), 1); res();
      }
    };
    listeners.push(fn);
    setTimeout(res, 8000);
  });
  await send('Page.navigate', { url: job.url }, sessionId);
  await loaded;
  await new Promise(r => setTimeout(r, 120));
  let result;
  try {
    const { result: r, exceptionDetails } = await send('Runtime.evaluate',
      { expression: INTERACT, returnByValue: true }, sessionId);
    if (exceptionDetails) throw new Error(exceptionDetails.text);
    result = r.value;
  } catch (e) {
    result = { interactError: String(e.message || e) };
  }
  console.log(JSON.stringify({ slug: job.slug, errors, ...result }));
}

ws.close();
chrome.kill();
process.exit(0);
