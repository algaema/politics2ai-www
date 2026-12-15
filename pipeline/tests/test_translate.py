import json
from types import SimpleNamespace

import pytest

from pipeline import apply as A
from pipeline import translate as T
from pipeline.gateway import Gateway
from pipeline.lang import english_strings, last_updated, src_hash

CFG = {'providers': {'claude': {'translate': 'anthropic/t'}}, 'verifiers': {}, 'panel': {'min_verifiers': 0},
       'limits': {'unpriced_call_usd': 0.01, 'max_usd_per_run': 5.0, 'max_output_tokens': 100, 'timeout_seconds': 5, 'retries': 0}}
EN_B1, EN_B2 = 'The Budget has $5.7 billion for 6,500 homes.', 'No policy was found in the sources read.'
EN_SUB = 'Every point has a source. Last updated 3 Dec 2026.'
DATA = {'election': 'qld', 'provider': 'claude', 'updated_at': '2026-12-12',
        'bullets': [{'id': 'qld.housing.lab.1', 'text': EN_B1}, {'id': 'qld.housing.lib.1', 'text': EN_B2}]}


def make_root(tmp_path, it_bullets=None):
    (tmp_path / 'config').mkdir()
    (tmp_path / 'config/languages.json').write_text(json.dumps(
        [{'code': 'en', 'label': 'English', 'bcp47': 'en'}, {'code': 'it', 'label': 'Italiano', 'bcp47': 'it'},
         {'code': 'ja', 'label': '日本語', 'bcp47': 'ja'}]))
    for code, body in (('en', {'strings': {'sub': EN_SUB, 'title': 'Queensland'}}),
                       ('it', {'strings': {'title': {'text': 'Queensland', 'src_hash': src_hash('Queensland')}}, 'bullets': it_bullets or {}}),
                       ('ja', {'strings': {}, 'bullets': {}})):
        (tmp_path / 'lang' / code).mkdir(parents=True)
        (tmp_path / 'lang' / code / 'qld.json').write_text(json.dumps(body, ensure_ascii=False, indent=2) + '\n')
    return tmp_path


def gw(reply, cfg=CFG):
    """reply(code, items) -> the model's text; items is {key: English}."""
    calls = []
    def completion(model, messages, **kw):
        user = json.loads(messages[-1]['content'])['items']
        calls.append((messages[0]['content'], user))
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=reply(messages[0]['content'], user)))])
    g = Gateway(config=cfg, completion=completion, cost_fn=lambda completion_response: 0.001)
    g.seen = calls
    return g


def fake(system, items):
    tag = 'IT' if 'Italiano' in system else 'JA'
    return json.dumps({'items': {k: f'[{tag}] {v}' for k, v in items.items()}}, ensure_ascii=False)


def test_digits_and_problem():
    assert T.problem('A $11.9 billion plan in 2026.', '119億ドルの計画（2026年）。') is None   # 119 holds 1, 1, 9
    assert T.problem('A $11.9 billion plan', 'خطة بقيمة ١١٫٩ مليار') is None                  # Arabic-Indic digits
    assert 'number' in T.problem('Costs $5.7 billion', 'Costa molto')
    assert T.problem('x', '  ') == 'empty' and 'longer' in T.problem('Short.', 'x' * 200)


def test_only_missing_or_stale_items_are_translated(tmp_path):
    root = make_root(tmp_path, {'qld.housing.lab.1': {'text': 'ok', 'src_hash': src_hash(EN_B1)},
                                'qld.housing.lib.1': {'text': 'old', 'src_hash': 'stale0000000'}})
    g = gw(fake)
    out, lines = T.translate_election(g, 'claude', 'qld', DATA, root)
    assert set(out['it']['bullets']) == {'qld.housing.lib.1'} and set(out['it']['strings']) == {'sub'}   # title is current
    assert set(out['ja']['bullets']) == {'qld.housing.lab.1', 'qld.housing.lib.1'} and set(out['ja']['strings']) == {'sub', 'title'}
    assert out['it']['strings']['sub']['text'] == '[IT] Every point has a source. Last updated 12 Dec 2026.'   # the date follows updated_at
    assert out['it']['strings']['sub']['src_hash'] == src_hash('Every point has a source. Last updated 12 Dec 2026.')
    assert all('Italiano' in s or '日本語' in s for s, _ in g.seen) and '2 refused' not in '\n'.join(lines)
    out2, _ = T.translate_election(gw(fake), 'claude', 'qld', DATA, root, only='it')
    assert set(out2) == {'it'}


def test_nothing_to_do_when_everything_is_current(tmp_path):
    root = make_root(tmp_path)
    es = english_strings(root, 'qld', DATA['updated_at'])
    cur = {b['id']: {'text': 't', 'src_hash': src_hash(b['text'])} for b in DATA['bullets']}
    for code in ('it', 'ja'):
        (root / 'lang' / code / 'qld.json').write_text(json.dumps(
            {'strings': {k: {'text': 't', 'src_hash': src_hash(v)} for k, v in es.items()}, 'bullets': cur}))
    g = gw(fake)
    out, lines = T.translate_election(g, 'claude', 'qld', DATA, root)
    assert out == {} and g.seen == [] and 'Nothing to translate' in '\n'.join(lines)


def test_fenced_reply_is_read_and_a_bad_item_is_retried_then_refused(tmp_path):
    root = make_root(tmp_path)
    attempts = {}
    def reply(system, items):
        if 'Italiano' in system:
            return '```json\n' + fake(system, items) + '\n```'
        out = {k: f'JA {v}' for k, v in items.items()}
        for k in items:
            if k == 'b:qld.housing.lab.1':
                attempts[k] = attempts.get(k, 0) + 1
                out[k] = 'dropped the number'      # never right
            if k == 'b:qld.housing.lib.1' and attempts.get('lab-seen') is None:
                attempts['lab-seen'] = 1
                out.pop(k)                         # missing the first time only
        return json.dumps({'items': out}, ensure_ascii=False)
    out, lines = T.translate_election(gw(reply), 'claude', 'qld', DATA, root)
    assert 'qld.housing.lib.1' in out['it']['bullets'] and 'qld.housing.lab.1' in out['it']['bullets']
    assert 'qld.housing.lab.1' not in out['ja']['bullets'] and 'qld.housing.lib.1' in out['ja']['bullets']
    assert attempts['b:qld.housing.lab.1'] == 2
    assert 'kept in English: b:qld.housing.lab.1 (a number from the English is missing)' in '\n'.join(lines)


def test_budget_cap_and_provider_errors_keep_the_other_languages(tmp_path):
    root = make_root(tmp_path)
    def reply(system, items):
        if 'Italiano' in system:
            raise TimeoutError('slow')
        return fake(system, items)
    out, lines = T.translate_election(gw(reply), 'claude', 'qld', DATA, root, workers=1)
    assert set(out) == {'ja'} and 'TimeoutError error' in '\n'.join(lines)
    capped = {**CFG, 'limits': {**CFG['limits'], 'max_usd_per_run': 0.0}}
    out, lines = T.translate_election(gw(fake, capped), 'claude', 'qld', DATA, root, workers=1)
    assert out == {} and 'Stopped at the cost cap' in '\n'.join(lines)


def test_apply_merges_checked_translations_and_the_english_date(tmp_path):
    root = make_root(tmp_path, {'qld.housing.lab.1': {'text': 'old', 'src_hash': 'stale0000000'}})
    src = tmp_path / 'out' / 'translations'
    src.mkdir(parents=True)
    es = english_strings(root, 'qld', DATA['updated_at'])
    good = {'bullets': {'qld.housing.lab.1': {'text': 'nuovo $5.7 miliardi', 'src_hash': src_hash(EN_B1)},
                        'qld.housing.lib.1': {'text': 'made from other English', 'src_hash': 'other0000000'}},
            'strings': {'sub': {'text': 'Ogni punto. Ultimo aggiornamento 12 dic 2026.', 'src_hash': src_hash(es['sub'])}}}
    (src / 'it.json').write_text(json.dumps(good))
    A.sync_english_date(root, 'qld', DATA['updated_at'])
    A.merge_translations(root, 'qld', DATA, src)
    en = json.loads((root / 'lang/en/qld.json').read_text())['strings']
    it = json.loads((root / 'lang/it/qld.json').read_text())
    assert en['sub'] == f'Every point has a source. {last_updated("2026-12-12")}' and en['title'] == 'Queensland'
    assert list(it['bullets']) == ['qld.housing.lab.1'] and it['bullets']['qld.housing.lab.1']['text'] == 'nuovo $5.7 miliardi'
    assert it['strings']['sub']['text'].startswith('Ogni punto') and 'title' in it['strings']
    for name, body in (('xx.json', good), ('it.json', {'bullets': {'qld.nope.1': {'text': 't', 'src_hash': 'x'}}})):
        (src / name).write_text(json.dumps(body))
        with pytest.raises(SystemExit):
            A.merge_translations(root, 'qld', DATA, src)
        (src / name).unlink()
        (src / 'it.json').write_text(json.dumps(good))


def test_numbers_may_be_written_as_words_only_where_that_is_normal():
    assert T.problem('Above 10,000 tonnes CO2e a year.', 'Over 10 000 tonnes of carbon dioxide equivalent a year.') is None
    assert T.problem('More than 1 billion litres.', 'أكثر من مليار لتر.') is None
    assert 'number' in T.problem('Above 10,000 tonnes.', 'Above tonnes.')
    assert 'number' in T.problem('A $2 billion fund.', 'A fund of billions.')
    assert 'number' in T.problem('From 2027 to 2030.', 'Da 2027.')


def test_script_check_catches_a_reply_in_the_wrong_language(tmp_path):
    root = make_root(tmp_path)
    ar = ' '.join(['الموازنة تتضمن مبلغا كبيرا للإسكان في الولاية'] * 12)
    (root / 'lang/it/qld.json').write_text(json.dumps({'strings': {'t': {'text': ar, 'src_hash': 'x'}}, 'bullets': {}}))
    prof = T.profile(root, 'it')
    assert prof['dominant'] == 'ARABIC' and prof['allowed'] >= {'ARABIC', 'LATIN'} and not prof['cjk']
    assert T.problem('Housing money.', 'الموازنة للإسكان', prof) is None
    assert 'another script' in T.problem('Housing money.', 'الموازنة للإسكان サウス', prof)
    assert 'script' in T.problem('Housing money.', 'Housing money in English.', prof)
    assert T.profile(root, 'ja') is None   # too little text to learn from


def test_placeholders_must_survive():
    assert T.problem('Move {p} earlier', 'Sposta {p} prima') is None
    assert 'placeholder' in T.problem('Said since the {d} election', 'Detto dalle elezioni del {data}')


def test_ui_strings_missing_or_changed_are_translated_and_written_in_english_order(tmp_path):
    root = make_root(tmp_path)
    en = {'share': 'Copy link', 'since': 'Said since the {d} election', 'aiNotice': 'AI-generated content.'}
    (root / 'lang/en/ui.json').write_text(json.dumps(en))
    (root / 'lang/it/ui.json').write_text(json.dumps({'aiNotice': 'vecchio', 'share': 'Copia'}))
    (root / 'lang/ja/ui.json').write_text(json.dumps({'aiNotice': '古い'}))
    # aiNotice changed since it was translated; share did not
    (root / 'lang/ui-src.json').write_text(json.dumps({'aiNotice': 'stale0000000', 'share': src_hash('Copy link')}))
    g = gw(fake)
    lines = T.translate_ui(g, 'claude', root)
    it = json.loads((root / 'lang/it/ui.json').read_text())
    assert list(it) == ['share', 'since', 'aiNotice']
    assert it['share'] == 'Copia' and it['since'] == '[IT] Said since the {d} election' and it['aiNotice'] == '[IT] AI-generated content.'
    assert json.loads((root / 'lang/ja/ui.json').read_text())['share'] == '[JA] Copy link'
    assert 'interface text' in g.seen[0][0]
    assert json.loads((root / 'lang/ui-src.json').read_text()) == {k: src_hash(v) for k, v in en.items()}
    assert any('Italiano (it): 2 of 2' in l for l in lines)
    g2 = gw(fake)
    T.translate_ui(g2, 'claude', root)
    assert g2.seen == []   # everything current now


def test_ui_string_a_language_refused_keeps_its_old_hash(tmp_path):
    root = make_root(tmp_path)
    (root / 'lang/en/ui.json').write_text(json.dumps({'since': 'Said since the {d} election'}))
    for c in ('it', 'ja'):
        (root / 'lang' / c / 'ui.json').write_text(json.dumps({'since': 'old'}))
    (root / 'lang/ui-src.json').write_text(json.dumps({'since': 'stale0000000'}))
    T.translate_ui(gw(lambda s, items: json.dumps({'items': {k: 'no placeholder' for k in items}})), 'claude', root)
    assert json.loads((root / 'lang/ui-src.json').read_text()) == {'since': 'stale0000000'}
    assert json.loads((root / 'lang/it/ui.json').read_text()) == {'since': 'old'}


def test_election_names_and_notes_become_ui_strings_and_are_translated(tmp_path):
    root = make_root(tmp_path)
    (root / 'config/elections').mkdir()
    (root / 'config/elections/nsw.yaml').write_text('id: nsw\nname: New South Wales\ndate_note: null\n')
    (root / 'config/elections/sa.yaml').write_text('id: sa\nname: South Australia\ndate_note: "Assumed: third Saturday."\n')
    (root / 'lang/en/ui.json').write_text(json.dumps({'share': 'Copy link', 'name_old': 'Gone'}))
    for c in ('it', 'ja'):
        (root / 'lang' / c / 'ui.json').write_text(json.dumps({'share': 'x'}))
    g = gw(fake)
    T.translate_ui(g, 'claude', root)
    assert json.loads((root / 'lang/en/ui.json').read_text()) == {
        'share': 'Copy link', 'name_nsw': 'New South Wales', 'name_sa': 'South Australia', 'note_sa': 'Assumed: third Saturday.'}
    assert json.loads((root / 'lang/it/ui.json').read_text())['name_nsw'] == '[IT] New South Wales'
    assert 'election names' in g.seen[0][0]


def test_apply_creates_an_elections_first_file_for_a_language(tmp_path):
    root = make_root(tmp_path)
    (root / 'lang/ja/qld.json').unlink()
    src = tmp_path / 'out' / 'translations'
    src.mkdir(parents=True)
    (src / 'ja.json').write_text(json.dumps({'bullets': {'qld.housing.lab.1': {'text': '57億ドル、6,500戸', 'src_hash': src_hash(EN_B1)}}},
                                            ensure_ascii=False))
    A.merge_translations(root, 'qld', DATA, src)
    ja = json.loads((root / 'lang/ja/qld.json').read_text())
    assert ja == {'strings': {}, 'bullets': {'qld.housing.lab.1': {'text': '57億ドル、6,500戸', 'src_hash': src_hash(EN_B1)}}}
