import assert from 'node:assert/strict';
import test from 'node:test';
import { mergeHistoryPages } from '../../plugins/worktree-overview/ui/history.mjs';

function chain(from, to, { supplemental = false } = {}) {
  const commits = [];
  for (let number = from; number >= to; number -= 1) {
    commits.push({
      id: `C${number}`,
      parents: [`C${number - 1}`],
      subject: `commit ${number}`,
      ...(supplemental ? { supplemental: true } : {})
    });
  }
  return commits;
}

test('older pages are inserted before supplemental heads and retain child-before-parent order', () => {
  const firstPage = [
    ...chain(124, 5),
    { id: 'C0', parents: ['C-1'], subject: 'supplemental head', supplemental: true }
  ];
  const olderPage = chain(4, 0);
  const merged = mergeHistoryPages(firstPage, olderPage);

  assert.deepEqual(merged.map(commit => commit.id), chain(124, 0).map(commit => commit.id));
  assert.equal(merged.find(commit => commit.id === 'C0').supplemental, undefined);
  assert.equal(merged.find(commit => commit.id === 'C0').subject, 'commit 0');
});

test('normal-page metadata replaces an earlier supplemental copy', () => {
  const supplemental = [{ id: 'C0', parents: [], subject: 'old head metadata', supplemental: true }];
  const regular = [{ id: 'C0', parents: [], subject: 'complete commit metadata' }];

  assert.deepEqual(mergeHistoryPages(supplemental, regular), regular);
});
