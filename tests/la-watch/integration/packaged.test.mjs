import assert from "node:assert/strict";
import path from "node:path";
import test from "node:test";
import { copyPackage, readJson } from "../support/package.mjs";

const session_id = "11111111-1111-4111-8111-111111111111";

test("both bundled hooks invoke the copied helper and leave a new user's input alone", (t) => {
  const { copy, script, run } = copyPackage(t);
  const { hooks } = readJson(path.join(copy, "hooks/hooks.json"));
  assert.deepEqual(Object.keys(hooks).sort(), ["SessionStart", "UserPromptSubmit"]);
  for (const [hook_event_name, groups] of Object.entries(hooks)) {
    assert.equal(groups.length, 1);
    assert.equal(groups[0].hooks.length, 1);
    const hook = groups[0].hooks[0];
    assert.equal(hook.type, "command");
    assert.equal(hook.command, 'python3 -I "${PLUGIN_ROOT}/skills/watch/scripts/watch.py" hook');
    assert.equal(run([script, "hook"], { session_id, hook_event_name, prompt: "hello" }), "");
  }
});

test("cold package queues one same-thread event and filters stale input", (t) => {
  const { run, script } = copyPackage(t);
  run([path.resolve(import.meta.dirname, "../support/lifecycle.py"), script]);
});
