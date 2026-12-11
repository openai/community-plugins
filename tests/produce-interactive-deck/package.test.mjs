import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { cpSync, mkdtempSync, readFileSync, realpathSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';

const name = 'produce-interactive-deck';
const root = fileURLToPath(new URL('../../', import.meta.url));
const catalog = JSON.parse(readFileSync(join(root, '.agents/plugins/marketplace.json'), 'utf8'));
const plugin = join(root, 'plugins', name);

// Hashes of the four Skill files in upstream's v0.1.0 release ZIP.
const releaseFiles = {
  'SKILL.md': 'cf9fc84ea6904edf6b88df17f843af23ad3ce56d737a4ccba145e42cd7d25cd0',
  'agents/openai.yaml': '068578fec71c259f130d27b0dd407d1f7624b13111e40487ba9f1e450e02b90a',
  'references/original-html-prompt.md': '55eeecc833bc0dce86adab0113acb6fa3b559e2c31006bb27d39395a3f70f844',
  'references/run-record.md': 'e80bb5405a7193d3ce263ef8e283c6ac77c75cd598614c88091d173f720328a3',
};

function readManifest(directory) {
  return JSON.parse(readFileSync(join(directory, '.codex-plugin/plugin.json'), 'utf8'));
}

function readLinkedGuides(directory) {
  const skillDirectory = join(directory, readManifest(directory).skills, name);
  const entry = readFileSync(join(skillDirectory, 'SKILL.md'), 'utf8');
  assert.match(entry, /^---\r?\nname: produce-interactive-deck\r?\n/);
  const guides = new Map();
  for (const [, link] of entry.matchAll(/\]\((references\/[\w.-]+\.md)\)/g)) {
    guides.set(link, readFileSync(join(skillDirectory, link), 'utf8'));
  }
  return guides;
}

test('the catalog resolves an opt-in skills-only plugin carrying the upstream license', () => {
  const entry = catalog.plugins.find((item) => item.name === name);
  assert.deepEqual(entry?.source, { source: 'local', path: `./plugins/${name}` });
  assert.equal(entry.policy.installation, 'AVAILABLE');
  const manifest = readManifest(join(root, entry.source.path));
  assert.equal(manifest.name, name);
  assert.equal(manifest.version, '0.1.0');
  assert.equal(manifest.license, 'MIT');
  assert.match(readFileSync(join(plugin, 'LICENSE'), 'utf8'), /MIT License/);
  for (const field of ['mcpServers', 'apps', 'hooks', 'commands']) {
    assert.equal(Object.hasOwn(manifest, field), false, field);
  }
});

test('the isolated install retains upstream content and identifies a missing linked guide', (t) => {
  const directory = mkdtempSync(join(tmpdir(), 'produce-interactive-deck-'));
  t.after(() => rmSync(directory, { recursive: true, force: true }));
  cpSync(plugin, directory, { recursive: true });
  const skillDirectory = join(directory, readManifest(directory).skills, name);
  for (const [file, expected] of Object.entries(releaseFiles)) {
    const path = join(skillDirectory, file);
    assert.equal(realpathSync(path), join(realpathSync(directory), 'skills', name, file));
    const bytes = readFileSync(path);
    assert.equal(createHash('sha256').update(bytes).digest('hex'), expected, file);
  }
  assert.deepEqual([...readLinkedGuides(directory).keys()].sort(), [
    'references/original-html-prompt.md', 'references/run-record.md',
  ]);
  const missing = join(skillDirectory, 'references/run-record.md');
  rmSync(missing);
  assert.throws(() => readLinkedGuides(directory), { code: 'ENOENT', path: missing });
});
