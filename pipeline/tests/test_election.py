import datetime
import json
import shutil
import subprocess
from types import SimpleNamespace

import pytest

from pipeline import apply as A
from pipeline import fetch as F
from pipeline.election import ROOT, run_election
from pipeline.gateway import Gateway
from pipeline.gather import source_id
from pipeline.plan import cadence, count, plan

URL = 'https://example.gov.au/budget'
SID = source_id('qld', URL)
TEXT = 'The Budget has $5.7 billion for 6,500 homes.'
CFG = {'providers': {p: {s: f'{p}/{s}' for s in ('search', 'research', 'verify')} for p in ('claude', 'gemini', 'gpt')},
       'verifiers': {'claude': ['gemini', 'gpt']}, 'panel': {'min_verifiers': 2},
       'limits': {'unpriced_call_usd': 0.01, 'max_usd_per_run': 5.0, 'max_output_tokens': 100, 'timeout_seconds': 5, 'retries': 0}}


def gw(research, verdict='supported', cfg=CFG, cost=0.0):
    """research(messages) -> list of bullets the author model proposes for that cell."""
    def completion(model, messages, **kw):
        prov, stage = model.split('/')
        if stage == 'research':
            reply = json.dumps({'bullets': research(messages[-1]['content'])})
        else:
            reply = json.dumps({'verdict': verdict, 'reason': 'r'})
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=reply))])
    return Gateway(config=cfg, completion=completion, cost_fn=lambda completion_response: cost)


def searcher(gw, provider, q):
    return [{'url': URL, 'title': 'Budget'}]


def fetcher(url):
    return F.Fetched(url, 'Budget 2026', TEXT, '2026-06-23', False)


def housing_lnp_only(user):
    return [{'text': TEXT, 'claim_type': 'fact', 'source_ids': [SID]}] if 'Liberal National' in user and 'housing' in user else []


def run(g):
    return run_election(g, 'claude', 'qld', '2026-12-11', searcher=searcher, fetcher=fetcher)


def old():
    return json.loads((ROOT / 'data/claude/au/qld.json').read_text())


def test_verified_bullet_replaces_the_cell_and_brings_its_source():
    data, new_sources, report = run(gw(housing_lnp_only))
    cell = [b for b in data['bullets'] if (b['topic'], b['party']) == ('housing', 'lib')]
    assert [(b['id'], b['text'], b['source_ids']) for b in cell] == [('qld.housing.lib.1', TEXT, [SID])]
    assert new_sources[SID]['url'] == URL and SID in data['party_sources']['lib']
    assert data['updated_at'] == '2026-12-11' and 'Changed cells: 1' in report
    rest = lambda d: [b for b in d['bullets'] if (b['topic'], b['party']) != ('housing', 'lib')]
    assert rest(data) == rest(old())  # every other cell, polls included, is untouched


def test_nothing_verified_means_nothing_changes():
    for g in (gw(housing_lnp_only, verdict='not_supported'), gw(housing_lnp_only, cfg={**CFG, 'verifiers': {'claude': []}})):
        data, new_sources, report = run(g)
        assert data == old() and new_sources == {} and 'Changed cells: 0' in report and 'NOT verified' in report


def test_not_found_never_replaces_sourced_bullets():
    data, _, _ = run(gw(lambda user: []))
    assert data == old()


def test_budget_cap_stops_and_keeps_what_was_done():
    data, _, report = run(gw(housing_lnp_only, cfg={**CFG, 'limits': {**CFG['limits'], 'max_usd_per_run': 0.05}}, cost=0.01))
    assert 'cost cap' in report and data == old()


def test_output_passes_the_site_validator(tmp_path):
    data, new_sources, _ = run(gw(housing_lnp_only))
    out = tmp_path / 'out'
    out.mkdir()
    (out / 'qld.json').write_text(json.dumps(data))
    (out / 'new_sources.json').write_text(json.dumps(new_sources))
    repo = tmp_path / 'repo'
    for d in ('data', 'config', 'lang', 'schema', 'scripts'):
        shutil.copytree(ROOT / d, repo / d)
    (repo / 'node_modules').symlink_to(ROOT / 'node_modules')
    A.main(['--election', 'qld', '--from', str(out)], root=repo)
    keys = list(json.loads((repo / 'data/sources.json').read_text()))
    assert keys.index(SID) == max(n for n, k in enumerate(keys) if k.startswith('qld.') and k != SID) + 1
    if shutil.which('node') and (ROOT / 'node_modules').exists():
        r = subprocess.run(['node', 'scripts/validate.mjs'], cwd=repo, capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr


@pytest.mark.parametrize('bad', [{'nsw.x': {}}, {'qld.wiki2024': {}},
                                 {'qld.new': {'title': 't', 'url': 'javascript:x', 'published': None, 'retrieved_at': None, 'archived_url': None}}])
def test_apply_refuses_foreign_existing_or_odd_sources(bad):
    with pytest.raises(ValueError):
        A.merge_sources(json.loads((ROOT / 'data/sources.json').read_text()), bad, 'qld')


def test_plan_cadence_manual_runs_and_kill_switch():
    D = datetime.date
    cfgs = {'nsw': {'election_date': '2027-03-13'}, 'qld': {'election_date': '2028-10-28'}}
    assert cadence('2027-03-13', D(2027, 3, 13)) == cadence('2027-03-13', D(2027, 2, 27)) == 'weekly'     # no daily tier
    assert cadence('2027-03-13', D(2027, 2, 26)) == cadence('2027-03-13', D(2026, 12, 12)) == 'weekly'
    assert cadence('2027-03-13', D(2026, 12, 11)) == cadence('2027-03-13', D(2027, 3, 14)) == 'monthly'
    assert plan(cfgs, 'schedule', D(2027, 3, 3)) == []                      # Wednesday: NSW is weekly now, not daily
    assert plan(cfgs, 'schedule', D(2027, 3, 8)) == ['nsw']                 # the last Monday before polling day
    assert plan(cfgs, 'schedule', D(2027, 1, 11)) == ['nsw']                # second Monday: NSW weekly, QLD not
    assert plan(cfgs, 'schedule', D(2027, 1, 4)) == ['nsw', 'qld']          # first Monday: QLD monthly too
    assert plan(cfgs, 'schedule', D(2027, 1, 5)) == []
    assert plan(cfgs, 'workflow_dispatch', D(2027, 1, 5), only='qld') == ['qld']
    assert plan(cfgs, 'workflow_dispatch', D(2027, 1, 5), only='all', pause='qld') == ['nsw']
    assert plan(cfgs, 'schedule', D(2027, 1, 4), pause='nsw, qld') == []
    assert plan(cfgs, 'workflow_dispatch', D(2027, 1, 5), only='qld', pause='ALL') == []
    with pytest.raises(SystemExit):
        plan(cfgs, 'workflow_dispatch', D(2027, 1, 5), only='nope')
    assert count({'qld': cfgs['qld']}, D(2027, 1, 1), 365) == {'qld': 12}
    assert count({'nsw': cfgs['nsw']}, D(2027, 2, 27), 15) == {'nsw': 2}     # Mondays 1 and 8 March


def test_one_nation_party_id_is_not_a_boolean():
    from pipeline.config import election, load_yaml
    assert 'on' in election('qld')['parties'] and load_yaml('a: true\nb: on\nc: no') == {'a': True, 'b': 'on', 'c': 'no'}


def test_no_panel_mode_publishes_and_says_unverified():
    cfg = {**CFG, 'verifiers': {'claude': []}, 'panel': {'min_verifiers': 0}}
    data, new_sources, report = run(gw(housing_lnp_only, cfg=cfg))
    assert [b['text'] for b in data['bullets'] if (b['topic'], b['party']) == ('housing', 'lib')] == [TEXT]
    assert 'accepted unverified: no verifier panel' in report and 'this review is the only check' in report


def test_apply_drops_translations_only_for_bullets_that_are_gone(tmp_path):
    for code, body in (('en', {'strings': {}, 'bullets': {'nsw.a.b.2': 'x'}}),
                       ('it', {'strings': {'s': 'x'}, 'bullets': {'nsw.a.b.1': {'text': 'uno'}, 'nsw.a.b.2': {'text': 'due'}}}),
                       ('mt', {'strings': {}, 'bullets': {'nsw.a.b.1': {'text': 'wieħed'}}})):
        (tmp_path / 'lang' / code).mkdir(parents=True)
        (tmp_path / 'lang' / code / 'nsw.json').write_text(json.dumps(body, indent=2, ensure_ascii=False) + '\n')
    before = (tmp_path / 'lang/mt/nsw.json').read_bytes()
    A.drop_stale_translations(tmp_path, 'nsw', {'nsw.a.b.1'})
    assert json.loads((tmp_path / 'lang/it/nsw.json').read_text()) == {'strings': {'s': 'x'}, 'bullets': {'nsw.a.b.1': {'text': 'uno'}}}
    assert (tmp_path / 'lang/mt/nsw.json').read_bytes() == before
    assert 'nsw.a.b.2' in (tmp_path / 'lang/en/nsw.json').read_text()


def gw_compare(same, why='w'):
    """The author proposes TEXT for LNP housing; the compare stage answers `same` (or raises if same is an Exception)."""
    cfg = {**CFG, 'providers': {**CFG['providers'], 'claude': {**CFG['providers']['claude'], 'compare': 'claude/compare'}}}
    seen = []
    def completion(model, messages, **kw):
        stage = model.split('/')[1]
        if stage == 'compare':
            seen.append(json.loads(messages[-1]['content']))
            if isinstance(same, Exception):
                raise same
            reply = json.dumps({'same': same, 'why': why})
        elif stage == 'research':
            reply = json.dumps({'bullets': housing_lnp_only(messages[-1]['content'])})
        else:
            reply = json.dumps({'verdict': 'supported', 'reason': 'r'})
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=reply))])
    g = Gateway(config=cfg, completion=completion, cost_fn=lambda completion_response: 0.0)
    g.seen = seen
    return g


def test_new_bullets_that_say_the_same_keep_the_old_ones():
    g = gw_compare(True, 'same budget and homes')
    data, new_sources, report = run(g)
    assert data == old() and new_sources == {} and 'Changed cells: 0' in report
    assert 'Previous bullets kept: the verified new ones say the same (same budget and homes)' in report
    assert len(g.seen) == 1 and g.seen[0]['new'] == [TEXT] and g.seen[0]['old'] and g.seen[0]['party'] == 'Liberal National Party'


@pytest.mark.parametrize('answer', [False, 'yes', RuntimeError('provider down')])
def test_anything_but_a_clear_same_publishes_the_new_bullets(answer):
    data, _, report = run(gw_compare(answer))
    cell = [b for b in data['bullets'] if (b['topic'], b['party']) == ('housing', 'lib')]
    assert [b['text'] for b in cell] == [TEXT] and 'Changed cells: 1' in report and 'Compared with the previous bullets: new or changed' in report


def test_every_author_has_a_compare_model_the_gateway_accepts():
    import yaml
    cfg = yaml.safe_load((ROOT / 'pipeline/models.yaml').read_text())
    g = Gateway(config=cfg, completion=None)
    for author in cfg['verifiers']:
        assert g.model_for(author, 'compare')
