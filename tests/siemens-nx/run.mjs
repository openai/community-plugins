// One entry point for local review, the plugin job and marketplace dispatch.
import fs from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const repo = fileURLToPath(new URL("../../", import.meta.url));
const suite = path.join(repo, "tests", "siemens-nx");
const env = { ...process.env, PYTHONDONTWRITEBYTECODE: "1" };
env.NX_TEST_PYTHON ||= process.platform === "win32" ? "python" : "python3";
if (env.PE_RUNTIME) env.NX_EXAMPLE_PE_RUNTIME ||= env.PE_RUNTIME;
if (env.NX_EXAMPLE_PE_RUNTIME)
  env.SIEMENS_NX_FIT_PYTHON ||= path.join(env.NX_EXAMPLE_PE_RUNTIME, "bin", "python");

function run(file, args) {
  const result = spawnSync(file, args, { cwd: repo, stdio: "inherit", shell: false, env });
  if (result.error) throw result.error;
  if (result.status !== 0) process.exit(result.status ?? 1);
}
const tests = fs.readdirSync(suite, { recursive: true }).filter(name => name.endsWith(".test.mjs"))
  .sort().map(name => path.join(suite, name));
if (!tests.length) throw new Error("Missing NX tests");
run(process.execPath, ["--test", "--test-concurrency=1", ...tests]);
run(env.NX_TEST_PYTHON, ["-B", "-m", "unittest", "discover", "-s", suite, "-p", "test_*.py", "-v"]);
if (env.NX_REQUIRE_LIVE === "1")
  run(process.execPath, [path.join(repo, "plugins", "siemens-nx", "examples", "port-shift", "qualify.mjs")]);
else console.log("SKIP licensed Siemens NX execution. Use NX_REQUIRE_LIVE=1 on the designated Windows desktop.");
