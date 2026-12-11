"""Which elections today's research run covers. Prints a JSON list for the workflow's matrix.

python -m pipeline.plan --event schedule|workflow_dispatch [--only qld] [--pause "$RESEARCH_PAUSE"] [--weekday N]

Each election's `refresh` in config/elections/ is daily or weekly; weekly ones run on Mondays (Melbourne time; the
schedule fires on Sunday evening UTC). A manual run (workflow_dispatch) can name one election or "all", whatever
its cadence. The kill switch is the RESEARCH_PAUSE repository variable: "all" stops every run, otherwise it lists
election ids (comma or space separated) to skip. It applies to manual runs too.
"""
import argparse
import datetime
import json
import re
from pathlib import Path
from zoneinfo import ZoneInfo

from .config import load_yaml

ROOT = Path(__file__).resolve().parent.parent
WEEKLY_DAY = 0  # Monday


def plan(configs, event, only='', pause='', weekday=None):
    paused = set(re.split(r'[\s,]+', pause.strip().lower())) - {''}
    if 'all' in paused:
        return []
    if event == 'workflow_dispatch' and only and only != 'all':
        if only not in configs:
            raise SystemExit(f'no election {only!r}')
        ids = [only]
    elif event == 'workflow_dispatch':
        ids = list(configs)
    else:
        ids = [i for i, c in configs.items() if c.get('refresh') == 'daily' or (c.get('refresh') == 'weekly' and weekday == WEEKLY_DAY)]
    return [i for i in ids if i not in paused]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--event', required=True)
    ap.add_argument('--only', default='')
    ap.add_argument('--pause', default='')
    ap.add_argument('--weekday', type=int, default=None)
    a = ap.parse_args(argv)
    configs = {p.stem: load_yaml(p.read_text()) for p in sorted((ROOT / 'config/elections').glob('*.yaml'))}
    weekday = a.weekday if a.weekday is not None else datetime.datetime.now(ZoneInfo('Australia/Melbourne')).weekday()
    print(json.dumps(plan(configs, a.event, a.only.strip().lower(), a.pause, weekday)))


if __name__ == '__main__':
    main()
