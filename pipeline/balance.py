"""Balance and wording checks across parties. Plain code over the published data: no model, no network.

A bias that only shows across parties is invisible to a per-bullet verifier: one party with fewer or vaguer bullets,
news sources for one party and its own pages for another, "says" for one and "claims" for another. This prints a table
per election and flags numbers that stand out. It reports; it never blocks, because a gap can be real (a party may have
published little). A person reads the flags in the review PR.

python -m pipeline.balance --election nsw [--data out/nsw.json]     one election, Markdown on stdout
python -m pipeline.balance --all                                    every published election
"""
import argparse
import json
import re
import statistics
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

from pipeline.config import load_yaml

ROOT = Path(__file__).resolve().parents[1]

# Words that tilt a reader. "claims that" casts doubt, "slams" and "boasts" take sides. Matched as whole lowercase words,
# so names such as "Pharmaceutical Benefits Scheme" don't count; "claims" alone is often a noun ("fraudulent claims").
LOADED = ('claims that', 'claimed', 'admits', 'admitted', 'slams', 'slammed', 'boasts', 'boasted', 'controversial',
          'radical', 'extreme', 'so-called', 'finally', 'failed', 'failure', 'disastrous', 'reckless', 'scheme',
          'scare', 'attack', 'attacks', 'lashed', 'blasted', 'touted', 'insists', 'insisted', 'concedes', 'conceded',
          'merely', 'only just', 'bold', 'landmark', 'historic', 'record', 'massive', 'huge', 'drastically')
# How a party's own claim is attributed. Counted per party, to see whether one party gets a different verb.
VERBS = {'says': r'\b(?:says|said|states|stated)\b', 'promises': r'\b(?:promis\w*|pledg\w*|vow\w*|commit\w*)\b',
         'proposes': r'\b(?:propos\w*|plans?|would|intends?|aims?|wants?|calls? for|seeks?)\b',
         'supports': r'\b(?:supports?|opposes?|policy)\b'}
# A party_claim must read as a claim, not a fact: one of these words marks it.
ATTRIBUTED = re.compile('|'.join(VERBS.values()) + r'|\b(?:announced|unveiled|released|proposal|plan|according to)\b', re.I)
LOADED_RE = re.compile(r'\b(?:' + '|'.join(re.escape(w) for w in LOADED) + r')\b')
FACTOR = 2.0   # flag a party whose value is over 2x, or under half, the median of the others
MIN_N = 3      # ... once the parties have at least this many bullets between them per party on average


def words(text):
    return len(text.split())


def host(url):
    h = (urlsplit(url).hostname or '').lower()
    return h[4:] if h.startswith('www.') else h


def kind(url):
    h = host(url)
    if h.endswith('.gov.au') or h.endswith('.gov') or 'parliament' in h:
        return 'gov'
    return 'other'


def party_stats(bullets, sources, topics):
    claims = [b for b in bullets if b['claim_type'] != 'not_found']
    src = [sources.get(i, {}) for b in claims for i in b['source_ids']]
    n = len(claims)
    verbs = Counter()
    for b in claims:
        for name, rx in VERBS.items():
            if re.search(rx, b['text'], re.I):
                verbs[name] += 1
    return {
        'bullets': n,
        'topics': len({b['topic'] for b in claims}),
        'of_topics': len(topics),
        'not_found': sum(b['claim_type'] == 'not_found' for b in bullets),
        'words': round(statistics.mean(words(b['text']) for b in claims), 1) if n else 0,
        'sources': round(len(src) / n, 2) if n else 0,
        'domains': len({host(s['url']) for s in src if s.get('url')}),
        'gov_share': round(sum(kind(s['url']) == 'gov' for s in src if s.get('url')) / len(src), 2) if src else 0,
        'undated': round(sum(not b.get('dated') for b in claims) / n, 2) if n else 0,
        'fact_share': round(sum(b['claim_type'] == 'fact' for b in claims) / n, 2) if n else 0,
        'verbs': dict(verbs),
    }


def wording_findings(bullets):
    """Bullet-level wording problems: loaded words anywhere, and party claims worded as plain fact."""
    out = []
    for b in bullets:
        if b['claim_type'] == 'not_found' or not b.get('party'):
            continue
        for m in LOADED_RE.finditer(b['text']):
            # a word inside a quotation is the party's own word, and the quote is checked against the source
            before = b['text'][:m.start()]
            if before.count('"') % 2 == 0 and before.count('“') <= before.count('”'):
                out.append((b['id'], f'loaded word "{m.group(0)}"'))
        if b['claim_type'] == 'party_claim' and not ATTRIBUTED.search(b['text']):
            out.append((b['id'], 'party claim with no attribution ("says", "proposes", ...): reads as fact or as a slogan'))
    return out


def flags(stats):
    """Numbers that stand out: a party over FACTOR times, or under 1/FACTOR of, the median of the other parties."""
    out = []
    parties = list(stats)
    if len(parties) < 3 or statistics.mean(s['bullets'] for s in stats.values()) < MIN_N:
        return out
    for key, label in (('bullets', 'bullets'), ('words', 'words per bullet'), ('sources', 'sources per bullet'),
                       ('topics', 'topics covered'), ('domains', 'distinct source sites')):
        for p in parties:
            others = [stats[q][key] for q in parties if q != p]
            med = statistics.median(others)
            v = stats[p][key]
            if med and (v > med * FACTOR or v < med / FACTOR):
                out.append(f'{p}: {label} {v} against a median of {med:g} for the other parties')
    for p in parties:   # who gets which attribution verb: a party never "says" while others always do
        n = stats[p]['bullets']
        for verb in VERBS:
            others = [stats[q]['verbs'].get(verb, 0) / stats[q]['bullets'] for q in parties if q != p and stats[q]['bullets']]
            share = stats[p]['verbs'].get(verb, 0) / n if n else 0
            med = statistics.median(others) if others else 0
            if n >= MIN_N and med >= 0.3 and share < med / FACTOR:
                out.append(f'{p}: "{verb}"-type wording in {share:.0%} of bullets against a median of {med:.0%}')
    return out


def report(election, data=None, root=ROOT, extra_sources=None):
    cfg = load_yaml((root / 'config/elections' / f'{election}.yaml').read_text())
    if data is None:
        path = root / 'data' / 'claude' / 'au' / f'{election}.json'
        if not path.exists():
            return None
        data = json.loads(path.read_text())
    sources = json.loads((root / 'data/sources.json').read_text())
    sources = {**sources, **(extra_sources or {})}   # a research run's new sources are not in data/sources.json yet
    topics = sorted({b['topic'] for b in data['bullets'] if b.get('party')})
    stats = {p: party_stats([b for b in data['bullets'] if b.get('party') == p], sources, topics) for p in cfg['parties']}
    lines = [f'## Balance and wording: {election}', '',
             '| party | bullets | topics | not found | words/bullet | sources/bullet | source sites | gov sources | undated | stated as fact | says | promises | proposes | supports |',
             '|---|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    for p, s in stats.items():
        v = s['verbs']
        lines.append(f"| {p} | {s['bullets']} | {s['topics']}/{s['of_topics']} | {s['not_found']} | {s['words']} | {s['sources']} | "
                     f"{s['domains']} | {s['gov_share']:.0%} | {s['undated']:.0%} | {s['fact_share']:.0%} | "
                     + ' | '.join(str(v.get(k, 0)) for k in VERBS) + ' |')
    lines += ['', '"Stated as fact" is expected to be higher for the governing party: its decisions count as its policy.']
    found = flags(stats)
    wording = wording_findings(data['bullets'])
    lines += ['', '**Stand-out numbers:** ' + ('none.' if not found else '')] + [f'- {f}' for f in found]
    lines += ['', '**Wording:** ' + ('nothing found.' if not wording else '')] + [f'- `{i}`: {w}' for i, w in wording]
    lines += ['', 'These are signals for the reviewer, not verdicts: a gap can be real.']
    return '\n'.join(lines) + '\n'


def main(argv=None):
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument('--election')
    g.add_argument('--all', action='store_true')
    ap.add_argument('--data', help='an election data file to check instead of the published one (a research run\'s out/)')
    a = ap.parse_args(argv)
    if a.all:
        names = sorted(p.stem for p in (ROOT / 'config/elections').glob('*.yaml'))
        out = [r for r in (report(n) for n in names) if r]
    else:
        data = extra = None
        if a.data:
            data = json.loads(Path(a.data).read_text())
            new = Path(a.data).with_name('new_sources.json')
            extra = json.loads(new.read_text()) if new.exists() else None
        out = [report(a.election, data, extra_sources=extra)]
    sys.stdout.write('\n'.join(o for o in out if o))


if __name__ == '__main__':
    main()
