import assert from "node:assert/strict";
import test from "node:test";
import { file, sandbox, withServer } from "../support/client.mjs";

const poster = {
  title: "Poster",
  width: 340,
  height: 416,
  kind: "fixed",
  html: "<!doctype html><html><body><h1>Morning Club</h1></body></html>",
};
const menu = {
  ...poster,
  title: "Menu",
  html: '<!doctype html><html><body><h1>Menu</h1><p id="latte">Latte $4</p></body></html>',
};

test("Review a local menu, then reopen the saved project", async (t) => {
  const dir = await sandbox(t);
  let projectId, artboardId, posterId, finalHtml;
  await withServer(dir, async ({ request, call, ok }) => {
    const project = async () => (await ok("app_get_board", { projectId })).project;
    const read = () => ok("read_artboard", { projectId, artboardId });
    const reject = async (name, args) => {
      const before = await project();
      const result = await call(name, args);
      assert.equal(result.isError, true);
      assert.deepEqual(await project(), before);
    };
    await t.test("starts empty and serves the packaged view", async () => {
      const [{ uri }] = (await request("resources/list")).resources;
      const view = await request("resources/read", { uri });
      assert.equal(view.contents[0].text, await file("assets/mcp-app.html"));
      assert.equal((await ok("list_design_projects")).projects.length, 0);
      ({ projectId } = await ok("open_design_canvas"));
      assert.ok(projectId);
      assert.equal((await project()).artboards.length, 0);
    });
    await t.test("creates two independent artboards", async () => {
      const { created } = await ok("create_artboards", { projectId, artboards: [poster, menu] });
      assert.deepEqual(
        created.map((b) => b.title),
        ["Poster", "Menu"],
      );
      [posterId, artboardId] = created.map((b) => b.id);
      assert.notEqual(artboardId, posterId);
    });
    const initial = await project();
    const previous = await read();
    assert.equal(previous.html, menu.html);
    assert.equal((await project()).revision, initial.revision);
    const moved = menu.html.replace("<h1>", '<h1 style="transform:translate(30px,12px)">');
    await t.test("a manual layout edit and an element comment reach the host", async () => {
      const updated = structuredClone(initial);
      updated.artboards.find((b) => b.id === artboardId).html = moved;
      updated.comments.push({
        id: "c1",
        number: 1,
        artboardId,
        x: 10,
        y: 20,
        text: "Change this to $5",
        resolved: false,
        createdAt: new Date().toISOString(),
        selector: "#latte",
        tagName: "p",
        elementText: "Latte $4",
      });
      assert.ok((await ok("app_save_board", { project: updated })).ok);
      const { openComments } = await ok("get_canvas_feedback", { projectId });
      assert.equal(openComments[0].element.selector, "#latte");
      assert.equal(openComments[0].text, "Change this to $5");
      assert.equal((await read()).editedByPerson, true);
    });
    const edit = {
      projectId,
      artboardId,
      html: menu.html.replace("$4", "$5"),
      summary: "Change latte price",
    };
    await t.test("an old version cannot discard the manual layout", async () => {
      await reject("update_artboard", { ...edit, baseVersion: previous.htmlVersion });
      assert.equal((await read()).html, moved);
    });
    await t.test("refreshing and revising preserves the layout and poster", async () => {
      const latest = await read();
      finalHtml = latest.html.replace("$4", "$5");
      const saved = await ok("update_artboard", {
        ...edit,
        baseVersion: latest.htmlVersion,
        html: finalHtml,
      });
      assert.equal(saved.htmlVersion, latest.htmlVersion + 1);
      assert.equal((await read()).html, moved.replace("$4", "$5"));
      assert.equal(
        (await ok("read_artboard", { projectId, artboardId: posterId })).html,
        poster.html,
      );
      assert.equal((await ok("app_save_board", { project: initial })).stale, true);
    });
    await t.test("reads back a sticky note independently of the element comment", async () => {
      const note = { title: "Print check", bullets: ["Confirm paper size"] };
      await ok("add_sticky_notes", { projectId, nearArtboardId: artboardId, notes: [note] });
      const { stickyNotes, openComments } = await ok("get_canvas_feedback", { projectId });
      assert.equal(openComments.length, 1);
      assert.equal(stickyNotes.length, 1);
      assert.equal(stickyNotes[0].title, note.title);
      assert.deepEqual(stickyNotes[0].bullets, note.bullets);
    });
    await t.test("missing board leaves the project unchanged", () =>
      reject("read_artboard", { projectId, artboardId: "Balcony" }),
    );
    await t.test("undefined control leaves the project unchanged", () =>
      reject("update_artboard", {
        projectId,
        artboardId: posterId,
        tweakValues: [{ key: "printStock", value: "linen" }],
        summary: "Use linen",
      }),
    );
  });
  await withServer(dir, async ({ ok }) => {
    const reopened = await ok("open_design_canvas", { projectId });
    assert.equal(reopened.projectId, projectId);
    assert.equal((await ok("read_artboard", { projectId, artboardId })).html, finalHtml);
  });
});
