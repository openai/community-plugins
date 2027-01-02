import test from "node:test";
import assert from "node:assert/strict";
import { liveCounts } from "../../../plugins/phageagent-readonly/live.mjs";

const marker = "private-marker";
const key = "PHAGEAGENT_READONLY_TOKEN";
const synthetic = "gpsk_" + marker;

function setup(t, reply) {
  const previous = process.env[key];
  t.after(() => {
    if (previous === undefined) delete process.env[key];
    else process.env[key] = previous;
  });
  process.env[key] = synthetic;
  return t.mock.method(globalThis, "fetch", reply);
}

function envelope(data) {
  const payload = {
    tool: "catalog_overview", data, notes: [marker],
    provenance: { source: marker, snapshot: { checked_on: "2026-09-11" } },
  };
  return { jsonrpc: "2.0", id: 1, result: { content: [{ type: "text", text: JSON.stringify(payload) }] } };
}

async function failsClosed() {
  const reply = await liveCounts();
  assert.ok(reply.error);
  assert.deepEqual(Object.keys(reply), ["error"]);
  assert.ok(!JSON.stringify(reply).includes(marker));
}

test("missing, malformed and header-injection credentials never reach the network", async t => {
  const fetch = setup(t, () => { throw new Error("unexpected network"); });
  for (const value of ["", "secret", synthetic + "\r\nX-Header: x"]) {
    process.env[key] = value;
    await failsClosed();
  }
  assert.equal(fetch.mock.callCount(), 0);
});

test("only the fixed no-argument operation is sent and only aggregate counters return", async t => {
  const fetch = setup(t, () => Response.json(envelope({
    counts: { phages: 0, proteins: 40, families: 8, datasets: 2, hidden: 999 },
    datasets: [marker], untrusted: marker,
  })));
  const result = await liveCounts();
  assert.equal(fetch.mock.callCount(), 1);
  const [target, options] = fetch.mock.calls[0].arguments;
  assert.equal(target, "https://phageagent.deepomics.org/mcp");
  assert.equal(options.method, "POST");
  assert.equal(options.redirect, "error");
  assert.equal(options.headers.Authorization, "Bearer " + synthetic);
  assert.deepEqual(JSON.parse(options.body), {
    jsonrpc: "2.0", id: 1, method: "tools/call",
    params: { name: "catalog_overview", arguments: {} },
  });
  assert.deepEqual(result.counts, { phages: 0, proteins: 40, families: 8, datasets: 2 });
  assert.equal(result.mode, "live");
  assert.equal(result.snapshotCheckedOn, "2026-09-11");
  assert.ok(!JSON.stringify(result).includes(marker));
});

test("SSE and structured results preserve unknown counters", async t => {
  const rpc = { jsonrpc: "2.0", id: 1, result: { structuredContent: { data: { total_phages: 100 } } } };
  setup(t, () => new Response("event: message\r\ndata: " + JSON.stringify(rpc) + "\r\n\r\n", {
    headers: { "content-type": "text/event-stream; charset=utf-8" },
  }));
  const reply = await liveCounts();
  assert.equal(reply.snapshotCheckedOn, null);
  assert.deepEqual(reply.counts, { phages: 100, proteins: null, families: null, datasets: null });
});

test("redact transport failures, rejection bodies and rate limits without retries or fallback", async t => {
  const failures = [302, 401, 403, 429, 500];
  const fetch = setup(t, () => {
    const status = failures.shift();
    if (!status) throw Error(synthetic);
    return new Response(marker, { status });
  });
  for (let i = 0; i < 6; i++) await failsClosed();
  assert.equal(fetch.mock.callCount(), 6);
});

test("reject protocol errors, unrelated tools, inconsistent totals, oversized and untyped responses", async t => {
  const ok = envelope({ phages: 1 });
  const responses = [
    Response.json({ ...ok, id: 2 }),
    Response.json({ ...ok, error: { message: marker } }),
    Response.json({ ...ok, result: { ...ok.result, isError: true } }),
    Response.json({ ...ok, result: { structuredContent: { tool: marker, data: { phages: 8 } } } }),
    ...[{ hidden: 2 }, { phages: -1 }, { proteins: marker }, { families: 0.2 },
      { phages: 1, total_phages: 2 }, { proteins: 2 ** 54 }].map(data => Response.json(envelope(data))),
    new Response(JSON.stringify(ok)),
    Response.json(ok, { headers: { "Content-Length": "999999" } }),
    Response.json({ ...ok, padding: "x".repeat(262145) }),
    new Response(marker, { headers: { "content-type": "application/json" } }),
  ];
  const attempts = responses.length;
  const fetch = setup(t, () => responses.shift());
  for (let i = 0; i < attempts; i++) await failsClosed();
  assert.equal(fetch.mock.callCount(), attempts);
});

test("unverified dates and arbitrary provenance text cannot become citations", async t => {
  const payload = {
    data: { counts: { protein_family_count: 42 } },
    provenance: { source: marker, snapshot: { checked_on: "2026-02-31" } },
  };
  setup(t, () => Response.json({ jsonrpc: "2.0", id: 1, result: { structuredContent: payload } }));
  const result = await liveCounts();
  assert.equal(result.counts.families, 42);
  assert.equal(result.snapshotCheckedOn, null);
  assert.ok(!JSON.stringify(result).includes(marker));
});
