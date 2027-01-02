import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { checkCounts, snapshot } from "../../../plugins/phageagent-readonly/catalog.mjs";

test("snapshot reconciles mapped and core records and keeps the release citation", () => {
  const { reference, counts } = snapshot();
  assert.equal(reference.version, "2.2");
  assert.equal(reference.source, "https://phagescope.deepomics.org/database");
  assert.equal(reference.paper, "https://doi.org/10.1093/nar/gkag1226");
  assert.equal(counts.indexed_records, 2576926);
  assert.equal(counts.indexed_records, counts.annotated_core_genomes + counts.mapped_records);
  assert.ok(counts.core_proteins < counts.proteins);
  assert.equal(Object.keys(counts).length, 7);
});

test("claim checks preserve zero, signed differences and possible scope errors", () => {
  const { rows } = checkCounts({ annotated_core_genomes: 2576926, collections: 26, proteins: 0 });
  assert.deepEqual(rows[0], {
    metric: "annotated_core_genomes", reported: 2576926, expected: 1350637,
    difference: 1226289, matches: false, sameValueInOtherMetrics: ["indexed_records"],
  });
  assert.equal(rows[1].matches, true);
  assert.equal(rows[2].difference, -131511404);
});

test("marketplace and installed metadata declare a read-only local package", () => {
  const read = file => readFileSync(new URL("../../../" + file, import.meta.url), "utf8");
  const name = "phageagent-readonly";
  const entry = JSON.parse(read(".agents/plugins/marketplace.json")).plugins.find(p => p.name === name);
  assert.equal(entry.source.path, "./plugins/" + name);
  assert.equal(entry.policy.authentication, "ON_USE");
  const manifest = JSON.parse(read("plugins/" + name + "/.codex-plugin/plugin.json"));
  assert.equal(manifest.name, name);
  assert.equal(manifest.license, "Apache-2.0");
  assert.deepEqual(manifest.interface.capabilities, ["Read"]);
  assert.equal(manifest.interface.category, entry.category);
  const config = JSON.parse(read("plugins/" + name + "/" + manifest.mcpServers));
  assert.deepEqual(config.mcpServers, {
    [name]: { command: "node", args: ["./server.mjs"], cwd: ".",
      env_vars: ["PHAGEAGENT_READONLY_TOKEN"], tool_timeout_sec: 20 },
  });
  assert.match(read("plugins/" + name + "/NOTICE.md"), /CC BY 4\.0/);
  assert.match(read("plugins/" + name + "/skills/phageagent-readonly/SKILL.md"), /check_catalog_counts/);
});
