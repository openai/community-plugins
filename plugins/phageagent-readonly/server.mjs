import { createInterface } from "node:readline";
import { checkCounts, metrics, snapshot } from "./catalog.mjs";
import { liveCounts } from "./live.mjs";

const versions = ["2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"];
const noArgs = { type: "object", properties: {}, additionalProperties: false };
const integer = { type: "integer", minimum: 0, maximum: Number.MAX_SAFE_INTEGER };
const offline = { readOnlyHint: true, destructiveHint: false, idempotentHint: true, openWorldHint: false };
const tools = [
  {
    name: "catalog_overview",
    description: "Read the bundled PhageScope v2.2 catalog counts, scope notes and source citation offline.",
    inputSchema: noArgs, annotations: offline,
  },
  {
    name: "check_catalog_counts",
    description: "Check one or more reported counts against the bundled release. Difference = reported minus expected. Offline.",
    inputSchema: {
      type: "object", additionalProperties: false, required: ["claims"],
      properties: {
        claims: {
          type: "object", minProperties: 1, additionalProperties: false,
          properties: Object.fromEntries(metrics.map(key => [key, integer])),
        },
      },
    },
    annotations: offline,
  },
  {
    name: "live_catalog_counts",
    description: "Only on an explicit live request, use the configured credential to fetch PhageAgent catalog totals over HTTPS. No user data or filters.",
    inputSchema: noArgs, annotations: { ...offline, openWorldHint: true },
  },
];

const object = x => x !== null && typeof x === "object" && !Array.isArray(x);
const validClaims = x => object(x) && Object.keys(x).length > 0 &&
  Object.entries(x).every(([k, v]) => metrics.includes(k) && Number.isSafeInteger(v) && v >= 0);
const failure = (code, message) => ({ error: { code, message } });

async function call(params) {
  const { name, arguments: args = {} } = params;
  if (!tools.some(tool => tool.name === name)) return failure(-32602, "Unknown tool");
  if (!object(args) || Object.keys(params).some(key => !["name", "arguments", "_meta"].includes(key))) {
    return failure(-32602, "Unexpected tool parameters");
  }
  const keys = Object.keys(args);
  let value;
  if (name === "check_catalog_counts") {
    if (keys.length !== 1 || keys[0] !== "claims" || !validClaims(args.claims)) {
      return failure(-32602, "Supply known catalog metrics and non-negative safe integer counts");
    }
    value = checkCounts(args.claims);
  } else {
    if (keys.length) return failure(-32602, "This tool takes no arguments");
    value = name === "catalog_overview" ? snapshot() : await liveCounts();
  }
  return {
    result: {
      content: [{ type: "text", text: JSON.stringify(value) }],
      ...(value.error ? { isError: true } : { structuredContent: value }),
    },
  };
}

let initialized = false;
async function dispatch(request) {
  const { method, params = {} } = request;
  if (!object(params)) return failure(-32602, "Expected an object");
  if (method === "ping") return { result: {} };
  if (method === "initialize" && !initialized) {
    if (typeof params.protocolVersion !== "string") return failure(-32602, "Missing protocol version");
    initialized = true;
    return {
      result: {
        protocolVersion: versions.includes(params.protocolVersion) ? params.protocolVersion : versions[0],
        capabilities: { tools: {} },
        serverInfo: { name: "phageagent-readonly", version: "0.1.0" },
      },
    };
  }
  if (!initialized) return failure(-32002, "Initialize first");
  // Some clients probe these lists even when only tools are advertised.
  if (method === "resources/list") return { result: { resources: [] } };
  if (method === "resources/templates/list") return { result: { resourceTemplates: [] } };
  if (method === "tools/list") return { result: { tools } };
  if (method === "tools/call") return call(params);
  return failure(-32601, "Unknown method");
}

function send(id, response) {
  process.stdout.write(JSON.stringify({ jsonrpc: "2.0", id, ...response }) + "\n");
}

for await (const line of createInterface({ input: process.stdin, crlfDelay: Infinity })) {
  let request;
  try {
    request = JSON.parse(line);
  } catch {
    send(null, failure(-32700, "Parse error"));
    continue;
  }
  if (!object(request) || request.jsonrpc !== "2.0" || typeof request.method !== "string") {
    send(null, failure(-32600, "Invalid request"));
    continue;
  }
  if (!Object.hasOwn(request, "id")) continue; // Notifications cannot trigger tools.
  if (typeof request.id !== "string" && !Number.isSafeInteger(request.id)) {
    send(null, failure(-32600, "Invalid request ID"));
    continue;
  }
  try {
    send(request.id, await dispatch(request));
  } catch {
    send(request.id, failure(-32603, "Request failed"));
  }
}
