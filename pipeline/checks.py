"""Deterministic checks, run before any model verifies anything. No AI here."""
import re

NUMBER = re.compile(r'\$?\d[\d,]*(?:\.\d+)?%?')
QUOTE = re.compile(r'["“]([^"”]+)["”]')
MAX_QUOTE_WORDS = 15


def _digits(token):
    return re.sub(r'[^\d.]', '', token).rstrip('.')


def grounding_problems(text, excerpts):
    """Problems with one bullet, given the source excerpts it cites. Empty list means it passed.

    Every number must appear in a cited excerpt (the figure may be written differently, so only digits are
    compared), and no quotation may be longer than 15 words.
    """
    source = ' '.join(excerpts)
    seen = {_digits(m) for m in NUMBER.findall(source)}
    problems = []
    for token in NUMBER.findall(text):
        d = _digits(token)
        if d and d not in seen:
            problems.append(f'number {token!r} is not in the cited source')
    for quote in QUOTE.findall(text):
        if len(quote.split()) > MAX_QUOTE_WORDS:
            problems.append(f'quotation is over {MAX_QUOTE_WORDS} words')
        elif quote.lower() not in source.lower():
            problems.append(f'quotation {quote!r} is not in the cited source')
    return problems
