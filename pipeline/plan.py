"""Which elections today's research run covers. Prints a JSON list for the workflow's matrix.

python -m pipeline.plan --event schedule|workflow_dispatch [--only qld] [--pause "$RESEARCH_PAUSE"] [--today 2027-01-04]
python -m pipeline.plan --count 365 [--today ...]   # how many scheduled runs each election gets over that many days

Cadence comes from each election's election_date (Melbourne time):
  14 days or less before polling day (and polling day itself)   every day
  3 months (91 days) or less before                            weekly, on Mondays
  otherwise, and after the election until the config moves on  monthly, on the first Monday of the month
The schedule fires every day; this decides who runs. A manual run (workflow_dispatch) can name one election or "all",
whatever its cadence. The kill switch is the RESEARCH_PAUSE repository variable: "all" stops every run, otherwise it
lists election ids (comma or space separated) to skip. It applies to manual runs too.
"""
import argparse
import datetime
import json
import re
from pathlib import Path
from zoneinfo import ZoneInfo

from .config import load_yaml

ROOT = Path(__file__).resolve().parent.parent
DAILY_DAYS = 14
WEEKLY_DAYS = 91
MONDAY = 0


def cadence(election_date, today):
    days = (datetime.date.fromisoformat(election_date) - today).days
    if 0 <= days <= DAILY_DAYS:
        return 'daily'
    if 0 <= days <= WEEKLY_DAYS:
        return 'weekly'
    return 'monthly'


def due(election_date, today):
    c = cadence(election_date, today)
    return c == 'daily' or (today.weekday() == MONDAY and (c == 'weekly' or today.day <= 7))


def plan(configs, event, today, only='', pause=''):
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
        ids = [i for i, c in configs.items() if due(c['election_date'], today)]
    return [i for i in ids if i not in paused]


def count(configs, today, days):
    """Scheduled runs per election over the next `days` days, assuming the configs do not change."""
    dates = [today + datetime.timedelta(n) for n in range(days)]
    return {i: sum(due(c['election_date'], d) for d in dates) for i, c in configs.items()}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--event', default='schedule')
    ap.add_argument('--only', default='')
    ap.add_argument('--pause', default='')
    ap.add_argument('--today', default=None, help='YYYY-MM-DD; default: today in Melbourne')
    ap.add_argument('--count', type=int, default=None, help='print runs per election over this many days instead')
    a = ap.parse_args(argv)
    configs = {p.stem: load_yaml(p.read_text()) for p in sorted((ROOT / 'config/elections').glob('*.yaml'))}
    today = datetime.date.fromisoformat(a.today) if a.today else datetime.datetime.now(ZoneInfo('Australia/Melbourne')).date()
    if a.count:
        print(json.dumps(count(configs, today, a.count)))
    else:
        print(json.dumps(plan(configs, a.event, today, a.only.strip().lower(), a.pause)))


if __name__ == '__main__':
    main()
