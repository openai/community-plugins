import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

const path = new URL("../../../plugins/spanish-top-tech-companies/.mcp.json", import.meta.url);
const server = JSON.parse(readFileSync(path, "utf8")).mcpServers["tech-pay-spain"];

test("the public MCP exposes the allowlisted tools as read-only and answers a job search", {
  skip: process.env.STC_LIVE_TEST === "1" ? false : "Opt in with STC_LIVE_TEST=1 to contact the hosted server",
  timeout: 35000,
}, async () => {
  const endpoint = "https://spanishtoptechcompanies.com/api/mcp/directory";
  assert.equal(server.url, endpoint);
  const protocolVersion = "2025-11-25";
  const headers = { "Content-Type": "application/json", Accept: "application/json, text/event-stream" };
  let id = 0;
  async function send(method, params, notification = false) {
    const message = {jsonrpc: "2.0", method, params};
    if (!notification) message.id = ++id;
    const response = await fetch(endpoint, {
      method: "POST", headers, redirect: "error", signal: AbortSignal.timeout(8000),
      body: JSON.stringify(message),
    });
    assert.ok(response.ok, method + " returned HTTP " + response.status);
    if (method === "initialize") {
      const session = response.headers.get("mcp-session-id");
      if (session) headers["Mcp-Session-Id"] = session;
    }
    if (notification) return;
    const reply = await response.json();
    assert.equal(reply.id, message.id);
    assert.ok(reply.result && !reply.error && !reply.result.isError, method + " failed");
    return reply.result;
  }
  const init = await send("initialize", {
    protocolVersion, capabilities: {}, clientInfo: {name: "stc-package-test", version: "0.1.0"},
  });
  assert.equal(init.protocolVersion, protocolVersion);
  headers["MCP-Protocol-Version"] = protocolVersion;
  await send("notifications/initialized", {}, true);
  const {tools} = await send("tools/list", {});
  for (const name of server.enabled_tools) {
    const tool = tools.find(t => t.name === name);
    assert.equal(tool?.annotations?.readOnlyHint, true, name);
  }
  const result = await send("tools/call", {
    name: "find_jobs", arguments: {query: "backend", workplace: "remote", compact: true, limit: 1},
  });
  const jobs = result.structuredContent;
  assert.ok(Number.isInteger(jobs.matches) && jobs.matches >= 0);
  assert.ok(jobs.returned === 0 || jobs.returned === 1);
  assert.ok(Array.isArray(jobs.companies));
});
