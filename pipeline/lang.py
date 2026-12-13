"""What the translated site shows in English, shared by translate.py (what to translate) and apply.py (what to write).

The English UI strings of an election hold one date, "Last updated 3 Dec 2026.", that must follow the dataset's
updated_at; translating or writing anything without it would leave the page stating a stale date.
"""
import hashlib
import json
import re

MONTHS = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()
LAST_UPDATED = re.compile(r'Last updated \d{1,2} [A-Z][a-z]{2} \d{4}\.')


def src_hash(text):
    """Same as srcHash in scripts/lib.mjs: the hash a translation records of the English it came from."""
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def last_updated(updated_at):
    y, m, d = (int(x) for x in updated_at.split('-'))
    return f'Last updated {d} {MONTHS[m - 1]} {y}.'


def english_strings(root, election_id, updated_at):
    """The election's English UI strings with the date following updated_at."""
    strings = json.loads((root / 'lang/en' / f'{election_id}.json').read_text())['strings']
    return {k: LAST_UPDATED.sub(last_updated(updated_at), v) for k, v in strings.items()}


def languages(root):
    """[(code, label)] of every language but English."""
    return [(l['code'], l['label']) for l in json.loads((root / 'config/languages.json').read_text()) if l['code'] != 'en']
