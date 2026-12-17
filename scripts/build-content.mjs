// Turns config/, data/ and lang/ into what the app bundles (app/src/generated) and what the site serves (/api/v1).
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { ROOT, dataFile, exists, freshTranslations, loadElections, readJson, readYaml, write } from './lib.mjs';

const GEN = 'app/src/generated';
const PUB = 'app/public';
for (const d of [GEN, PUB]) fs.rmSync(path.join(ROOT, d), { recursive: true, force: true });

const site = readYaml('config/site.yaml');
const languages = readJson('config/languages.json');
const allSources = readJson('data/sources.json');
const elections = loadElections();
const files = {};
const publish = (p, obj) => {
  const body = JSON.stringify(obj);
  write(`${PUB}/api/v1/${p}`, body);
  files[p] = { sha256: crypto.createHash('sha256').update(body).digest('hex'), bytes: Buffer.byteLength(body) };
};

const bundled = {};
const translated = {}; // election -> languages with a translation file
const list = elections.map((e) => {
  const providers = {};
  for (const provider of Object.keys(site.providers)) {
    if (!exists(dataFile(provider, e.id))) continue;
    const d = readJson(dataFile(provider, e.id));
    // Reference numbers follow first appearance on the page.
    const order = [...new Set([
      ...d.date_sources, ...Object.values(d.context_sources).flat(),
      ...e.parties.flatMap((p) => d.party_sources[p] ?? []), ...d.bullets.flatMap((b) => b.source_ids),
    ])];
    const content = { ...d, sources: order.map((id) => ({ id, ...allSources[id] })) };
    publish(`au/${e.id}/${provider}.json`, content);
    providers[provider] = { updated_at: d.updated_at, model: d.model };
    if (provider === site.default_provider) bundled[e.id] = { content, strings: readJson(`lang/en/${e.id}.json`).strings };
  }
  return {
    id: e.id, name: e.name, title: e.title, election_date: e.election_date, polls_open: e.polls_open,
    term_start: e.term_start ?? null, date_basis: e.date_basis, date_note: e.date_note, date_source: e.date_source,
    commission: e.commission, parties: e.parties ?? [], topics: e.topics ?? [], providers,
  };
});

for (const { code } of languages) {
  if (code === 'en') continue;
  publish(`lang/${code}/ui.json`, readJson(`lang/${code}/ui.json`));
  for (const [id, { content, strings }] of Object.entries(bundled)) {
    const f = `lang/${code}/${id}.json`;
    if (!exists(f)) continue;
    const t = readJson(f);
    (translated[id] ??= []).push(code);
    publish(f, {
      strings: freshTranslations(t.strings, strings),
      bullets: freshTranslations(t.bullets, Object.fromEntries(content.bullets.map((b) => [b.id, b.text]))),
    });
  }
}

write(`${GEN}/site.json`, site);
write(`${GEN}/languages.json`, languages);
write(`${GEN}/ui.en.json`, readJson('lang/en/ui.json'));
write(`${GEN}/elections.json`, list);
write(`${GEN}/content.json`, bundled);
write(`${GEN}/translated.json`, translated);

const updated = Object.values(bundled).map((b) => b.content.updated_at).sort().at(-1) ?? null;
write(`${PUB}/api/v1/manifest.json`, { version: 1, updated_at: updated, elections: list, files });

// Pages without a published comparison are noindex, so they stay out of the sitemap.
const urls = [['/', updated], ['/au', updated], ...list.filter((e) => bundled[e.id]).map((e) => [`/au/${e.id}`, bundled[e.id].content.updated_at])];
write(`${PUB}/sitemap.xml`, `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${urls
  .map(([u, d]) => `  <url><loc>${site.site_url}${u}</loc><lastmod>${d}</lastmod></url>`).join('\n')}\n</urlset>\n`);
write(`${PUB}/robots.txt`, `User-agent: *\nAllow: /\nSitemap: ${site.site_url}/sitemap.xml\n`);
console.log(`content: ${Object.keys(bundled).length} published election(s), ${Object.keys(files).length} API files`);
