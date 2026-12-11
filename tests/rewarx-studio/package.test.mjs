import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
const root = new URL('../../', import.meta.url);
const dir = new URL('plugins/rewarx-studio/',root);
const read = p => JSON.parse(fs.readFileSync(new URL(p,dir),'utf8'));
const manifest=read('.codex-plugin/plugin.json');
test('remote connection uses only the official HTTPS origin without embedded credentials',()=>{
 const config=read('.mcp.json');assert.deepEqual(Object.keys(config.mcpServers),['rewarx']);
 const server=config.mcpServers.rewarx;assert.deepEqual(server,{url:'https://www.rewarx.com/mcp'});
 assert.equal(new URL(server.url).username,'');assert.equal(new URL(server.url).password,'');
});
test('catalog preserves optional install and on-use authentication',()=>{
 const catalog=JSON.parse(fs.readFileSync(new URL('.agents/plugins/marketplace.json',root),'utf8'));
 const entry=catalog.plugins.find(p=>p.name===manifest.name);assert.ok(entry);
 assert.deepEqual(entry.policy,{installation:'AVAILABLE',authentication:'ON_USE'});
 assert.equal(entry.source.path,'./plugins/rewarx-studio');
 assert.deepEqual(manifest.interface.capabilities,['Read','Write']);
});
test('package references resolve without executable hooks or local server commands',()=>{
 assert.equal(manifest.mcpServers,'./.mcp.json');assert.ok(fs.existsSync(new URL(manifest.mcpServers,dir)));
 assert.equal(manifest.hooks,undefined);assert.equal(manifest.apps,undefined);
 for(const file of ['README.md','LICENSE','docs/verification.md','docs/tool-inventory.json']) assert.ok(fs.existsSync(new URL(file,dir)));
 const walk=d=>fs.readdirSync(d,{withFileTypes:true}).flatMap(e=>e.isDirectory()?walk(path.join(d,e.name)):[path.join(d,e.name)]);
 for(const file of walk(fileURLToPath(dir))) {
  const text=fs.readFileSync(file,'utf8');
  assert.doesNotMatch(text,/-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|ghp_[A-Za-z0-9]{30,}|gho_[A-Za-z0-9]{30,}|Bearer [A-Za-z0-9._-]{20,}/);
 }
});
test('usage and failure paths disclose costs, retry behavior and unqualified checks',()=>{
 const readme=fs.readFileSync(new URL('README.md',dir),'utf8');
 for(const term of ['rewarx_estimate_cost','idempotency_key','403','Insufficient credits','Not yet']) {
  const text=term==='Not yet'?fs.readFileSync(new URL('docs/verification.md',dir),'utf8'):readme;
  assert.ok(text.includes(term),term);
 }
 assert.equal(read('docs/tool-inventory.json').tools.length,17);
});
