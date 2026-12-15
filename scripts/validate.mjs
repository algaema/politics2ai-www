// Deterministic content gates (no AI). Exits 1 and lists every problem.
import Ajv from 'ajv';
import { dataFile, exists, loadElections, readJson, readYaml } from './lib.mjs';

const errors = [];
const check = (ok, msg) => ok || errors.push(msg);

const site = readYaml('config/site.yaml');
const languages = readJson('config/languages.json');
const sources = readJson('data/sources.json');
const elections = loadElections();
const validate = new Ajv({ allErrors: true }).compile(readJson('schema/election.schema.json'));

const IDS = ['federal', 'nsw', 'vic', 'qld', 'sa', 'wa', 'tas', 'nt', 'act'];
check(IDS.every((id) => elections.some((e) => e.id === id)) && elections.length === IDS.length, 'config/elections must hold exactly the nine elections');
check(site.providers[site.default_provider], 'default_provider is not in providers');
check(/^[^@\s]+@[^@\s]+$/.test(site.contact_email), 'contact_email is invalid');
check(typeof site.authorisation === 'string' && /^Authorised by .+, .+/.test(site.authorisation), 'authorisation must be set: "Authorised by <name>, <address>"');
check(!site.support_url || site.support_url.startsWith('https://'), 'support_url must be https or empty');

for (const [id, s] of Object.entries(sources)) {
  check(s.title && /^https?:\/\//.test(s.url), `source ${id}: needs a title and an http(s) URL`);
}

for (const e of elections) {
  const at = `config ${e.id}`;
  check(['official', 'statutory_assumed', 'unverified'].includes(e.date_basis), `${at}: bad date_basis`);
  check((e.election_date === null) === (e.date_basis === 'unverified'), `${at}: only unverified elections have no date`);
  check(/^https:\/\//.test(e.date_source) && /^https:\/\//.test(e.commission.url), `${at}: date_source and commission.url must be https`);
  if (e.election_date) {
    check(new Date(e.election_date + 'T00:00Z').getUTCDay() === 6, `${at}: ${e.election_date} is not a Saturday`);
    check(e.polls_open.startsWith(e.election_date + 'T08:00:00'), `${at}: polls_open must be 8am local time on election_date`);
  }
  check(e.date_basis === 'official' || e.date_note, `${at}: an unofficial date needs a date_note`);

  for (const provider of Object.keys(site.providers)) {
    const file = dataFile(provider, e.id);
    if (!exists(file)) continue;
    const d = readJson(file);
    if (!validate(d)) {
      validate.errors.forEach((x) => errors.push(`${file}${x.instancePath}: ${x.message}`));
      continue;
    }
    check(d.election === e.id && d.provider === provider, `${file}: election or provider does not match its path`);
    check(d.election_date === e.election_date, `${file}: election_date differs from config`);
    check(new Set(d.bullets.map((b) => b.id)).size === d.bullets.length, `${file}: duplicate bullet ids`);
    const used = [...d.date_sources, ...Object.values(d.party_sources).flat(), ...Object.values(d.context_sources).flat()];
    for (const b of d.bullets) {
      check(b.id.startsWith(e.id + '.'), `${b.id}: id must start with the election`);
      check(e.topics.includes(b.topic), `${b.id}: unknown topic ${b.topic}`);
      check(b.topic === 'polls' ? b.party === null : e.parties.includes(b.party), `${b.id}: unknown party ${b.party}`);
      check((b.claim_type === 'not_found') === (b.source_ids.length === 0), `${b.id}: every bullet needs a source unless it is not_found`);
      check(b.phase === 'since' || e.term_start, `${b.id}: phase "before" needs term_start in the config`);
      check(!b.dated || !e.term_start || b.phase === 'before' || b.dated >= e.term_start.slice(0, 10), `${b.id}: said since the election but dated before it`);
      used.push(...b.source_ids);
    }
    used.forEach((s) => check(sources[s], `${file}: unknown source ${s}`));
    // Same structure for every party: no empty cell.
    for (const t of e.topics.filter((t) => t !== 'polls'))
      for (const p of e.parties) check(d.bullets.some((b) => b.topic === t && b.party === p), `${file}: no bullet for ${t}/${p}`);

    const en = readJson(`lang/en/${e.id}.json`).strings;
    for (const { code } of languages.filter((l) => l.code !== 'en')) {
      const f = `lang/${code}/${e.id}.json`;
      if (!exists(f)) continue;
      const t = readJson(f);
      const ids = new Set(d.bullets.map((b) => b.id));
      Object.keys(t.bullets).forEach((k) => check(ids.has(k), `${f}: translation for unknown bullet ${k}`));
      Object.keys(t.strings).forEach((k) => check(en[k] !== undefined, `${f}: unknown string ${k}`));
    }
  }
}

// The statements that must appear on every page in every language.
const uiEn = readJson('lang/en/ui.json');
// Election names and date notes are translated as interface strings; `python -m pipeline.translate --ui` copies them in.
for (const e of elections) {
  check(uiEn[`name_${e.id}`] === e.name, `lang/en/ui.json: name_${e.id} must be "${e.name}" (run python -m pipeline.translate --ui)`);
  check(uiEn[`note_${e.id}`] === (e.date_note ?? undefined), `lang/en/ui.json: note_${e.id} must match the config's date_note (run python -m pipeline.translate --ui)`);
}
for (const { code } of languages) {
  const f = `lang/${code}/ui.json`;
  if (!exists(f)) { errors.push(`${f} is missing`); continue; }
  const ui = readJson(f);
  for (const k of ['aiNotice', 'digital', 'purpose', 'trNote']) check(ui[k], `${f}: ${k} is required`);
  Object.keys(ui).forEach((k) => check(uiEn[k] !== undefined, `${f}: unknown string ${k}`));
}

if (errors.length) {
  console.error(errors.join('\n'));
  console.error(`\n${errors.length} problem(s)`);
  process.exit(1);
}
console.log(`OK: ${elections.length} elections, ${languages.length} languages, ${Object.keys(sources).length} sources`);
