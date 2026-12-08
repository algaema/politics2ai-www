import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { parse } from 'yaml';

export const ROOT = path.resolve(import.meta.dirname, '..');
export const read = (f) => fs.readFileSync(path.join(ROOT, f), 'utf8');
export const readJson = (f) => JSON.parse(read(f));
export const readYaml = (f) => parse(read(f));
export const exists = (f) => fs.existsSync(path.join(ROOT, f));
export const write = (f, body) => {
  const p = path.join(ROOT, f);
  fs.mkdirSync(path.dirname(p), { recursive: true });
  fs.writeFileSync(p, typeof body === 'string' ? body : JSON.stringify(body));
};
export const srcHash = (s) => crypto.createHash('sha256').update(s).digest('hex').slice(0, 12);

/** Federal first, then states and territories by next election date; undated ones last, by id. Never by importance. */
export function orderElections(list) {
  const key = (e) => (e.id === 'federal' ? '0' : (e.election_date ?? '9999')) + e.id;
  return [...list].sort((a, b) => (key(a) < key(b) ? -1 : 1));
}

export function loadElections() {
  const files = fs.readdirSync(path.join(ROOT, 'config/elections')).filter((f) => f.endsWith('.yaml'));
  return orderElections(files.map((f) => readYaml(`config/elections/${f}`)));
}

export const dataFile = (provider, election) => `data/${provider}/au/${election}.json`;

/** Keep a translation only while the English text it was made from is unchanged. */
export function freshTranslations(entries, english) {
  return Object.fromEntries(
    Object.entries(entries ?? {})
      .filter(([k, v]) => english[k] !== undefined && v.src_hash === srcHash(english[k]))
      .map(([k, v]) => [k, v.text])
  );
}
