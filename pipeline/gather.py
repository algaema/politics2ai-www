"""Search, then read: turn queries into Sources for extract.run_cell.

The model never sees a URL it was merely told about: each candidate is fetched by fetch.py, and the text that
comes back is what extraction and the grounding checks work from.
"""
import hashlib
import re

from . import fetch as fetch_mod
from .extract import Source
from .search import search as search_fn

EXCERPT_CHARS = 8000  # per page sent to the model


STOP = set('the a an and or of in on for to with by at from is are was were be as it its this that what which who how policy policies '
           'party government queensland state election 2024 2025 2026 2027 australia australian new'.split())
WINDOW = 1500


def relevant_excerpt(text, queries, limit=EXCERPT_CHARS):
    """The start of a short page; for a long one, the windows that mention the query words most, in page order.
    A weekly Hansard has hundreds of pages: its first 8,000 characters are the cover."""
    if len(text) <= limit:
        return text
    words = {w for q in queries for w in re.findall(r'[a-z]{4,}', q.lower())} - STOP
    wins = [(i, text[i:i + WINDOW]) for i in range(0, len(text), WINDOW)]
    score = lambda w: sum(len(re.findall(rf'\b{re.escape(x)}', w.lower())) for x in words)
    best = sorted(wins, key=lambda iw: (-score(iw[1]), iw[0]))[:max(1, limit // WINDOW)]
    best = [iw for iw in best if score(iw[1]) > 0] or wins[:1]
    return '\n[...]\n'.join(w for _, w in sorted(best))[:limit]


def source_id(election_id, url):
    return f'{election_id}.{hashlib.sha1(url.encode()).hexdigest()[:8]}'


def gather(gateway, provider, election_id, queries, max_pages=6, searcher=search_fn, fetcher=fetch_mod.fetch, seeds=()):
    """Returns (sources, report). Seed pages (from the election config) are read first and do not count towards
    max_pages; search results fill the rest. Pages that cannot be read are listed in the report, never silently dropped."""
    report = {'queries': list(queries), 'candidates': 0, 'unreadable': [], 'seeds': len(seeds)}
    sources = []
    for url in seeds:
        try:
            page = fetcher(url)
        except fetch_mod.FetchError as e:
            report['unreadable'].append({'url': url, 'reason': f'seed page: {e}'})
            continue
        if page.text:
            sources.append(Source(source_id(election_id, page.url), page.title, page.url, page.published,
                                  relevant_excerpt(page.text, queries), seed=True))
        else:
            report['unreadable'].append({'url': url, 'reason': 'seed page: no text on the page'})
    have = {s.url for s in sources}
    max_pages += len(sources)
    urls = {}
    for q in queries:
        for r in searcher(gateway, provider, q):
            urls.setdefault(r['url'], r)
    urls = {u: r for u, r in urls.items() if u not in have}
    report['candidates'] = len(urls)
    for url, r in urls.items():
        if len(sources) >= max_pages:
            break
        try:
            page = fetcher(url)
        except fetch_mod.FetchError as e:
            report['unreadable'].append({'url': url, 'reason': str(e)})
            continue
        if not page.text:
            report['unreadable'].append({'url': url, 'reason': 'no text on the page'})
            continue
        if page.url in have:
            continue
        have.add(page.url)
        sources.append(Source(source_id(election_id, page.url), page.title or r['title'], page.url, page.published,
                              relevant_excerpt(page.text, queries)))
    return sources, report
