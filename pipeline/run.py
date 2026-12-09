"""python -m pipeline.run --election qld --provider claude --party lab --topic housing --sources sources.json [--dry-run]

sources.json is a list of {id, title, url, published, excerpt}. With --dry-run nothing is sent anywhere: the model
that would be used and the exact messages are printed.
"""
import argparse
import datetime
import json
import sys
from pathlib import Path

import yaml

from .extract import Source, build_messages, run_cell
from .gateway import Gateway

ROOT = Path(__file__).resolve().parent.parent


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--election', required=True)
    ap.add_argument('--provider', default='claude')
    ap.add_argument('--party', required=True)
    ap.add_argument('--topic', required=True)
    ap.add_argument('--sources', required=True)
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args(argv)
    cfg = yaml.safe_load((ROOT / 'config/elections' / f'{a.election}.yaml').read_text())
    if a.party not in cfg['parties'] or a.topic not in cfg['topics']:
        sys.exit(f'{a.party}/{a.topic} is not on the {a.election} page')
    lang = json.loads((ROOT / 'lang/en' / f'{a.election}.json').read_text())['strings']
    sources = [Source(**s) for s in json.loads(Path(a.sources).read_text())]
    gw = Gateway.load()
    name = lang[f'pn_{a.party}']
    if a.dry_run:
        print('model:', gw.model_for(a.provider, 'research'))
        print(json.dumps(build_messages(a.election, name, a.topic, sources), indent=2))
        return
    bullets, report = run_cell(gw, a.provider, a.election, cfg['term_start'], a.party, name, a.topic, sources,
                               datetime.date.today().isoformat())
    print(json.dumps({'bullets': bullets, 'report': report, 'spent_usd': gw.spent_usd}, indent=2))


if __name__ == '__main__':
    main()
