import fs from "node:fs";
import path from "node:path";
import { execFile, spawn } from "node:child_process";
import { isDeepStrictEqual, promisify } from "node:util";
import { id, jsonFile, packageRoot, parseJSON, Refusal, requireThat, subdir } from "./files.mjs";
import { Native, measure, operationStatus, readiness } from "./native.mjs";
import { cases, example, makeReview, verify } from "./review.mjs";

const part = { type: "string", maxLength: 120, description: "Simple .prt filename under workspace/inputs." };
const case_id = { type: "string", enum: cases };
const identifier = { type: "string", pattern: "^[0-9a-f]{32}$" };
const digest = { type: "string", pattern: "^[0-9a-f]{64}$" };
const scalar = { type: "number", minimum: -10000, maximum: 10000 };
const review = { review_id: identifier, request_sha256: digest };
const step = { type: "string", maxLength: 120, description: "Simple .step filename under inputs." };
const solidCount = { type: "integer", minimum: 1, maximum: 100000 };
const revision = { type: "string", maxLength: 80, pattern: "^[A-Za-z0-9][A-Za-z0-9._ -]{0,79}$" };
const board = {
  board: step, board_revision: revision, board_sha256: digest, board_solids: solidCount,
  minimum_mm: { type: "number", minimum: 0, maximum: 10000 },
  placed: { type: "boolean", const: true, description: "Confirm both files use the same installed frame." },
};
const page = { type: "integer", minimum: 0, maximum: 100000, description: "Zero-based page, 25 items per page." };
const records = ["expressions", "bodies", "planar_faces", "protected_cylinders"];

function validate(schema, args) {
  requireThat(args && typeof args === "object" && !Array.isArray(args), "Expected an object of tool arguments.");
  for (const key of schema.required) requireThat(Object.hasOwn(args, key), "Missing argument " + key + ".");
  for (const [key, value] of Object.entries(args)) {
    requireThat(Object.hasOwn(schema.properties, key), "Unknown tool argument.");
    const spec = schema.properties[key];
    const typeOK = spec.type === "integer" ? Number.isSafeInteger(value) : typeof value === spec.type;
    requireThat(typeOK && (typeof value !== "number" || Number.isFinite(value))
      && (typeof value !== "string" || (value.length > 0 && value.length <= (spec.maxLength ?? 256)))
      && (spec.pattern === undefined || new RegExp(spec.pattern).test(value))
      && (spec.minimum === undefined || value >= spec.minimum)
      && (spec.maximum === undefined || value <= spec.maximum)
      && (spec.const === undefined || value === spec.const)
      && (!spec.enum || spec.enum.includes(value)), "Invalid argument " + key + ".");
  }
}

function reviewPath(native, args) {
  return subdir(subdir(native.root(), "reviews"), id(args.review_id));
}

function prepare(native, args) {
  const result = makeReview(native.root(), args);
  return { ...result, review_id: path.basename(result.folder) };
}

function interpreter(env) {
  const exe = env.SIEMENS_NX_FIT_PYTHON;
  requireThat(typeof exe === "string" && path.isAbsolute(exe) && !/^[\\/]{2}/.test(exe)
    && /^python(?:3(?:\.\d+)?)?(?:\.exe)?$/i.test(path.basename(exe)) && fs.statSync(exe).isFile(),
    "Configure SIEMENS_NX_FIT_PYTHON with an absolute, trusted Python interpreter containing OCP.");
  return exe;
}

async function runFit(native, args) {
  const folder = reviewPath(native, args);
  const pending = verify(folder, args.request_sha256);
  requireThat(pending.status === "unknown", "A report exists. Prepare a fresh handoff to repeat the measurement.");
  const python = interpreter(native.env);
  const exitCode = await new Promise((resolve, reject) => {
    const child = spawn(python, ["-I", "-B", path.join(packageRoot, "runtime", "check_fit.py"), folder],
      { shell: false, cwd: packageRoot, windowsHide: true, stdio: "ignore", timeout: 300000 });
    child.once("error", () => reject(new Refusal("Unable to launch the configured fit runtime.")));
    child.once("close", resolve);
  });
  requireThat(exitCode === 0 || exitCode === 2, "No reliable fit result. Check OCP, part coverage and the output directory.");
  const result = verify(folder, args.request_sha256);
  requireThat(result.status === (exitCode === 0 ? "pass" : "fail"), "The checker and saved evidence disagree.");
  return { ...result, folder, measurement: "Fresh local Open CASCADE solid check" };
}

async function compareRevisions(native, args) {
  requireThat(args.before_review_id !== args.after_review_id, "Choose two distinct reviews.");
  const [beforeDir, afterDir] = [args.before_review_id, args.after_review_id]
    .map(review_id => reviewPath(native, { review_id }));
  const before = verify(beforeDir, args.before_request_sha256);
  const after = verify(afterDir, args.after_request_sha256);
  requireThat(before.status !== "unknown" && after.status !== "unknown", "Measure both reviews first.");
  requireThat(before.expected_solids[0] === 1 && after.expected_solids[0] === 1,
    "Compare one solid enclosure per revision.");
  requireThat(before.board_sha256 === after.board_sha256 && before.board_revision === after.board_revision
    && before.expected_solids[1] === after.expected_solids[1] && before.minimum_mm === after.minimum_mm,
    "Keep the same board revision, digest, population and clearance requirement.");
  const python = interpreter(native.env);
  const files = [beforeDir, afterDir].map(dir => path.join(dir, "exchange", "enclosure.step"));
  const { stdout } = await promisify(execFile)(python, [
    "-I", "-B", path.join(packageRoot, "runtime", "compare_solids.py"), ...files,
  ], { cwd: packageRoot, shell: false, windowsHide: true, timeout: 300000, maxBuffer: 128 * 1024 })
    .catch(() => { throw new Refusal("Solid comparison failed. Check the OCP runtime and both STEP revisions."); });
  const change = parseJSON(stdout);
  requireThat(change.before_sha256 === before.enclosure_sha256 && change.after_sha256 === after.enclosure_sha256
    && [change.added_mm3, change.removed_mm3].every(v => Number.isFinite(v) && v >= 0)
    && isDeepStrictEqual(before, verify(beforeDir, args.before_request_sha256))
    && isDeepStrictEqual(after, verify(afterDir, args.after_request_sha256)),
    "Evidence changed during the comparison. Recheck both reviews.");
  return { ...change, ...args, before, after,
    material: change.added_mm3 > 0 ? "The new shape requires material absent from the original. Removal alone cannot produce it."
      : "No added material detected. Manufacturing feasibility still needs review.",
    scope: "Fresh two-way STEP difference. Fits are reconciled from the supplied reports. First 16 regions per direction shown." };
}

function describe(result, field = "expressions", index = 0) {
  const { snapshot, source_sha256 } = result;
  const { units, managed, nx_version, bounds_mm, body_count, feature_count } = snapshot;
  const counts = Object.fromEntries(records.map(k => [k, snapshot[k].length]));
  const rows = snapshot[field];
  requireThat(index === 0 || index * 25 < rows.length, "Page outside the selected record set.");
  const start = index * 25;
  return { source_sha256, units, managed, nx_version, bounds_mm, body_count, feature_count,
    counts, field, page: index, items: rows.slice(start, start + 25), next_page: start + 25 < rows.length ? index + 1 : null };
}

export function registry(native = new Native()) {
  const entries = new Map();
  function add(name, description, properties, writable, call, optional = []) {
    const inputSchema = { type: "object", additionalProperties: false, properties,
      required: Object.keys(properties).filter(key => !optional.includes(key)) };
    const annotations = { readOnlyHint: !writable, destructiveHint: false, openWorldHint: false };
    entries.set(name, { definition: { name, description, inputSchema, annotations }, call });
  }
  add("nx_status", "Check operator configuration without starting NX or probing a license.", {}, false, () => {
    let fitConfigured = false;
    try { interpreter(native.env); fitConfigured = true; } catch { /* Optional interpreter. */ }
    return { ...readiness(native.env), fit_interpreter_configured: fitConfigured, ocp: "not probed" };
  });
  add("nx_review_example", "Check packaged Port Shift evidence and the analytic section. No workspace or NX needed.",
    { case_id }, false, args => example(args.case_id), ["case_id"]);
  add("nx_inspect", "Read a staged NX part and page through lengths, bodies or measured faces. Recheck the hash between pages.",
    { part, field: { type: "string", enum: records }, page }, false,
    async a => describe(await native.inspect(a.part), a.field, a.page), ["field", "page"]);
  add("nx_measure", "Measure the NX body envelope and protected cylinders in millimeters. Does not determine assembly fit.",
    { part }, false, async a => {
      const { snapshot, source_sha256 } = await native.inspect(a.part);
      return { source_sha256, ...measure(snapshot) };
    });
  add("nx_export", "Reopen a staged NX part and produce a new STEP and provenance manifest under operations.",
    { part }, true, a => native.execute("export", a.part));
  add("nx_create_fixture", "Author an editable Port Shift test panel in a new NX operation. Requires a licensed local host.",
    {}, true, () => native.execute("fixture"));
  add("nx_plan_change", "Inspect a single named length and preview one copy-only change. The plan expires in ten minutes.",
    { part, expression: { type: "string", pattern: "^[A-Za-z_][A-Za-z0-9_]{0,63}$" }, expected_mm: scalar, value_mm: scalar },
    false, a => native.plan(a));
  add("nx_apply_change", "Consume one reviewed plan. Requires interactive Windows confirmation. Reopen and export a new copy.",
    { operation_id: identifier }, true, a => native.apply(a.operation_id));
  add("nx_operation_status", "Read an existing operation receipt. Never retries a mutation.",
    { operation_id: identifier }, false, a => operationStatus(native.root(), a.operation_id));
  add("nx_prepare_example", "Write the selected example pair and fit request to a new workspace review.",
    { case_id }, true, a => prepare(native, a));
  add("nx_prepare_handoff", "Pair a completed NX export with an identified, already placed populated STEP board under inputs.",
    { operation_id: identifier, ...board }, true, a => prepare(native, a));
  add("nx_prepare_step_pair", "Stage two owner-supplied placed STEP exports for offline review without inferring native history.",
    { enclosure: step, enclosure_revision: revision, enclosure_sha256: digest, enclosure_solids: solidCount, ...board },
    true, a => prepare(native, a));
  add("nx_check_fit", "Measure all solid pairs using local OCP. Preserve the fit and any interference geometry in a new fit folder.",
    review, true, a => runFit(native, a));
  add("nx_verify_handoff", "Reconcile a saved fit report with its original request, pose, file digests and measured solid pairs.",
    review, false, a => verify(reviewPath(native, a), a.request_sha256));
  add("nx_compare_revisions", "Compare two measured single-solid enclosures against one unchanged board. Locate removed and added material with local OCP.",
    { before_review_id: identifier, before_request_sha256: digest, after_review_id: identifier, after_request_sha256: digest },
    false, a => compareRevisions(native, a));
  return {
    list: () => [...entries.values()].map(entry => entry.definition),
    async call(name, args) {
      const entry = entries.get(name);
      requireThat(entry, "Unknown Siemens NX tool.");
      validate(entry.definition.inputSchema, args);
      return entry.call(args);
    },
  };
}

export const version = jsonFile(path.join(packageRoot, ".codex-plugin", "plugin.json")).version;
