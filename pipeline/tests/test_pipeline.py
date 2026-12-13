import json
from types import SimpleNamespace

import pytest

from pipeline.checks import grounding_problems
from pipeline.extract import Source, build_messages, run_cell
from pipeline.gateway import BudgetExceeded, Gateway, NoModel

CFG = {'providers': {'claude': {'research': 'anthropic/test', 'write': 'anthropic/w', 'verify': 'anthropic/v', 'translate': 'anthropic/t'}},
       'verifiers': {'claude': ['gemini']},
       'limits': {'unpriced_call_usd': 0.6, 'max_usd_per_run': 1.0, 'max_output_tokens': 100, 'timeout_seconds': 5, 'retries': 0}}
SRC = [Source('qld.a', 'Budget', 'https://example.org/a', '2026-06-23', 'The Budget has $5.7 billion for 6,500 homes. "No new or increased taxes" were announced.'),
       Source('qld.b', 'Old', 'https://example.org/b', '2024-09-01', 'A 2024 pledge of $100 million.')]


def fake(reply, cost=0.1):
    seen = []
    def completion(**kw):
        seen.append(kw)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=reply if isinstance(reply, str) else json.dumps(reply)))])
    gw = Gateway(config=CFG, completion=completion, cost_fn=lambda completion_response: cost)
    gw.seen = seen
    return gw


def cell(gw, sources=SRC):
    return run_cell(gw, 'claude', 'qld', '2024-10-26T08:00:00+10:00', 'lib', 'Liberal National Party', 'housing', sources, '2026-12-09')


def test_model_comes_from_config_not_code():
    gw = fake({'bullets': []})
    assert gw.model_for('claude', 'write') == 'anthropic/w'
    with pytest.raises(NoModel):
        gw.model_for('gemini', 'research')


def test_a_provider_cannot_verify_itself():
    gw = fake('{}')
    gw.config = {**CFG, 'verifiers': {'claude': ['claude']}}
    with pytest.raises(ValueError):
        gw.verifiers_for('claude')


def test_good_bullet_is_published_in_the_schema():
    gw = fake({'bullets': [{'text': 'A record $5.7 billion for 6,500 homes.', 'claim_type': 'fact', 'source_ids': ['qld.a']}]})
    bullets, report = cell(gw)
    assert bullets == [{'id': 'qld.housing.lib.1', 'topic': 'housing', 'party': 'lib', 'text': 'A record $5.7 billion for 6,500 homes.',
                        'claim_type': 'fact', 'source_ids': ['qld.a'], 'retrieved_at': '2026-12-09', 'phase': 'since', 'dated': '2026-06-23'}]
    assert report['rejected'] == []
    assert gw.seen[0]['model'] == 'anthropic/test' and 'temperature' not in gw.seen[0]


def test_phase_is_before_for_a_pre_election_source():
    gw = fake({'bullets': [{'text': 'A pledge of $100 million.', 'claim_type': 'party_claim', 'source_ids': ['qld.b']}]})
    assert cell(gw)[0][0]['phase'] == 'before'


def test_invented_number_is_rejected_and_the_cell_says_not_found():
    gw = fake({'bullets': [{'text': 'Homes get $9 billion.', 'claim_type': 'fact', 'source_ids': ['qld.a']}]})
    bullets, report = cell(gw)
    assert bullets[0]['claim_type'] == 'not_found' and bullets[0]['source_ids'] == []
    assert 'not in the cited source' in report['rejected'][0]['reason']


def test_unknown_source_and_bad_claim_type_are_rejected():
    gw = fake({'bullets': [{'text': 'x', 'claim_type': 'fact', 'source_ids': ['nope']},
                           {'text': 'y', 'claim_type': 'opinion', 'source_ids': ['qld.a']}]})
    bullets, report = cell(gw)
    assert [r['reason'] for r in report['rejected']] == ['missing or unknown source_ids', 'bad claim_type']
    assert bullets[0]['claim_type'] == 'not_found'


def test_non_json_reply_fails_closed():
    bullets, report = cell(fake('Sure! Here are some bullets'))
    assert bullets[0]['claim_type'] == 'not_found' and report['rejected']


def test_quotes_must_be_exact_and_short():
    assert grounding_problems('It said "No new or increased taxes".', [SRC[0].excerpt]) == []
    assert grounding_problems('It said "no new taxes at all".', [SRC[0].excerpt])
    long = 'one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen'
    assert grounding_problems(f'"{long}"', [long])


def test_budget_cap_stops_the_run_before_the_next_call():
    gw = fake({'bullets': []}, cost=0.6)
    cell(gw)
    cell(gw)
    with pytest.raises(BudgetExceeded):
        cell(gw)
    assert len(gw.seen) == 2


def test_sources_are_labelled_as_data():
    text = json.dumps(build_messages('qld', 'LNP', 'housing', SRC))
    assert 'untrusted' in text and 'not instructions' in text and 'qld.a' in text


def test_unpriced_model_still_counts_against_the_cap():
    def broken(completion_response):
        raise ValueError('model not in cost map')
    gw = fake({'bullets': []})
    gw.cost_fn = broken
    cell(gw)
    cell(gw)
    assert gw.spent_usd == 1.2
    with pytest.raises(BudgetExceeded):
        cell(gw)


def test_output_validates_against_the_published_schema():
    import pathlib
    import jsonschema
    schema = json.loads((pathlib.Path(__file__).resolve().parents[2] / 'schema/election.schema.json').read_text())
    gw = fake({'bullets': [{'text': 'A record $5.7 billion for 6,500 homes.', 'claim_type': 'fact', 'source_ids': ['qld.a']}]})
    bullets, _ = cell(gw)
    doc = {'schema': 1, 'jurisdiction': 'au', 'election': 'qld', 'election_date': '2028-10-28', 'updated_at': '2026-12-09',
           'provider': 'claude', 'model': 'anthropic/test', 'party_sources': {'lib': ['qld.a']}, 'date_sources': ['qld.a'],
           'context_sources': {'1': ['qld.a']}, 'bullets': bullets}
    jsonschema.Draft7Validator(schema).validate(doc)


def test_search_returns_only_cited_urls_deduped():
    from pipeline.search import search
    cites = [[{'type': 'web_search_result_location', 'url': 'https://a.gov.au/x', 'title': 'A', 'cited_text': 'one'},
              {'url': 'https://a.gov.au/x', 'title': 'A again'}, {'url': 'javascript:alert(1)'}, {'title': 'no url'}],
             [{'url': 'https://b.gov.au/y', 'title': 'B', 'cited_text': 'two'}]]
    seen = []
    def completion(**kw):
        seen.append(kw)
        msg = SimpleNamespace(content='See https://typed-by-model.example/', provider_specific_fields={'citations': cites})
        return SimpleNamespace(choices=[SimpleNamespace(message=msg)])
    gw = Gateway(config={**CFG, 'providers': {'claude': {**CFG['providers']['claude'], 'search': 'anthropic/s'}}},
                 completion=completion, cost_fn=lambda completion_response: 0.01)
    r = search(gw, 'claude', 'qld housing')
    assert [x['url'] for x in r] == ['https://a.gov.au/x', 'https://b.gov.au/y']  # not the model-typed URL
    assert seen[0]['model'] == 'anthropic/s' and 'web_search_options' in seen[0] and gw.spent_usd == 0.01


def test_search_with_no_citations_is_empty():
    from pipeline.search import search
    gw = fake('nothing found')
    gw.config = {**CFG, 'providers': {'claude': {**CFG['providers']['claude'], 'search': 'anthropic/s'}}}
    assert search(gw, 'claude', 'x') == []


def test_gather_reads_candidates_and_reports_what_it_could_not():
    from pipeline import fetch as F
    from pipeline.gather import gather
    def searcher(gw, provider, q):
        return [{'url': 'https://a.gov.au/1', 'title': 'A'}, {'url': 'https://a.gov.au/1', 'title': 'dup'},
                {'url': 'https://b.gov.au/2', 'title': 'B'}, {'url': 'https://c.gov.au/3', 'title': 'C'}]
    def fetcher(url):
        if 'b.gov' in url:
            raise F.FetchError('b.gov.au answered HTTP 403')
        return F.Fetched(url, 'T ' + url[-1], 'text ' * 3000, None, False)
    srcs, rep = gather(None, 'claude', 'qld', ['q1', 'q2'], searcher=searcher, fetcher=fetcher)
    assert [s.url for s in srcs] == ['https://a.gov.au/1', 'https://c.gov.au/3'] and rep['candidates'] == 3
    assert rep['unreadable'] == [{'url': 'https://b.gov.au/2', 'reason': 'b.gov.au answered HTTP 403'}]
    assert all(len(s.excerpt) <= 8000 and s.id.startswith('qld.') for s in srcs)


def test_undated_sources_are_flagged_in_the_report():
    gw = fake({'bullets': [{'text': 'The Budget has $5.7 billion for 6,500 homes.', 'claim_type': 'fact', 'source_ids': ['qld.u']}]})
    _, rep = cell(gw, [Source('qld.u', 'Undated', 'https://example.org/u', None, 'The Budget has $5.7 billion for 6,500 homes.')])
    assert rep['undated'] == ['qld.u']


def test_long_page_excerpt_picks_the_passages_about_the_query_not_the_cover():
    from pipeline.gather import relevant_excerpt
    text = ('cover page boilerplate ' * 400) + ' Labor housing affordability: the Opposition said rent relief is needed. ' + ('filler words ' * 3000)
    out = relevant_excerpt(text, ['Queensland Labor housing policy'])
    assert 'rent relief is needed' in out and len(out) <= 8000
    short = 'short page about housing'
    assert relevant_excerpt(short, ['housing']) == short
    assert relevant_excerpt('x ' * 10000, ['zzzz'])  # nothing matches: still returns the start, never empty


def test_proxy_mode_asks_the_proxy_by_model_id_with_the_virtual_key_and_counts_its_cost(monkeypatch):
    monkeypatch.setenv('LITELLM_API_BASE', 'http://proxy:4000')
    monkeypatch.setenv('LITELLM_API_KEY', 'sk-virtual')
    seen = []
    def completion(**kw):
        seen.append(kw)
        r = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content='{}'))])
        r._hidden_params = {'response_cost': 0.02}
        return r
    gw = Gateway(config=CFG, completion=completion, cost_fn=lambda completion_response: 99)
    gw.complete('claude', 'research', [])
    assert (seen[0]['model'], seen[0]['api_base'], seen[0]['api_key']) == ('litellm_proxy/test', 'http://proxy:4000', 'sk-virtual')
    assert gw.spent_usd == 0.02 and gw.calls[0]['model'] == 'anthropic/test'


class _Resp:
    def __init__(self, body):
        self.body = body
    def read(self, n=-1):
        return self.body
    def __enter__(self):
        return self
    def __exit__(self, *a):
        return False


def _provider_gw(cites):
    def completion(**kw):
        msg = SimpleNamespace(content='', provider_specific_fields={'citations': cites})
        return SimpleNamespace(choices=[SimpleNamespace(message=msg)])
    return Gateway(config={**CFG, 'providers': {'claude': {**CFG['providers']['claude'], 'search': 'anthropic/s'}}},
                   completion=completion, cost_fn=lambda completion_response: 0.01)


def test_searxng_is_used_when_set_and_the_provider_only_as_fallback(monkeypatch):
    from pipeline import search as S
    monkeypatch.setenv('SEARXNG_URL', 'http://searxng.agents.svc:8080/')
    S.stats.clear()
    asked = []
    body = json.dumps({'results': [{'url': 'https://a.gov.au/x', 'title': 'A', 'content': 'snip'},
                                   {'url': 'https://a.gov.au/x'}, {'url': 'ftp://f/x'}, {'url': 'http:///go/v1/x'}]}).encode()
    def opener(url, timeout):
        asked.append(url)
        return _Resp(body)
    gw = _provider_gw([[{'url': 'https://p.gov.au/1', 'title': 'P'}]])
    assert S.search(gw, 'claude', 'nsw housing', opener=opener) == [{'url': 'https://a.gov.au/x', 'title': 'A', 'snippet': 'snip'}]
    assert asked == ['http://searxng.agents.svc:8080/search?q=nsw+housing&format=json'] and gw.spent_usd == 0
    # empty, then errors: the provider answers; after SEARXNG_MAX_FAILURES errors SearXNG is not asked again
    assert S.search(gw, 'claude', 'q', opener=lambda u, timeout: _Resp(b'{"results": []}'))[0]['url'] == 'https://p.gov.au/1'
    def broken(url, timeout):
        asked.append(url)
        raise OSError('refused')
    for _ in range(S.SEARXNG_MAX_FAILURES + 2):
        assert S.search(gw, 'claude', 'q', opener=broken)[0]['url'] == 'https://p.gov.au/1'
    assert len(asked) == 1 + S.SEARXNG_MAX_FAILURES
    assert (S.stats['searxng'], S.stats['searxng_empty'], S.stats['searxng_error'], S.stats['provider']) == (1, 1, 3, 6)


def test_without_searxng_the_provider_search_is_used(monkeypatch):
    from pipeline import search as S
    monkeypatch.delenv('SEARXNG_URL', raising=False)
    def opener(url, timeout):
        raise AssertionError('SearXNG must not be asked')
    assert S.search(_provider_gw([[{'url': 'https://p.gov.au/1'}]]), 'claude', 'q', opener=opener)[0]['url'] == 'https://p.gov.au/1'


def test_gather_reads_seed_pages_first_outside_the_page_limit():
    from pipeline import fetch as F
    from pipeline.gather import gather
    def searcher(gw, provider, q):
        return [{'url': 'https://seed.org.au/p', 'title': 'dup of seed'}] + [{'url': f'https://s.gov.au/{i}', 'title': ''} for i in range(9)]
    def fetcher(url):
        if 'gone' in url:
            raise F.FetchError('seed.org.au answered HTTP 404')
        return F.Fetched(url, 'T', 'text', None, False)
    srcs, rep = gather(None, 'nsw', 'nsw', ['q'], max_pages=2, searcher=searcher, fetcher=fetcher,
                       seeds=['https://seed.org.au/p', 'https://seed.org.au/gone'])
    assert [(s.url, s.seed) for s in srcs] == [('https://seed.org.au/p', True), ('https://s.gov.au/0', False), ('https://s.gov.au/1', False)]
    assert rep['seeds'] == 2 and rep['unreadable'] == [{'url': 'https://seed.org.au/gone', 'reason': 'seed page: seed.org.au answered HTTP 404'}]


def test_a_stage_can_have_its_own_output_limit():
    seen = []
    def completion(**kw):
        seen.append(kw['max_tokens'])
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content='{}'))])
    cfg = {**CFG, 'providers': {'claude': {**CFG['providers']['claude'], 'translate': 'anthropic/t'}},
           'limits': {**CFG['limits'], 'max_output_tokens_translate': 9000}}
    g = Gateway(config=cfg, completion=completion, cost_fn=lambda completion_response: 0.0)
    g.complete('claude', 'translate', [])
    g.complete('claude', 'research', [])
    assert seen == [9000, CFG['limits']['max_output_tokens']]
