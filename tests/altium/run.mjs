// The catalog and the Altium job use the same standard-library-only suite.
import { spawnSync } from "node:child_process";
import { existsSync, readdirSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const suite = fileURLToPath(new URL(".", import.meta.url));
const python = process.env.ALTIUM_PYTHON || (process.platform === "win32" ? "python" : "python3.14");
const tests = readdirSync(suite, { recursive: true }).filter(file => /(^|[/\\])test_.*\.py$/.test(file));
if (!tests.length) throw new Error("Missing Altium tests");
for (const file of tests) {
  for (let dir = path.dirname(file); dir !== "."; dir = path.dirname(dir)) {
    if (!existsSync(path.join(suite, dir, "__init__.py"))) throw new Error(`Undiscoverable test: ${file}`);
  }
}

const result = spawnSync(python, ["-IBS", "-m", "unittest", "discover", "-s", suite, "-v"], {
  cwd: path.resolve(suite, "../.."), stdio: "inherit", env: { ...process.env, PYTHONDONTWRITEBYTECODE: "1" },
});
if (result.error) throw result.error;
if (result.status !== 0) process.exit(result.status ?? 1);
console.log("Altium offline suite passed. Licensed Windows Designer qualification is separate.");
