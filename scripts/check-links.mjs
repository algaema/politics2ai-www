// Fails on sources that are gone (404, 410 or no such host). Many news sites refuse automated requests, so other answers are only listed.
import { loadElections, readJson } from './lib.mjs';

const urls = new Map(Object.entries(readJson('data/sources.json')).map(([id, s]) => [s.url, id]));
for (const e of loadElections()) urls.set(e.date_source, `${e.id} date_source`).set(e.commission.url, `${e.id} commission`);

const gone = [];
const unclear = [];
// A site can answer 404 for a moment (a CDN node, a deploy), so a link counts as gone only after three tries a few seconds apart.
const ATTEMPTS = 3;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function probe([url, id]) {
  try {
    let r;
    for (let n = 1; n <= ATTEMPTS; n++) {
      r = await fetch(url, { signal: AbortSignal.timeout(30000), headers: { 'user-agent': 'Mozilla/5.0 (compatible; link-check)' } });
      await r.body?.cancel();
      if (r.status !== 404 && r.status !== 410) break;
      if (n < ATTEMPTS) await sleep(5000);
    }
    if (r.status === 404 || r.status === 410) gone.push(`${r.status} ${id} ${url}`);
    else if (!r.ok) unclear.push(`${r.status} ${id} ${url}`);
  } catch (e) {
    const code = e.cause?.code ?? e.name;
    (code === 'ENOTFOUND' ? gone : unclear).push(`${code} ${id} ${url}`);
  }
}
const queue = [...urls];
await Promise.all(Array.from({ length: 8 }, async () => { while (queue.length) await probe(queue.pop()); }));
if (unclear.length) console.log(`Could not check (${unclear.length}):\n${unclear.sort().join('\n')}\n`);
if (gone.length) console.log(`Gone (${gone.length}):\n${gone.sort().join('\n')}`);
console.log(`${urls.size} links, ${gone.length} gone`);
process.exitCode = gone.length ? 1 : 0;
