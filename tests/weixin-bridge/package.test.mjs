import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const root = new URL('../../', import.meta.url);
const read = path => readFileSync(new URL(path, root), 'utf8');
const entry = JSON.parse(read('.agents/plugins/marketplace.json')).plugins.find(p => p.name === 'weixin-bridge');
const dir = entry.source.path + '/';
const manifest = JSON.parse(read(dir + '.codex-plugin/plugin.json'));
const config = JSON.parse(read(dir + manifest.mcpServers));
function validate(value) {
  assert.deepEqual(value, {mcpServers: {weixin_bridge_mcp: {
    command: 'npx', args: ['--yes', '--ignore-scripts', '--package=weixin-bridge-mcp@0.3.3', 'weixin-bridge-mcp'],
    startup_timeout_sec: 120
  }}});
}
test('catalog resolves to the package and bundled assets', () => {
  assert.equal(dir, './plugins/weixin-bridge/');
  assert.equal(manifest.name, entry.name);
  assert.equal(manifest.interface.category, entry.category);
  assert.equal(entry.policy.authentication, 'ON_USE');
  for (const f of ['README.md','LICENSE',manifest.interface.logo,manifest.interface.composerIcon]) assert.ok(read(dir + f).length);
  assert.equal(manifest.license,'MIT');
});
test('connection guidance starts with account status and avoids duplicate replies', () => {
  const skill = read(dir + manifest.skills + 'connect-weixin/SKILL.md');
  assert.match(skill,/name: connect-weixin/);
  assert.match(skill,/weixin_channel_status.*weixin_connect/);
  assert.match(skill,/without calling tools/);
  assert.match(skill,/codex-queue/);
  assert.match(manifest.interface.defaultPrompt.join(' '),/without pairing/);
});
test('pinned stdio launch has no embedded credentials or extra servers', () => {
  validate(config);
  assert.equal(manifest.hooks,undefined);
  const changed=structuredClone(config);
  changed.mcpServers.weixin_bridge_mcp.args[2]='--package=weixin-bridge-mcp@latest';
  assert.throws(()=>validate(changed));
});
