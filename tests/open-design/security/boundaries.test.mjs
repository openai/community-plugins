import assert from "node:assert/strict";
import test from "node:test";
import { config, sandbox, withServer } from "../support/client.mjs";

test("only canvas operations are model-facing and publication has no default", async (t) => {
  await withServer(await sandbox(t), async ({ request, call, ok }) => {
    const { tools } = await request("tools/list");
    const visible = [];
    for (const tool of tools) {
      if (tool.name.startsWith("app_")) assert.deepEqual(tool._meta.ui.visibility, ["app"]);
      else visible.push(tool.name);
    }
    assert.deepEqual(visible.sort(), [
      "add_sticky_notes",
      "create_artboards",
      "get_canvas_feedback",
      "list_design_projects",
      "open_design_canvas",
      "read_artboard",
      "update_artboard",
    ]);
    const publish = tools.find((x) => x.name === "app_publish_preview");
    assert.ok(publish.inputSchema.required.includes("endpoint"));
    assert.equal(
      (await call("app_publish_preview", { title: "Sample", html: "<p>Local</p>" })).isError,
      true,
    );
    assert.equal(config.env.DESIGN_CANVAS_DISABLE_UPDATE_CHECK, "1");
    const update = await ok("app_check_update");
    assert.equal(update.managedByCodex, true);
    assert.equal(update.canInstall, false);
    assert.equal(update.latestVersion, null);
    assert.equal((await call("app_install_update", { version: "0.0.0" })).isError, true);
  });
});

test("different chat threads do not accidentally reuse a canvas", async (t) => {
  await withServer(await sandbox(t), async ({ ok }) => {
    const open = (thread_id) =>
      ok(
        "open_design_canvas",
        {},
        { "x-codex-turn-metadata": { thread_id, session_id: "shared" } },
      );
    const a = await open("first");
    await ok("create_artboards", {
      projectId: a.projectId,
      artboards: [{ title: "Draft", html: "<main>Sample</main>" }],
    });
    const b = await open("second");
    assert.notEqual(b.projectId, a.projectId);
    assert.equal(b.artboardCount, 0);
    assert.equal((await open("first")).artboardCount, 1);
  });
});
