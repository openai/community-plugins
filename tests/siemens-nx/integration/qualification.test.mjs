import test from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { fixture, plugin, readJSON, scratch, snapshot } from "../support/harness.mjs";
import { checkDelta, checkPanel, checkReference } from "../../../plugins/siemens-nx/examples/port-shift/qualify.mjs";

test("a standalone install loads without NX and cannot create a run without the opt-ins", t => {
  const root = scratch(t);
  const site = path.join(root, "installed plugin");
  const workspace = path.join(root, "operator workspace");
  fs.mkdirSync(workspace);
  fs.cpSync(plugin, site, { recursive: true });
  const entry = path.join(site, "examples", "port-shift", "qualify.mjs");
  assert.ok(fs.existsSync(path.join(site, "runtime", "compare_solids.py")));
  // Never inherit real launcher or opt-in settings from a developer's workstation.
  const env = { ...process.env };
  for (const key of Object.keys(env)) if (/^(SIEMENS_NX_|NX_REQUIRE_LIVE$)/i.test(key)) delete env[key];
  env.SIEMENS_NX_WORKSPACE = workspace;
  const invoke = args => spawnSync(process.execPath, args,
    { cwd: root, env, encoding: "utf8", timeout: 10000, shell: false });

  const missing = invoke([entry]);
  assert.equal(missing.status, 1);
  assert.match(missing.stderr, /requires NX_REQUIRE_LIVE=1/);
  env.NX_REQUIRE_LIVE = "1";
  const imported = invoke(["--input-type=module", "-e", "await import(" + JSON.stringify(pathToFileURL(entry).href) + ")"]);
  assert.equal(imported.status, 0, imported.stderr);
  assert.equal(imported.stdout, "");
  const blocked = invoke([entry]);
  assert.equal(blocked.status, 1);
  assert.match(blocked.stderr, process.platform === "win32" ? /Configure the licensed runner/ : /licensed Windows desktop/);
  assert.deepEqual(fs.readdirSync(workspace), []);
});

test("the native example checks the aperture and datum independently of the expression value", () => {
  // Synthetic surface descriptors exercise the acceptance checks, without calling NX.
  const panel = snapshot(2);
  panel.planar_faces.push(
    { axis: "x", bounds_mm: [8.5, 0, -4, 8.5, 2, 4] },
    { axis: "z", bounds_mm: [-4.5, 0, -4, 8.5, 2, -4] },
    { axis: "z", bounds_mm: [-4.5, 0, 4, 8.5, 2, 4] },
  );
  const cylinder = (x, z, radius_mm, low, high) => panel.protected_cylinders.push({
    center_mm: [x, 0, z], axis: [0, 1, 0], radius_mm, span_mm: [low, high],
  });
  for (const x of [-19, 19]) {
    cylinder(x, 0, 1.6, 0.6, 2);
    cylinder(x, 0, 2.8, 0, 0.6);
  }
  for (const x of [-21, 21]) for (const z of [-7, 7]) cylinder(x, z, 3, 0, 2);
  checkPanel(panel, 2);
  const wrongWall = structuredClone(panel);
  wrongWall.planar_faces[0].bounds_mm[0] = -6.5;
  assert.throws(() => checkPanel(wrongWall, 2), /aperture/);
  panel.protected_cylinders[0].center_mm[0] *= -1;
  assert.throws(() => checkPanel(panel, 2), /datum/);
});

test("reference comparison rejects changed hashes, incorrect volumes and equal-volume edits", () => {
  const ref = readJSON(path.join(fixture, "cases.json")).files["step/panel-a.step"];
  const hash = "a".repeat(64);
  const shape = { before_sha256: ref.sha256, after_sha256: hash,
    before_volume_mm3: ref.volume_mm3, after_volume_mm3: ref.volume_mm3, removed_mm3: 0, added_mm3: 0 };
  checkReference(shape, ref, hash);
  for (const bad of [{ before_sha256: hash }, { after_sha256: ref.sha256 }, { after_volume_mm3: ref.volume_mm3 - 1 },
    { removed_mm3: 32, added_mm3: 32 }, { removed_mm3: 0.006, added_mm3: 0.006 },
    { removed_mm3: -1, added_mm3: 1 }, { added_mm3: NaN }]) {
    assert.throws(() => checkReference({ ...shape, ...bad }, ref, hash));
  }
});

test("the measured change removes material on the right and restores it on the left",
  { skip: !process.env.SIEMENS_NX_FIT_PYTHON && "Optional OCCT fit runtime" }, () => {
    const result = spawnSync(process.env.SIEMENS_NX_FIT_PYTHON, ["-I", "-B",
      path.join(plugin, "runtime", "compare_solids.py"), path.join(fixture, "step", "panel-a.step"),
      path.join(fixture, "step", "panel-b.step")], { encoding: "utf8", timeout: 120000 });
    assert.equal(result.status, 0, result.stderr + result.stdout);
    const measured = JSON.parse(result.stdout);
    checkDelta(measured);
    assert.throws(() => checkDelta({ ...measured, added_regions: measured.removed_regions }), /strip/);
    assert.throws(() => checkDelta({ ...measured, removed_count: 2 }));
    assert.throws(() => checkDelta({ ...measured, added_mm3: 0 }));
  });
