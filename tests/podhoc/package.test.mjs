import assert from "node:assert/strict";
import { cp, lstat, mkdtemp, readFile, readdir, rm } from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const source = fileURLToPath(new URL("../../plugins/podhoc/", import.meta.url));

async function copiedPackage(t) {
  const target = await mkdtemp(path.join(os.tmpdir(), "podhoc-catalog-"));
  t.after(() => rm(target, { recursive: true, force: true }));
  await cp(source, target, { recursive: true });
  return target;
}

test("the installed package resolves its skill, icon, license and MCP metadata", async (t) => {
  const root = await copiedPackage(t);
  const manifest = JSON.parse(await readFile(path.join(root, ".codex-plugin/plugin.json"), "utf8"));
  assert.equal(manifest.name, "podhoc");
  assert.equal(manifest.author.name, "Nexo Apex SL");
  assert.equal(manifest.license, "MIT");
  assert.match(await readFile(path.join(root, "LICENSE"), "utf8"), /Copyright \(c\) 2026 Nexo Apex SL/);
  const skill = await readFile(path.join(root, manifest.skills, "podhoc/SKILL.md"), "utf8");
  assert.match(skill, /^---\nname: podhoc\ndescription: [^\n]+\n---/);
  for (const field of ["logo", "composerIcon"]) {
    const icon = await readFile(path.join(root, manifest.interface[field]));
    assert.equal(icon.readUInt32BE(0), 0x89504e47);
    assert.equal(icon.readUInt32BE(16), icon.readUInt32BE(20));
    assert.ok(icon.readUInt32BE(16) >= 48);
  }
  assert.ok((await lstat(path.join(root, manifest.mcpServers))).isFile());
});

test("the native transport binds only the owner's environment key to the Podhoc production host", async () => {
  const connection = JSON.parse(await readFile(path.join(source, ".mcp.json"), "utf8"));
  assert.deepEqual(connection, {
    mcpServers: {
      podhoc: {
        url: "https://api-ext.podhoc.com/v1/mcp",
        env_http_headers: { "X-Api-Key": "PODHOC_API_KEY" },
      },
    },
  });
});

test("the shipped skill bounds spending, visibility and status polling", async () => {
  const skill = await readFile(path.join(source, "skills/podhoc/SKILL.md"), "utf8");
  assert.match(skill, /`auto_publish` to `false`/);
  assert.match(skill, /`max_credits`/);
  assert.match(skill, /at least 60 seconds between any two requests/);
  assert.match(skill, /at least 15 seconds between polls and stop after 60 checks/);
  assert.match(skill, /at least 240 seconds between polls and stop after 12 checks/);
  assert.match(skill, /retry_after_seconds/);
});

test("installing ships no executable, hook, credential file or link out of the package", async (t) => {
  const root = await copiedPackage(t);
  const files = [];
  async function inventory(relative = "") {
    for (const entry of await readdir(path.join(root, relative), { withFileTypes: true })) {
      const name = path.posix.join(relative, entry.name);
      assert.equal(entry.isSymbolicLink(), false, name);
      if (entry.isDirectory()) await inventory(name);
      else {
        const stat = await lstat(path.join(root, name));
        assert.ok(stat.isFile(), name);
        if (process.platform !== "win32") assert.equal(stat.mode & 0o111, 0, name);
        files.push(name);
      }
    }
  }
  await inventory();
  assert.deepEqual(files.sort(), [".codex-plugin/plugin.json", ".mcp.json", "LICENSE", "README.md", "assets/icon.png", "skills/podhoc/SKILL.md"]);
});
