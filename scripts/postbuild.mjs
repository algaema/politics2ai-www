// After `expo export`: tidy the output, check every page, and write the CSP with hashes of the inline scripts.
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { ROOT, loadElections, readJson, readYaml } from './lib.mjs';

const DIST = path.join(ROOT, 'app/dist');
const file = (f) => path.join(DIST, f);
// Expo does not run generateMetadata for +not-found, so its title is added here.
const notFound = fs.readFileSync(file('+not-found.html'), 'utf8');
fs.writeFileSync(file('404.html'), notFound.replace('</head>', '<title>Page not found</title><meta name="robots" content="noindex"/></head>'));
fs.rmSync(file('+not-found.html'));
for (const f of ['index.html', '_sitemap.html', 'au/[election].html']) fs.rmSync(file(f), { force: true }); // nginx redirects /

const pages = fs.readdirSync(DIST, { recursive: true }).filter((f) => f.endsWith('.html'));
const hubPage = ['au.html', 'au/index.html'].find((f) => pages.includes(f));
const ui = readJson('lang/en/ui.json');
const errors = [];
const text = (f) => fs.readFileSync(file(f), 'utf8');
for (const f of [hubPage, ...loadElections().map((e) => `au/${e.id}.html`), '404.html']) {
  if (!f || !pages.includes(f)) { errors.push(`missing page ${f ?? '/au'}`); continue; }
  const html = text(f);
  for (const k of ['aiNotice', 'sourceGap', 'digital', 'purpose']) if (!html.includes(ui[k])) errors.push(`${f}: ${k} is not in the static HTML`);
  if (!html.includes(readYaml('config/site.yaml').authorisation)) errors.push(`${f}: the authorisation is not in the static HTML`);
  if ((html.match(/<title[ >]/g) ?? []).length !== 1) errors.push(`${f}: needs exactly one <title>`);
  if (f !== '404.html' && !html.includes('property="og:title"')) errors.push(`${f}: no Open Graph title`);
}
if (errors.length) {
  console.error(errors.join('\n'));
  process.exit(1);
}

const hashes = new Set();
for (const f of pages) {
  for (const [, attrs, body] of text(f).matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/g)) {
    if (!/\bsrc=/.test(attrs) && body) hashes.add(`'sha256-${crypto.createHash('sha256').update(body).digest('base64')}'`);
  }
}
// react-native-web needs inline styles; scripts are limited to our own files and the hashed inline ones.
const csp = [
  "default-src 'none'", `script-src 'self' ${[...hashes].sort().join(' ')}`.trim(), "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data:", "font-src 'self'", "connect-src 'self'", "manifest-src 'self'", "base-uri 'none'", "form-action 'none'", "frame-ancestors 'none'",
].join('; ');
fs.writeFileSync(path.join(ROOT, 'nginx/csp.generated.conf'), `add_header Content-Security-Policy "${csp}" always;\n`);
console.log(`postbuild: ${pages.length} pages, ${hashes.size} inline script hash(es)`);
