"""Agent 1 for a whole election: every party and topic cell, then the verifier panel, then the publish rule.

python -m pipeline.election --election qld [--provider claude] --out DIR

Writes three files to DIR, and touches nothing in the repo:
  <election>.json     the election's dataset after the publish rule (same schema as data/<provider>/au/)
  new_sources.json    sources the published bullets cite that data/sources.json does not have yet
  report.md           what was searched, proposed, verified, rejected and kept; becomes the review PR's description

Publish rule (handover section 5): a cell's new bullets replace the old ones only if they pass the checks, the
panel verifies them, and they add or correct something (same.py: otherwise the old wording stays) (panel.min_verifiers 0 skips the panel: the review PR is then the only check); only those are published. Otherwise the previous bullets stay. A new "not found"
replaces nothing that is sourced, because a search that missed a page is not evidence the policy is gone. A cell
that changes nothing leaves the file byte-for-byte the same, so a run with no news makes no pull request.
Polling (topic "polls") is not researched yet: those bullets are kept as they are.
"""
import argparse
import copy
import datetime
import json
import sys
from pathlib import Path

from .config import election as load_election
from .extract import run_cell
from .gateway import BudgetExceeded, Gateway
from .gather import gather
from .same import same_as_before
from . import search as search_mod
from .verify import verify_bullets

ROOT = Path(__file__).resolve().parent.parent


def queries_for(cfg, party_name, topic, topic_label, year):
    """One search per cell. An election config can add its own: research_queries: {topic: ["{party} ...", ...]}."""
    extra = (cfg.get('research_queries') or {}).get(topic) or []
    return [f'{party_name} {topic_label} policy {cfg["name"]} {year}'] + [q.format(party=party_name) for q in extra]


def run_election(gw, provider, election_id, today, root=ROOT, searcher=None, fetcher=None):
    """Returns (data, new_sources, report_md). searcher and fetcher are injectable for tests."""
    cfg = load_election(election_id, root)
    names = json.loads((root / 'lang/en' / f'{election_id}.json').read_text())['strings']
    labels = json.loads((root / 'lang/en/ui.json').read_text())
    old = json.loads((root / 'data' / provider / 'au' / f'{election_id}.json').read_text())
    known = json.loads((root / 'data/sources.json').read_text())
    data = copy.deepcopy(old)
    cells = {}
    for b in old['bullets']:
        cells.setdefault((b['topic'], b['party']), []).append(b)
    new_sources, lines, changed = {}, [], []
    stopped = None
    gather_kw = {k: v for k, v in (('searcher', searcher), ('fetcher', fetcher)) if v}
    seed_urls = cfg.get('seed_urls') or {}
    search_mod.stats.clear()
    for topic in cfg['topics']:
        if topic == 'polls':
            continue
        for party in cfg['parties']:
            name = names[f'pn_{party}']
            lines.append(f'\n### {name}: {labels[f"t_{topic}"]}\n')
            try:
                qs = queries_for(cfg, name, topic, labels[f't_{topic}'], today[:4])
                seeds = (seed_urls.get(party) or {}).get(topic) or []
                sources, greport = gather(gw, provider, election_id, qs, seeds=seeds,
                                          max_pages=gw.config['limits'].get('max_pages_per_cell', 6), **gather_kw)
                bullets, report = run_cell(gw, provider, election_id, cfg['term_start'], party, name, topic, sources, today)
                results = {r['id']: r for r in verify_bullets(gw, provider, bullets, sources, name, topic, cfg['term_start'])}
            except BudgetExceeded as e:
                stopped = f'Stopped at the cost cap ({e}). Cells after this one were not researched.'
                lines.append(f'**{stopped}**')
                break
            lines += [f'- Searched: {", ".join(f"`{q}`" for q in qs)}; {greport["candidates"]} result(s), '
                      + (f'{greport["seeds"]} seed page(s), ' if greport['seeds'] else '')
                      + f'{len(sources)} read, {len(greport["unreadable"])} unreadable']
            lines += [f'  - unreadable: {u["url"]} ({u["reason"]})' for u in greport['unreadable']]
            lines += [f'- Rejected by the checks: {r.get("text") or ""} ({r["reason"]})' for r in report['rejected']]
            by_id = {s.id: s for s in sources}
            prev = cells.get((topic, party), [])
            verified = [b for b in bullets if results.get(b['id'], {}).get('verified')]
            for b in bullets:
                r = results.get(b['id'])
                mark = ('not found' if r is None else f'NOT verified: {r["why"]}' if not r['verified']
                        else 'accepted unverified: no verifier panel' if not r['verdicts'] else 'verified')
                lines.append(f'- Proposed ({mark}): {b["text"]} [{", ".join(by_id[i].url for i in b["source_ids"])}]')
            new_not_found = all(b['claim_type'] == 'not_found' for b in bullets)
            kept_same = None
            if verified:
                pick = [{**b, 'id': f'{election_id}.{topic}.{party}.{n}'} for n, b in enumerate(verified, 1)]
                if _content(pick) != _content(prev):
                    same, why = same_as_before(gw, provider, name, labels[f't_{topic}'], prev, pick)
                    if same:
                        pick, kept_same = prev, why
                    elif prev:
                        lines.append(f'- Compared with the previous bullets: new or changed ({why}).')
            elif new_not_found and not prev:
                pick = bullets
            else:
                pick = prev
            if _content(pick) != _content(prev):
                cells[(topic, party)] = pick
                changed.append(f'{name}: {labels[f"t_{topic}"]}')
                for b in pick:
                    for i in b['source_ids']:
                        if i not in known:
                            s = by_id[i]
                            new_sources[i] = {'title': s.title, 'url': s.url, 'published': s.published,
                                              'retrieved_at': today, 'archived_url': None}
                    ps = data['party_sources'].setdefault(party, [])
                    ps += [i for i in b['source_ids'] if i not in ps]
                lines.append('- **Published:** the accepted bullets above replace the previous ones.')
            elif kept_same is not None:
                lines.append(f'- Previous bullets kept: the verified new ones say the same ({kept_same}).')
            else:
                lines.append('- Previous bullets kept.')
        if stopped:
            break
    if changed:
        order = [(t, p) for t in cfg['topics'] if t != 'polls' for p in cfg['parties']]
        data['bullets'] = [b for k in order for b in cells.get(k, [])] + [b for b in old['bullets'] if b['topic'] == 'polls']
        data['updated_at'] = today
        data['model'] = gw.model_for(provider, 'research').split('/', 1)[-1]
    head = [f'## {cfg["title"]}: research run {today} ({provider})', '',
            f'Changed cells: {len(changed)}' + (f' ({"; ".join(changed)})' if changed else ''),
            f'Estimated cost: ${gw.spent_usd:.2f}. Verifiers: {", ".join(gw.verifiers_for(provider)) or "none configured"}.']
    st = search_mod.stats
    if st:
        head.append(f'Searches: {st["searxng"]} by SearXNG, {st["provider"]} by the provider\'s web search'
                    + (f' ({st["searxng_empty"]} SearXNG empty, {st["searxng_error"]} SearXNG errors)'
                       if st['searxng_empty'] or st['searxng_error'] else '') + '.')
    if stopped:
        head.append(f'**{stopped}**')
    if not gw.verifiers_for(provider) and not gw.config.get('panel', {}).get('min_verifiers', 2):
        head.append('**No verifier panel: changed cells are unverified model output. Check each one against its source '
                    'before merging; this review is the only check.**')
    head += ['', 'Only bullets that pass the checks and the panel are published; check each changed cell against its source before merging.',
             'Polling is not researched by the pipeline yet.']
    return data, new_sources, '\n'.join(head + lines) + '\n'


def _content(bullets):
    return [(b['text'], b['claim_type'], b['source_ids']) for b in bullets]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--election', required=True)
    ap.add_argument('--provider', default='claude')
    ap.add_argument('--out', required=True)
    a = ap.parse_args(argv)
    if not (ROOT / 'config/elections' / f'{a.election}.yaml').is_file():
        sys.exit(f'no election {a.election!r}')
    data, new_sources, report = run_election(Gateway.load(), a.provider, a.election, datetime.date.today().isoformat())
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / f'{a.election}.json').write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')
    (out / 'new_sources.json').write_text(json.dumps(new_sources, indent=2, ensure_ascii=False) + '\n')
    (out / 'report.md').write_text(report)
    print(report)


if __name__ == '__main__':
    main()
