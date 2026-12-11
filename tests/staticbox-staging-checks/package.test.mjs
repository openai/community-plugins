import assert from "node:assert/strict";
import { mkdtemp, cp, readdir, readFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";

const readJson = async (file) => JSON.parse(await readFile(file, "utf8"));
const name = "staticbox-staging-checks";
const repo = new URL("../../", import.meta.url);
const endpoint = "https://staticbox.co/staging/mcp";

test("the marketplace registers StaticBox for optional use with deferred authentication", async () => {
  const marketplace = await readJson(new URL(".agents/plugins/marketplace.json", repo));
  const entries = marketplace.plugins.filter((plugin) => plugin.name === name);
  assert.deepEqual(entries, [{
    name,
    source: { source: "local", path: `./plugins/${name}` },
    policy: { installation: "AVAILABLE", authentication: "ON_USE" },
    category: "Developer Tools",
  }]);
});

test("the copied package has one staging connection and no locally executable components", async (t) => {
  const directory = await mkdtemp(join(tmpdir(), "staticbox-plugin-"));
  t.after(() => rm(directory, { recursive: true, force: true }));
  await cp(new URL(`plugins/${name}/`, repo), directory, { recursive: true });
  const manifest = await readJson(join(directory, ".codex-plugin/plugin.json"));
  assert.equal(manifest.name, name);
  assert.equal(manifest.license, "MIT");
  assert.deepEqual(manifest.interface.capabilities, ["Read"]);
  assert.equal(manifest.mcpServers, "./.mcp.json");
  assert.equal(manifest.skills, "./skills/");
  assert.deepEqual(await readJson(join(directory, manifest.mcpServers)), {
    mcpServers: { "staticbox-staging": { url: endpoint } },
  });

  const files = (await readdir(directory, { recursive: true, withFileTypes: true }))
    .filter((entry) => !entry.isDirectory());
  const expected = [".mcp.json", "LICENSE", "README.md", "SKILL.md", "plugin.json"].sort();
  assert.deepEqual(files.map((file) => file.name).sort(), expected);
  assert.ok(files.every((file) => file.isFile()));
  const skill = await readFile(join(directory, manifest.skills, name, "SKILL.md"), "utf8");
  assert.match(skill, /staging_check_page.*\{\}/);
  assert.match(skill, /staging_domain_setup/);
});

test("live staging OAuth discovery protects the exact MCP resource", {
  skip: process.env.STATICBOX_TEST_LIVE !== "1",
}, async () => {
  const options = { redirect: "error", signal: AbortSignal.timeout(10_000) };
  const rpc = await fetch(endpoint, {
    ...options,
    method: "POST",
    headers: { "content-type": "application/json", accept: "application/json, text/event-stream" },
    body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: "tools/list" }),
  });
  assert.equal(rpc.status, 401);
  const metadataUrl = "https://staticbox.co/.well-known/oauth-protected-resource/staging/mcp";
  assert.ok(rpc.headers.get("www-authenticate")?.includes(`resource_metadata="${metadataUrl}"`));
  const metadata = await fetch(metadataUrl, options);
  assert.equal(metadata.status, 200);
  const resource = await metadata.json();
  assert.equal(resource.resource, endpoint);
  assert.deepEqual(resource.authorization_servers, ["https://staticbox.co/oauth/staging"]);
  const authorization = await fetch("https://staticbox.co/.well-known/oauth-authorization-server/oauth/staging", options);
  assert.equal(authorization.status, 200);
  const server = await authorization.json();
  assert.equal(server.issuer, resource.authorization_servers[0]);
  assert.ok(server.code_challenge_methods_supported.includes("S256"));
});
