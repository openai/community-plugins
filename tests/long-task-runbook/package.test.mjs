import assert from 'node:assert/strict';
import fs from 'node:fs';
import test from 'node:test';
const root = new URL('../../plugins/long-task-runbook/', import.meta.url);
const read = (p) => fs.readFileSync(new URL(p, root), 'utf8');
test('Markdown-only skill and its three guides are bundled', () => {
  const manifest = JSON.parse(read('.codex-plugin/plugin.json'));
  assert.equal(manifest.version, '0.4.0');
  for (const field of ['hooks','mcpServers','apps','commands']) assert.equal(manifest[field], undefined);
  const skill = read('skills/long-task-runbook/SKILL.md');
  assert.match(skill, /^---\nname: long-task-runbook\n/);
  for (const slug of ['handoff','recovery-and-review','task-packets']) {
    assert.match(skill, new RegExp(slug));
    assert.ok(read('skills/long-task-runbook/references/' + slug + '.md').length > 100);
  }
  assert.match(read('LICENSE'), /MIT License/);
});
