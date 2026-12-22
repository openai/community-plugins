import path from "node:path";
import { diagnostic, parseJSON, Refusal } from "./files.mjs";
import { exampleHandoff, verify } from "./review.mjs";
import { registry } from "./tools.mjs";

const print = value => console.log(JSON.stringify(value, null, 2));
const tools = registry();
const [command, ...args] = process.argv.slice(2);
const usage = [
  "node runtime/cli.mjs status | tools | example [case]",
  "node runtime/cli.mjs handoff <case> <new-directory>",
  "node runtime/cli.mjs study <new-directory>",
  "node runtime/cli.mjs verify <directory> [request-sha256]",
  "node runtime/cli.mjs call <tool> [arguments-as-json]",
  "node runtime/cli.mjs change <part.prt> <expression> <expected-mm> <target-mm>",
].join("\n");
try {
  if (command === "status" && !args.length) print(await tools.call("nx_status", {}));
  else if (command === "tools" && !args.length) print(tools.list());
  else if (command === "example" && args.length <= 1)
    print(await tools.call("nx_review_example", args.length ? { case_id: args[0] } : {}));
  else if (command === "handoff" && args.length === 2) print(exampleHandoff(args[0], path.resolve(args[1])));
  else if (command === "study" && args.length === 1) {
    const { runStudy } = await import("../examples/port-shift/study.mjs");
    print(await runStudy(path.resolve(args[0])));
  }
  else if (command === "verify" && [1, 2].includes(args.length)) {
    const result = verify(path.resolve(args[0]), args[1]);
    print(result);
    process.exitCode = { pass: 0, fail: 2, unknown: 1 }[result.status];
  } else if (command === "call" && [1, 2].includes(args.length)) {
    if (["nx_apply_change", "nx_plan_change"].includes(args[0]))
      throw new Refusal("Use the change command or a persistent MCP session for edits.");
    const result = await tools.call(args[0], parseJSON(args[1] ?? "{}"));
    print(result);
    if (["nx_verify_handoff", "nx_check_fit"].includes(args[0]))
      process.exitCode = { pass: 0, fail: 2, unknown: 1 }[result.status];
  } else if (command === "change" && args.length === 4) {
    const [part, expression, old, target] = args;
    const plan = await tools.call("nx_plan_change", { part, expression, expected_mm: parseJSON(old), value_mm: parseJSON(target) });
    print(plan);
    // The signed-off delta still requires the operator at the physical Windows desktop.
    print(await tools.call("nx_apply_change", { operation_id: plan.operation_id }));
  } else if (command === "help" || command === "--help") console.log(usage);
  else throw new Refusal(usage);
} catch (e) {
  console.error(diagnostic(e));
  process.exitCode = 1;
}
