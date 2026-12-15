"""Copy one research run's output into the repo. Standard library only: the job that runs this has no API keys.

python -m pipeline.apply --election qld [--provider claude] --from DIR

The run's files came from web pages through a model, so they are checked before anything is written: the dataset
must be for this election and provider, and new sources may only add ids that start with "<election>." and do not
exist yet. New sources are inserted after the election's last existing source, so research PRs for different
elections change different parts of data/sources.json and do not conflict. The full schema check is
`npm run validate`, which the workflow runs next.
"""
import argparse
import json
import re
import sys
from pathlib import Path

from .lang import english_strings, languages, src_hash

ROOT = Path(__file__).resolve().parent.parent
SOURCE_KEYS = {'title', 'url', 'published', 'retrieved_at', 'archived_url'}


def merge_sources(known, new, election_id):
    """Returns known with new inserted after the last key of the same election (at the end if there is none)."""
    for i, s in new.items():
        if not i.startswith(f'{election_id}.') or i in known:
            raise ValueError(f'source id {i!r}: must be new and start with {election_id}.')
        if set(s) != SOURCE_KEYS or not re.match(r'^https?://', str(s['url'])):
            raise ValueError(f'source {i!r}: unexpected fields or URL')
    keys = list(known)
    at = max((n + 1 for n, k in enumerate(keys) if k.startswith(f'{election_id}.')), default=len(keys))
    order = keys[:at] + list(new) + keys[at:]
    return {k: known[k] if k in known else new[k] for k in order}


def main(argv=None, root=ROOT):
    ap = argparse.ArgumentParser()
    ap.add_argument('--election', required=True)
    ap.add_argument('--provider', default='claude')
    ap.add_argument('--from', dest='src', required=True)
    a = ap.parse_args(argv)
    if not re.fullmatch(r'[a-z]+', a.election) or not re.fullmatch(r'[a-z]+', a.provider):
        sys.exit('bad election or provider id')
    src = Path(a.src)
    data = json.loads((src / f'{a.election}.json').read_text())
    if data.get('election') != a.election or data.get('provider') != a.provider:
        sys.exit('the dataset is for another election or provider')
    sources_file = root / 'data/sources.json'
    merged = merge_sources(json.loads(sources_file.read_text()), json.loads((src / 'new_sources.json').read_text()), a.election)
    (root / 'data' / a.provider / 'au' / f'{a.election}.json').write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')
    sources_file.write_text(json.dumps(merged, indent=2, ensure_ascii=False) + '\n')
    sync_english_date(root, a.election, data['updated_at'])
    merge_translations(root, a.election, data, src / 'translations')
    drop_stale_translations(root, a.election, {b['id'] for b in data['bullets']})


def sync_english_date(root, election_id, updated_at):
    """The English "Last updated ..." line follows the dataset's updated_at."""
    f = root / 'lang/en' / f'{election_id}.json'
    t = json.loads(f.read_text())
    new = english_strings(root, election_id, updated_at)
    if new != t['strings']:
        t['strings'] = new
        f.write_text(json.dumps(t, indent=2, ensure_ascii=False) + '\n')


def merge_translations(root, election_id, data, src):
    """Merge the files translate.py wrote. A file for a language the site does not have, or an entry for a bullet or
    string that does not exist, is refused; an entry made from other English than the repo now holds is skipped."""
    if not src.is_dir():
        return
    codes = {c for c, _ in languages(root)}
    english = english_strings(root, election_id, data['updated_at'])
    texts = {b['id']: b['text'] for b in data['bullets']}
    order = list(texts)
    for f in sorted(src.glob('*.json')):
        if f.stem not in codes:
            sys.exit(f'translation file for an unknown language: {f.name}')
        new = json.loads(f.read_text())
        dest = root / 'lang' / f.stem / f'{election_id}.json'
        # An election's first translation into a language creates its file.
        t = json.loads(dest.read_text()) if dest.exists() else {'strings': {}, 'bullets': {}}
        for kind, ref in (('bullets', texts), ('strings', english)):
            for key, e in (new.get(kind) or {}).items():
                ok = (key in ref and isinstance(e, dict) and isinstance(e.get('text'), str) and 0 < len(e['text']) <= 4 * len(ref[key]) + 100
                      and e.get('src_hash') == src_hash(ref[key]))
                if key not in ref:
                    sys.exit(f'{f.name}: translation for unknown {kind[:-1]} {key}')
                if ok:
                    t.setdefault(kind, {})[key] = {'text': e['text'], 'src_hash': e['src_hash']}
        t['bullets'] = {k: t['bullets'][k] for k in order if k in t.get('bullets', {})}
        dest.write_text(json.dumps(t, indent=2, ensure_ascii=False) + '\n')


def drop_stale_translations(root, election_id, ids):
    """A cell with fewer bullets than before leaves translations for ids that no longer exist (the site validator
    refuses those). Changed text needs nothing: each translation carries the hash of the English it came from, and
    the build ignores one whose hash no longer matches."""
    for f in sorted((root / 'lang').glob(f'*/{election_id}.json')):
        if f.parent.name == 'en':
            continue
        t = json.loads(f.read_text())
        keep = {k: v for k, v in t.get('bullets', {}).items() if k in ids}
        if keep != t.get('bullets', {}):
            t['bullets'] = keep
            f.write_text(json.dumps(t, indent=2, ensure_ascii=False) + '\n')


if __name__ == '__main__':
    main()
