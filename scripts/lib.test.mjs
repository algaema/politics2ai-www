import assert from 'node:assert/strict';
import test from 'node:test';
import { freshTranslations, loadElections, orderElections, srcHash } from './lib.mjs';

test('federal first, then by date, undated last', () => {
  const ids = orderElections([
    { id: 'vic', election_date: '2030-11-30' }, { id: 'tas', election_date: null },
    { id: 'nsw', election_date: '2027-03-13' }, { id: 'federal', election_date: null },
  ]).map((e) => e.id);
  assert.deepEqual(ids, ['federal', 'nsw', 'vic', 'tas']);
  assert.equal(loadElections().length, 9);
});

test('a translation is dropped once its English source changes', () => {
  const t = { a: { text: 'un', src_hash: srcHash('one') }, b: { text: 'deux', src_hash: srcHash('two') }, gone: { text: 'x', src_hash: '' } };
  assert.deepEqual(freshTranslations(t, { a: 'one', b: 'two, changed' }), { a: 'un' });
});
