// Test the shipped launcher without an SDK, credentials or the user's project directory.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { mkdtemp, readFile, rm } from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { createInterface } from "node:readline";
import { fileURLToPath } from "node:url";

export const root = fileURLToPath(new URL("../../../plugins/open-design/", import.meta.url));
export const file = (rel) => readFile(path.join(root, rel), "utf8");
export const manifest = JSON.parse(await file(".codex-plugin/plugin.json"));
export const config = JSON.parse(await file(".mcp.json")).mcpServers.design_canvas;

export async function sandbox(t) {
  const dir = await mkdtemp(path.join(os.tmpdir(), "open-design-"));
  t.after(() => rm(dir, { recursive: true, force: true, maxRetries: 4 }));
  return dir;
}

// This client sends one request at a time. The app and host share one server.
export async function withServer(dir, run) {
  assert.equal(config.command, "./bin/design-canvas-server");
  assert.equal(config.cwd, ".");
  const win = process.platform === "win32";
  const child = spawn(
    win ? process.env.ComSpec : config.command,
    win ? ["/d", "/c", ".\\bin\\design-canvas-server.cmd"] : [],
    {
      cwd: root,
      stdio: ["pipe", "pipe", "inherit"],
      env: {
        ...config.env,
        HOME: dir,
        USERPROFILE: dir,
        PATH: process.env.PATH,
        ...(win
          ? { SystemRoot: process.env.SystemRoot, LOCALAPPDATA: dir, TEMP: dir, TMP: dir }
          : {}),
        CODEX_MCP_NODE_PATH: process.execPath,
        DESIGN_CANVAS_DATA_DIR: dir,
        DESIGN_CANVAS_EXPORT_DIR: dir,
        DESIGN_CANVAS_PORT: "0",
      },
    },
  );
  const closed = once(child, "close");
  const lines = createInterface({ input: child.stdout, crlfDelay: Infinity });
  const stream = lines[Symbol.asyncIterator]();
  const stop = setTimeout(() => child.kill(), 20000);
  let id = 0;
  const send = (message) =>
    child.stdin.write(JSON.stringify({ jsonrpc: "2.0", ...message }) + "\n");
  async function request(method, params = {}) {
    send({ id: ++id, method, params });
    for (;;) {
      const { value, done } = await stream.next();
      assert.ok(!done, "MCP server stopped during " + method);
      const response = JSON.parse(value);
      if (response.id === undefined) continue;
      assert.equal(response.id, id);
      assert.equal(response.error, undefined);
      return response.result;
    }
  }
  const call = (name, args = {}, meta) =>
    request("tools/call", { name, arguments: args, _meta: meta });
  const ok = async (...args) => {
    const result = await call(...args);
    assert.ok(!result.isError, args[0] + " failed");
    return result.structuredContent;
  };
  try {
    await once(child, "spawn");
    const init = await request("initialize", {
      protocolVersion: "2025-06-18",
      clientInfo: { name: "Codex", version: "test" },
      capabilities: {
        extensions: { "io.modelcontextprotocol/ui": { mimeTypes: ["text/html;profile=mcp-app"] } },
      },
    });
    assert.equal(init.serverInfo.version, manifest.version);
    assert.equal(init.instructions, undefined);
    send({ method: "notifications/initialized" });
    await run({ request, call, ok });
  } finally {
    clearTimeout(stop);
    child.stdin.end();
    const kill = setTimeout(() => child.kill(), 2000);
    try {
      await closed;
    } finally {
      clearTimeout(kill);
      lines.close();
    }
  }
}
