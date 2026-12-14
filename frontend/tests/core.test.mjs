// Frontend unit tests (no browser needed):  node --test frontend/tests/
import test from 'node:test';
import assert from 'node:assert/strict';
import { qs, fmtBytes, fmtTime, titleCase } from '../js/core/utils.js';
import { validateField } from '../js/core/validation.js';

test('qs skips empty values and encodes', () => { assert.equal(qs({ a: 1, b: '', c: null, d: 'x y' }), '?a=1&d=x+y'); assert.equal(qs({}), ''); });
test('fmtBytes', () => { assert.equal(fmtBytes(0), '0 B'); assert.equal(fmtBytes(1536), '1.5 KB'); assert.equal(fmtBytes(5 * 1024 * 1024), '5.0 MB'); assert.equal(fmtBytes(null), '—'); });
test('fmtTime', () => { assert.equal(fmtTime(0), '00:00'); assert.equal(fmtTime(222), '03:42'); assert.equal(fmtTime(-5), '00:00'); });
test('titleCase', () => { assert.equal(titleCase('PAST_PAPER'), 'Past Paper'); assert.equal(titleCase(null), ''); });
test('validateField: required, email, length, number range', () => {
  assert.equal(validateField({ type: 'text', value: '', required: true }), 'This field is required.');
  assert.equal(validateField({ type: 'text', value: 'ok', required: true }), '');
  assert.match(validateField({ type: 'email', value: 'nope' }), /valid email/);
  assert.equal(validateField({ type: 'email', value: 'a@b.co' }), '');
  assert.match(validateField({ type: 'password', value: 'abc', minLength: 8 }), /at least 8/);
  assert.match(validateField({ type: 'number', value: '150', min: '0', max: '100' }), /at most 100/);
  assert.match(validateField({ type: 'number', value: '-1', min: '0', max: '100' }), /at least 0/);
  assert.equal(validateField({ type: 'file', files: [], required: true }), 'This field is required.');
});
