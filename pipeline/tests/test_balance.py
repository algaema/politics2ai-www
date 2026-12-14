from pipeline.balance import flags, party_stats, report, wording_findings


def b(i, party, text, kind='party_claim', topic='energy', src=('s1',), dated='2026-11-01'):
    return {'id': i, 'party': party, 'topic': topic, 'text': text, 'claim_type': kind, 'source_ids': list(src), 'dated': dated}


SOURCES = {'s1': {'url': 'https://www.nsw.gov.au/x'}, 's2': {'url': 'https://example.org/y'}}


def test_party_stats_counts_claims_sources_and_verbs():
    s = party_stats([b('a', 'lab', 'Labor says it will build 10 homes.'), b('n', 'lab', 'No policy found.', 'not_found', src=()),
                     b('c', 'lab', 'The government cut fees by 5%.', 'fact', src=('s1', 's2'), dated=None)], SOURCES, ['energy'])
    assert s['bullets'] == 2 and s['not_found'] == 1 and s['sources'] == 1.5 and s['domains'] == 2
    assert s['gov_share'] == round(2 / 3, 2) and s['undated'] == 0.5 and s['fact_share'] == 0.5 and s['verbs']['says'] == 1


def test_loaded_words_are_found_outside_quotes_but_not_in_names_or_quotes():
    found = wording_findings([b('x', 'lib', 'The Coalition claims that its controversial plan works.'),
                              b('y', 'grn', 'The Greens propose changes to the Pharmaceutical Benefits Scheme.'),
                              b('z', 'on', 'One Nation says the plan is "a reckless failure".'),
                              b('w', 'on', 'One Nation says $3bn is lost to fraudulent claims.')])
    assert {(i, w) for i, w in found} == {('x', 'loaded word "claims that"'), ('x', 'loaded word "controversial"')}


def test_a_slogan_party_claim_is_flagged_but_a_fact_is_not():
    found = wording_findings([b('s', 'grn', 'Scrap the public sector wages cap.'),
                              b('f', 'lab', 'The government opened the line in 2025.', 'fact')])
    assert [i for i, _ in found] == ['s']


def test_flags_a_party_far_from_the_others_median():
    base = {'bullets': 10, 'words': 40, 'sources': 1.2, 'topics': 6, 'domains': 4, 'verbs': {'says': 5, 'proposes': 5}}
    stats = {'a': dict(base), 'b': dict(base), 'c': dict(base), 'd': {**base, 'bullets': 3, 'verbs': {'says': 0, 'proposes': 3}}}
    out = flags(stats)
    assert any(f.startswith('d: bullets 3') for f in out) and any(f.startswith('d: "says"') for f in out)
    assert not any(f.startswith(('a:', 'b:', 'c:')) for f in out)


def test_report_reads_party_codes_as_text_and_skips_missing_elections(tmp_path):
    (tmp_path / 'config/elections').mkdir(parents=True)
    (tmp_path / 'data').mkdir()
    (tmp_path / 'config/elections/x.yaml').write_text('parties: [lab, on]\n')   # plain YAML would read "on" as true
    (tmp_path / 'data/sources.json').write_text('{"s1": {"url": "https://a.org"}}')
    r = report('x', {'bullets': [b('1', 'on', 'One Nation says X.')]}, tmp_path)
    assert '| on | 1 |' in r and 'True' not in r
    assert report('x', None, tmp_path) is None
