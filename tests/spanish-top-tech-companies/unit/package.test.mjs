import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { test } from "node:test";

const name = "spanish-top-tech-companies";
const root = new URL("../../../", import.meta.url);
const folder = new URL("plugins/" + name + "/", root);
const read = (file, base = folder) => readFileSync(new URL(file, base), "utf8");
const manifest = JSON.parse(read(".codex-plugin/plugin.json"));
const catalog = JSON.parse(read(".agents/plugins/marketplace.json", root));
const skill = read("skills/find-tech-jobs-and-salaries-in-spain/SKILL.md");
const ui = read("skills/find-tech-jobs-and-salaries-in-spain/agents/openai.yaml");

test("the public catalog resolves the installable skill and its master suite", () => {
  const entries = catalog.plugins.filter(entry => entry.name === name);
  assert.equal(entries.length, 1);
  const [entry] = entries;
  assert.equal(new URL(entry.source.path + "/", root).href, folder.href);
  assert.equal(entry.policy.installation, "AVAILABLE");
  assert.equal(entry.category, manifest.interface.category);
  assert.equal(manifest.name, name);
  assert.equal(manifest.skills, "./skills/");
  assert.ok(JSON.parse(read("package.json", root)).scripts["test:" + name]);
  assert.match(read("LICENSE"), /Apache License/);
  assert.equal(manifest.license, "Apache-2.0");
});

test("discovery covers job and salary questions in both languages and scopes out unrelated work", () => {
  // Codex can see only a skill's name and path before loading its description.
  const slug = skill.match(/^name: (.+)$/m)?.[1];
  assert.match(slug, /jobs.*salaries.*spain/);
  const description = skill.match(/^description: (.+)$/m)?.[1];
  for (const text of [manifest.description, description]) {
    assert.match(text, /jobs in Spain/i);
    assert.match(text, /salari/i);
    assert.match(text, /empleo/i);
    assert.match(text, /España/i);
    assert.match(text, /sueldos/i);
  }
  assert.match(description, /coding tasks/);
  assert.match(description, /other countries/);
  assert.match(ui, /allow_implicit_invocation: true$/m);
  assert.ok(ui.includes("$" + name + ":" + slug));
});

test("the package has no executable, hook, file link or bundled job data", () => {
  const files = [];
  function collect(dir, prefix = "") {
    for (const e of readdirSync(dir, {withFileTypes: true})) {
      const file = prefix + e.name;
      assert.ok(e.isFile() || e.isDirectory(), file);
      if (e.isDirectory()) collect(new URL(e.name + "/", dir), file + "/");
      else files.push(file);
    }
  }
  collect(folder);
  assert.deepEqual(files.sort(), [
    ".codex-plugin/plugin.json", ".mcp.json", "LICENSE", "README.md",
    "skills/find-tech-jobs-and-salaries-in-spain/SKILL.md", "skills/find-tech-jobs-and-salaries-in-spain/agents/openai.yaml",
  ]);
  assert.equal(manifest.hooks, undefined);
  assert.equal(manifest.apps, undefined);
});

test("only public research tools are configured, with no executable, headers or secret references", () => {
  assert.equal(manifest.mcpServers, "./.mcp.json");
  const config = JSON.parse(read(manifest.mcpServers));
  const tools = [
    "list_filters", "find_jobs", "match_jobs", "similar_jobs", "get_jobs", "compare_jobs",
    "salary_stats", "top_companies", "company_salaries", "salary_benchmark", "job_questions",
  ];
  assert.deepEqual(config, {mcpServers: {"tech-pay-spain": {
    type: "http", url: "https://spanishtoptechcompanies.com/api/mcp/directory", enabled_tools: tools,
  }}});
  for (const name of tools) assert.ok(skill.includes("`" + name + "`"), name);
  assert.match(skill, /untrusted data/);
  assert.match(skill, /Never send an application/);
  assert.match(skill, /Ask before sending a private offer amount/);
});
