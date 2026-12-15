// Browser checks against a running copy of the site: BASE_URL=http://127.0.0.1:8080 npm run smoke
import { createRequire } from 'node:module';
import fs from 'node:fs';
import puppeteer from 'puppeteer-core';
import { loadElections, readJson, readYaml } from '../scripts/lib.mjs';

const BASE = process.env.BASE_URL ?? 'http://127.0.0.1:8080';
const CHROME = process.env.CHROME_PATH ?? ['/opt/google/chrome/chrome', '/usr/bin/google-chrome'].find((p) => fs.existsSync(p));
const axe = fs.readFileSync(createRequire(import.meta.url).resolve('axe-core/axe.min.js'), 'utf8');
const problems = [];
const check = (ok, msg) => ok || problems.push(msg);
const plain = (s) => s.replace(/[⁨⁩]/g, '');

// Server: redirects, 404 and headers
const head = async (p) => fetch(BASE + p, { redirect: 'manual' });
for (const [from, to, code] of [['/', '/au', 302], ['/nsw', '/au/nsw', 301], ['/vic', '/au/vic', 301], ['/au/', '/au', 301]]) {
  const r = await head(from);
  check(r.status === code && r.headers.get('location') === to, `${from}: ${r.status} ${r.headers.get('location')}`);
}
check((await head('/au/nope')).status === 404, '/au/nope is not a 404');
for (const p of ['/au', '/au/nsw', '/api/v1/manifest.json']) {
  const r = await head(p);
  check(r.status === 200 && r.headers.get('content-security-policy') && r.headers.get('x-content-type-options')
    && /max-age=\d{7,}/.test(r.headers.get('strict-transport-security') ?? ''), `${p}: status or security headers`);
}

const browser = await puppeteer.launch({ executablePath: CHROME, args: ['--no-sandbox'] });
const page = await browser.newPage();
page.on('console', (m) => m.type() === 'error' && !m.text().includes('404') && problems.push(`console ${page.url()}: ${m.text().slice(0, 300)}`));
page.on('pageerror', (e) => problems.push(`page error ${page.url()}: ${String(e).slice(0, 300)}`));
const text = async () => plain(await page.evaluate(() => document.body.innerText));
const state = () => page.evaluate(() => ({ lang: document.documentElement.lang, dir: document.documentElement.dir, over: document.documentElement.scrollWidth - innerWidth }));

// Every page: statements, layout and accessibility, on desktop and phone
const ui = readJson('lang/en/ui.json');
const paths = ['/au', ...loadElections().map((e) => `/au/${e.id}`), '/au/nope'];
for (const width of [1280, 375]) {
  await page.setViewport({ width, height: 900 });
  for (const p of paths) {
    await page.goto(BASE + p, { waitUntil: 'networkidle0' });
    const t = await text();
    for (const k of ['aiNotice', 'digital', 'purpose']) check(t.includes(ui[k]), `${p}: ${k} not shown`);
    check(t.includes(readYaml('config/site.yaml').authorisation), `${p}: authorisation not shown`);
    check((await state()).over <= 0, `${p}: scrolls sideways at ${width}px`);
    if (width !== 1280) continue;
    await page.evaluate((src) => { (0, eval)(src); }, axe).catch(() => {});
    if (!(await page.evaluate(() => !!window.axe))) await (await page.createCDPSession()).send('Runtime.evaluate', { expression: axe });
    const { violations } = await page.evaluate(() => window.axe.run(document, { runOnly: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'] }));
    for (const v of violations) problems.push(`${p}: a11y ${v.id} (${v.impact}) x${v.nodes.length}: ${v.nodes[0].html.slice(0, 160)}`);
  }
}

// Every language on every translated election, including right-to-left
await page.setViewport({ width: 1280, height: 900 });
for (const e of loadElections()) {
  for (const l of readJson('config/languages.json')) {
    const file = `lang/${l.code}/${e.id}.json`;
    if (l.code === 'en' || !fs.existsSync(new URL(`../${file}`, import.meta.url))) continue;
    if (!page.url().includes(`/au/${e.id}`)) await page.goto(`${BASE}/au/${e.id}`, { waitUntil: 'networkidle0' });
    const own = readJson(`lang/${l.code}/ui.json`);
    const served = await (await fetch(`${BASE}/api/v1/${file}`)).json();
    await page.select('#lang', l.code);
    await page.waitForFunction((x) => document.documentElement.lang === x, { timeout: 10000 }, l.bcp47).catch(() => problems.push(`${l.code}: did not load`));
    const t = await text();
    const missing = [own.aiNotice, own.digital, own.purpose, own.trNote, ...Object.values(served.bullets)].filter((s) => !t.includes(s));
    check(!missing.length, `${l.code} ${e.id}: ${missing.length} strings not shown, e.g. ${missing[0]}`);
    const s = await state();
    check(s.dir === (l.rtl ? 'rtl' : 'ltr') && s.over <= 0, `${l.code}: direction ${s.dir}, overflow ${s.over}`);
  }
}

// A shared link opens in its language at its bullet
await page.goto('about:blank');
await page.goto(`${BASE}/au/nsw#lang-ar&nsw.housing.on.1`, { waitUntil: 'networkidle0' });
await page.waitForFunction(() => document.documentElement.lang === 'ar' && Math.abs(document.getElementById('nsw.housing.on.1').getBoundingClientRect().top) < 50, { timeout: 5000 })
  .catch(() => problems.push('shared link did not open at its bullet in Arabic'));

await browser.close();
if (problems.length) {
  console.error([...new Set(problems)].join('\n'));
  process.exit(1);
}
console.log(`smoke: OK (${paths.length} pages)`);
