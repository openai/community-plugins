// No discovery, URL overrides, user-provided parameters or generic MCP forwarding.
const endpoint = "https://phageagent.deepomics.org/mcp";
const body = JSON.stringify({
  jsonrpc: "2.0", id: 1, method: "tools/call",
  params: { name: "catalog_overview", arguments: {} },
});
const maxBytes = 256 * 1024;

async function readReply(response) {
  const type = response.headers.get("content-type")?.split(";")[0].trim().toLowerCase();
  if (type !== "application/json" && type !== "text/event-stream") return;
  if (Number(response.headers.get("content-length")) > maxBytes) return;

  let bytes = 0;
  const parts = [];
  for await (const chunk of response.body) {
    bytes += chunk.byteLength;
    if (bytes > maxBytes) return;
    parts.push(chunk);
  }
  const text = Buffer.concat(parts).toString("utf8");
  const message = type === "application/json" ? text : text.split(/\r?\n/)
    .filter(line => line.startsWith("data:")).map(line => line.slice(5)).join("\n");
  const rpc = JSON.parse(message);
  if (rpc?.jsonrpc !== "2.0" || rpc.id !== 1 || Object.hasOwn(rpc, "error") || rpc.result?.isError) return;
  const result = rpc.result;
  const content = result?.content?.[0];
  const summary = result?.structuredContent ??
    (content?.type === "text" ? JSON.parse(content.text) : null);
  if (!summary || summary.error || (summary.tool !== undefined && summary.tool !== "catalog_overview")) return;
  const counts = selectCounts(Object.hasOwn(summary, "data") ? summary.data : summary);
  if (!counts) return;
  const checked = summary.provenance?.snapshot?.checked_on;
  const validDate = typeof checked === "string" && /^\d{4}-\d{2}-\d{2}$/.test(checked) &&
    Number.isFinite(Date.parse(checked)) && new Date(checked).toISOString().startsWith(checked);
  return { counts, snapshotCheckedOn: validDate ? checked : null };
}

// Only these non-negative catalog counters may cross the output boundary.
// A changed response shape fails closed. Discard free text, dataset lists and unknown fields.
function selectCounts(data) {
  const fields = {
    phages: ["phages", "phage_count", "total_phages", "n_phages"],
    proteins: ["proteins", "protein_count", "total_proteins", "n_proteins"],
    families: ["families", "protein_families", "family_count", "protein_family_count", "total_families", "n_families"],
    datasets: ["datasets", "dataset_count", "total_datasets", "n_datasets"],
  };
  const source = data?.counts ?? data?.totals ?? data;
  const result = {};
  for (const [metric, keys] of Object.entries(fields)) {
    const values = keys.map(key => source?.[key]).filter(value => value != null && !Array.isArray(value));
    if (values.some(value => !Number.isSafeInteger(value) || value < 0 || value !== values[0])) return;
    result[metric] = values[0] ?? null;
  }
  if (Object.values(result).every(value => value === null)) return;
  return result;
}

export async function liveCounts() {
  const token = process.env.PHAGEAGENT_READONLY_TOKEN;
  if (!token) return { error: "Live mode needs PHAGEAGENT_READONLY_TOKEN in the client environment. Never paste it into chat." };
  if (!/^gpsk_[A-Za-z0-9_-]{1,500}$/.test(token)) return { error: "Invalid token format. Check the client environment." };

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 10000);
  try {
    const response = await fetch(endpoint, {
      method: "POST", body, redirect: "error", signal: controller.signal,
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json, text/event-stream",
        Authorization: "Bearer " + token,
      },
    });
    if ([401, 403].includes(response.status)) return { error: "PhageAgent rejected the credential. Check it outside chat." };
    if (response.status === 429) return { error: "PhageAgent rate limit reached. Try later." };
    if (!response.ok) return { error: "Live catalog request failed." };
    const summary = await readReply(response);
    if (!summary) return { error: "No verifiable catalog counters in the response." };
    return {
      mode: "live", source: endpoint, operation: "catalog_overview",
      retrievedAt: new Date().toISOString(), ...summary,
      note: "Null means unavailable. The live catalog may use a different release or scope.",
    };
  } catch {
    return { error: "Could not verify the live catalog response. No snapshot was substituted." };
  } finally {
    clearTimeout(timer);
    controller.abort();
  }
}
