"""Search, then read: turn queries into Sources for extract.run_cell.

The model never sees a URL it was merely told about: each candidate is fetched by fetch.py, and the text that
comes back is what extraction and the grounding checks work from.
"""
import hashlib

from . import fetch as fetch_mod
from .extract import Source
from .search import search as search_fn

EXCERPT_CHARS = 8000  # per page sent to the model


def source_id(election_id, url):
    return f'{election_id}.{hashlib.sha1(url.encode()).hexdigest()[:8]}'


def gather(gateway, provider, election_id, queries, max_pages=6, searcher=search_fn, fetcher=fetch_mod.fetch):
    """Returns (sources, report). Pages that cannot be read are listed in the report, never silently dropped."""
    report = {'queries': list(queries), 'candidates': 0, 'unreadable': []}
    urls = {}
    for q in queries:
        for r in searcher(gateway, provider, q):
            urls.setdefault(r['url'], r)
    report['candidates'] = len(urls)
    sources = []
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
        sources.append(Source(source_id(election_id, page.url), page.title or r['title'], page.url, page.published,
                              page.text[:EXCERPT_CHARS]))
    return sources, report
