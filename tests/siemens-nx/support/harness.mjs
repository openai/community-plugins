import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { Native } from "../../../plugins/siemens-nx/runtime/native.mjs";
import { registry } from "../../../plugins/siemens-nx/runtime/tools.mjs";

export const repo = fileURLToPath(new URL("../../../", import.meta.url));
export const plugin = path.join(repo, "plugins", "siemens-nx");
export const fixture = path.join(plugin, "examples", "port-shift");
export const readJSON = file => JSON.parse(fs.readFileSync(file, "utf8"));
export const cad = file => fs.readFileSync(path.join(fixture, "step", file + ".step"));

export function scratch(t) {
  const root = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), "NX test ")));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  return root;
}

export function snapshot(offset = 0) {
  const bounds_mm = [-24, 0, -10, 24, 2, 10];
  return {
    nx_version: "2512.5000", managed: false, units: "mm", body_count: 1, feature_count: 7,
    bounds_mm, bodies: [{ face_count: 23, bounds_mm }],
    expressions: [
      { name: "port_center_x", value_mm: offset, editable: true, referenced_by: ["p9", "p10"], using_feature_count: 0 },
      { name: "p9", value_mm: offset - 6.5, editable: false, referenced_by: [], using_feature_count: 1 },
    ],
    protected_cylinders: [{ center_mm: [-12, 0, 6], axis: [0, 1, 0], span_mm: [0, 2], radius_mm: 1 }],
    planar_faces: [{ axis: "x", bounds_mm: [offset - 6.5, 0, -4, offset - 6.5, 2, 4] }],
  };
}

export const delta = { part: "panel A.prt", expression: "port_center_x", expected_mm: 0, value_mm: 2 };
export function harness(t, mutate = () => {}) {
  const root = scratch(t), jobs = [];
  fs.mkdirSync(path.join(root, "inputs"));
  const source = path.join(root, "inputs", delta.part);
  fs.writeFileSync(source, "0");
  const env = { SIEMENS_NX_WORKSPACE: root, SIEMENS_NX_ALLOW_EDIT: "1" };
  // Only repository tests can inject this process double. The packaged server
  // always constructs its own Native instance and never accepts a transport.
  const native = new Native(env, async (_env, operation, operationId, input, change) => {
    jobs.push(operation);
    const candidate = operation === "edit" ? Buffer.from(String(change.value_mm)) : input || Buffer.from("0");
    const value = Number(candidate.toString());
    const result = { snapshot: snapshot(value), candidate,
      step: operation === "export" ? cad(value === 2 ? "panel-b" : "panel-a") : undefined };
    await mutate({ operation, operationId, source, jobs, result, value, env });
    return result;
  });
  return { native, root, jobs, env, source, tools: registry(native) };
}
