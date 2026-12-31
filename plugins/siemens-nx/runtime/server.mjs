// Newline-delimited JSON-RPC on stdio. No shell, listener, background service or remote connection.
import { once } from "node:events";
import { diagnostic, parseJSON } from "./files.mjs";
import { registry, version } from "./tools.mjs";

const tools = registry();
const protocols = ["2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"];
let initialized = false;
const error = (id, code, message) => ({ jsonrpc: "2.0", id, error: { code, message } });
const object = x => x !== null && typeof x === "object" && !Array.isArray(x);

async function handle(line) {
  let msg;
  try { msg = parseJSON(line); } catch { return error(null, -32700, "Parse error"); }
  if (!object(msg) || msg.jsonrpc !== "2.0" || typeof msg.method !== "string") {
    // Ignore client responses, which have no method.
    if (object(msg) && msg.jsonrpc === "2.0" && ("result" in msg || "error" in msg)) return;
    return error(null, -32600, "Invalid request");
  }
  if (!Object.hasOwn(msg, "id")) return;
  const { id, method, params = {} } = msg;
  if (!Number.isSafeInteger(id) && typeof id !== "string") return error(null, -32600, "Invalid request ID");
  const reply = result => ({ jsonrpc: "2.0", id, result });
  if (!object(params)) return error(id, -32602, "Invalid params");
  if (method === "ping") return reply({});
  if (method === "initialize") {
    if (initialized || typeof params.protocolVersion !== "string") return error(id, -32602, "Invalid initialization");
    initialized = true;
    const protocolVersion = protocols.includes(params.protocolVersion) ? params.protocolVersion : protocols[0];
    return reply({ protocolVersion, capabilities: { tools: { listChanged: false } }, serverInfo: { name: "siemens-nx", version } });
  }
  if (!initialized) return error(id, -32002, "Initialize the server first");
  if (method === "tools/list") return reply({ tools: tools.list() });
  if (method !== "tools/call") return error(id, -32601, "Method not found");
  if (typeof params.name !== "string") return error(id, -32602, "Expected a tool name");
  try {
    const result = await tools.call(params.name, params.arguments === undefined ? {} : params.arguments);
    return reply({ content: [{ type: "text", text: JSON.stringify(result) }], structuredContent: result });
  } catch (e) {
    return reply({ isError: true, content: [{ type: "text", text: diagnostic(e) }] });
  }
}

// Bound the buffer even if a malformed client never sends a line terminator.
const max = 1024 * 1024;
let size = 0, segments = [];
for await (const chunk of process.stdin) {
  let start = 0;
  while (start < chunk.length) {
    const end = chunk.indexOf(10, start);
    const segment = chunk.subarray(start, end < 0 ? chunk.length : end);
    size += segment.length;
    if (size <= max) segments.push(segment);
    if (end < 0) break;
    const reply = size > max ? error(null, -32600, "Request too large") : size && await handle(Buffer.concat(segments));
    size = 0;
    segments = [];
    if (reply && !process.stdout.write(JSON.stringify(reply) + "\n")) await once(process.stdout, "drain");
    start = end + 1;
  }
}
