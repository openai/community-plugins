// One NXOpen batch process per step. Raw journals, flags and executables are never tool inputs.
import fs from "node:fs";
import path from "node:path";
import os from "node:os";
import { spawn } from "node:child_process";
import { isDeepStrictEqual } from "node:util";
import { directory, fileName, fresh, id, jsonFile, newId, packageRoot, read, Refusal,
  requireThat, sha256, subdir, workspace, write, writeJSON } from "./files.mjs";

const journal = path.join(packageRoot, "runtime", "nx_journal.py");
const planAge = 10 * 60 * 1000;
const finiteArray = (x, n) => Array.isArray(x) && x.length === n && x.every(Number.isFinite);
const lengthName = /^[A-Za-z_][A-Za-z0-9_]{0,63}$/;
const sameNumber = (a, b) => Math.abs(a - b) <= 1e-6;
const positiveId = n => Number.isSafeInteger(n) && n > 0;

function trustedRunner(env) {
  requireThat(process.platform === "win32", "NX batch operations require a licensed Windows NX 2512 host.");
  const runner = env.SIEMENS_NX_RUNNER;
  requireThat(runner && /^[a-z]:\\/i.test(runner) && /\\nxbin\\run_journal\.exe$/i.test(runner),
    "Set SIEMENS_NX_RUNNER to the absolute Siemens NXBIN\\run_journal.exe path.");
  directory(path.dirname(runner));
  requireThat(/^[a-f0-9]{64}$/i.test(env.SIEMENS_NX_RUNNER_SHA256 || "") &&
    sha256(read(runner)) === env.SIEMENS_NX_RUNNER_SHA256.toLowerCase(),
    "The Siemens launcher does not match the operator's pinned SHA-256. Verify the installation.");
  return runner;
}

export function readiness(env) {
  let project = false, configured = false;
  const issues = [];
  try { workspace(env.SIEMENS_NX_WORKSPACE); project = true; }
  catch { issues.push("Set SIEMENS_NX_WORKSPACE to a dedicated local directory."); }
  try { trustedRunner(env); configured = true; }
  catch (e) { issues.push(e instanceof Refusal ? e.message : "Check the NX launcher path and digest."); }
  return { plugin: "siemens-nx", offline_example: true, workspace_configured: project,
    provider: "NXOpen batch", target: "Windows, NX 2512, file-managed millimeter solid parts",
    runner_verified: configured, license: "not probed", native_qualified: false,
    native_edits_enabled: configured && project && env.SIEMENS_NX_ALLOW_EDIT === "1",
    live_desktop_session: false, issues };
}

export function validateSnapshot(s) {
  requireThat(s && s.units === "mm" && s.managed === false && typeof s.nx_version === "string"
    && /^2512(?:\.\d+)*$/.test(s.nx_version) && positiveId(s.body_count)
    && finiteArray(s.bounds_mm, 6) && s.bounds_mm.slice(0, 3).every((x, i) => x < s.bounds_mm[i + 3])
    && Number.isSafeInteger(s.feature_count) && s.feature_count >= 0 && Array.isArray(s.protected_cylinders)
    && Array.isArray(s.planar_faces) && s.planar_faces.every(face => ["x", "y", "z"].includes(face?.axis)
      && finiteArray(face.bounds_mm, 6))
    && Array.isArray(s.expressions) && Array.isArray(s.bodies)
    && s.bodies.every(body => positiveId(body?.face_count) && finiteArray(body.bounds_mm, 6)) && s.bodies.length === s.body_count,
    "Incomplete or unsupported NX snapshot. Expected an unmanaged NX 2512 millimeter solid part.");
  const names = new Set();
  for (const item of s.expressions) {
    requireThat(item && typeof item.name === "string" && !names.has(item.name)
      && Number.isFinite(item.value_mm) && typeof item.editable === "boolean", "Invalid or ambiguous expression.");
    names.add(item.name);
  }
  for (const cylinder of s.protected_cylinders) {
    requireThat(cylinder && finiteArray(cylinder.axis, 3) && finiteArray(cylinder.center_mm, 3)
      && finiteArray(cylinder.span_mm, 2) && Number.isFinite(cylinder.radius_mm) && cylinder.radius_mm > 0,
      "Invalid protected cylindrical geometry.");
  }
  return s;
}

export function validateResponse(data, request) {
  requireThat(data?.schema === 1 && data.request_id === request.request_id
    && data.operation === request.operation, "Unexpected NX response identity.");
  if (data.status === "error") {
    const code = /^[a-z0-9_]{1,64}$/i.test(data.error_code) ? data.error_code : "journal_error";
    throw new Refusal("NX refused the operation (" + code + "). See the local NX installation and qualification guide.");
  }
  requireThat(data.status === "ok", "Inconclusive NX response.");
  return validateSnapshot(data.snapshot);
}

export class Uncertain extends Refusal {}

function runProcess(executable, input) {
  return new Promise((resolve, reject) => {
    const child = spawn(executable, [journal, "-args", input], {
      cwd: path.dirname(executable), shell: false, windowsHide: true, stdio: "ignore",
    });
    const timer = setTimeout(() => {
      child.unref();
      reject(new Uncertain("NX completion is unknown. Reconcile the operation and its lock before further work."));
    }, 10 * 60 * 1000);
    child.once("error", () => { clearTimeout(timer); reject(new Refusal("Siemens run_journal could not start.")); });
    child.once("close", code => {
      clearTimeout(timer);
      if (code === 0) resolve();
      else reject(new Refusal("NX exited without success. Check the NX installation, mode, permissions and license."));
    });
  });
}

export function checkStep(buffer) {
  requireThat(buffer.length > 128 && buffer.subarray(0, 1024).toString("latin1").trimStart().startsWith("ISO-10303-21;")
    && buffer.subarray(-1024).toString("latin1").trimEnd().endsWith("END-ISO-10303-21;"),
    "Expected a complete STEP Part 21 exchange file.");
  // Reject header-only and surface-only transfers before claiming an export.
  // This lexical check cannot replace opening the STEP in an independent kernel.
  const text = buffer.toString("latin1");
  requireThat(/=\s*(?:MANIFOLD_SOLID_BREP|BREP_WITH_VOIDS)\s*\(/i.test(text)
    && /=\s*ADVANCED_FACE\s*\(/i.test(text), "Expected solid STEP B-rep and face records.");
}

// The temporary directory is private to this invocation. On timeout, leave it untouched
// because a licensed process may still hold the part. Never overwrite an input.
export async function dispatch(env, operation, requestId, source, edit = {}) {
  const executable = trustedRunner(env);
  const work = fs.mkdtempSync(path.join(os.tmpdir(), "nx-codex-"));
  let uncertain = false;
  try {
    const part = path.join(work, "part.prt");
    if (source) write(part, source);
    const request = { schema: 1, operation, request_id: requestId, ...edit };
    const input = path.join(work, "request.json");
    writeJSON(input, request);
    await runProcess(executable, input);
    const snapshot = validateResponse(jsonFile(path.join(work, "result.json")), request);
    const candidate = read(part);
    if (operation === "inspect" || operation === "export")
      requireThat(candidate.equals(source), "NX unexpectedly changed its staged source during a read.");
    if (operation === "edit") requireThat(!candidate.equals(source), "NX did not persist the change.");
    const step = operation === "export" ? read(path.join(work, "part.step")) : undefined;
    if (step) checkStep(step);
    return { snapshot, candidate, step };
  } catch (e) {
    uncertain = e instanceof Uncertain;
    if (uncertain) throw new Uncertain(e.message + " Local staging directory: " + work);
    throw e;
  } finally {
    if (!uncertain) fs.rmSync(work, { recursive: true, force: true });
  }
}

function expression(snapshot, name) {
  requireThat(typeof name === "string" && lengthName.test(name), "Use a single named NX length expression.");
  const item = snapshot.expressions.find(x => x.name === name);
  requireThat(item?.editable, "Only an editable, unlocked, independent length literal is eligible.");
  return item;
}

function conserved(before, after) {
  requireThat(before.nx_version === after.nx_version && after.body_count === before.body_count
    && after.feature_count === before.feature_count && after.bounds_mm.every((x, i) => sameNumber(x, before.bounds_mm[i]))
    && isDeepStrictEqual(before.protected_cylinders, after.protected_cylinders),
    "The NX build, feature/solid count, outside bounds or protected cylinders changed. No candidate released.");
}

function liveChangeAllowed(env) {
  requireThat(env.SIEMENS_NX_ALLOW_EDIT === "1", "Native changes are disabled. An operator must enable the edit preview.");
}

export function measure(snapshot) {
  const box = snapshot.bounds_mm;
  return { units: "mm", method: "NX body bounds and cylindrical surfaces", bounds_mm: box,
    spans_mm: box.slice(3).map((v, i) => v - box[i]), protected_cylinders: snapshot.protected_cylinders,
    scope: "Envelope measurements only. Use the actual solids for clearance and overlap." };
}

export function sourceFile(root, name, ext = ".prt") {
  return path.join(subdir(root, "inputs"), fileName(name, ext));
}

export function operationPath(root, operationId) {
  return subdir(subdir(root, "operations"), id(operationId));
}

export function operationStatus(root, operationId) {
  const folder = operationPath(root, operationId);
  for (const state of ["completed", "uncertain", "failed", "started"]) {
    const file = path.join(folder, state + ".json");
    if (fs.existsSync(file)) {
      const record = jsonFile(file);
      requireThat(record?.operation_id === operationId && record.state === state, "Invalid operation receipt.");
      return { ...record, folder };
    }
  }
  throw new Refusal("Incomplete operation. Reconcile the local job before retrying.");
}

// One exclusive lease per designated workspace, shared by all Codex processes.
// Only the process that created it may release it. Never steal a stale lease.
async function leased(root, operationId, fn) {
  const lock = path.join(root, ".siemens-nx.lock");
  try { writeJSON(lock, { operation_id: operationId, pid: process.pid, started: new Date().toISOString() }); }
  catch (e) {
    if (e.code === "EEXIST") throw new Refusal("Workspace busy or awaiting recovery. Check .siemens-nx.lock and operation status.");
    throw e;
  }
  let release = true;
  try { return await fn(); }
  catch (error) { if (error instanceof Uncertain) release = false; throw error; }
  finally {
    if (release && jsonFile(lock).operation_id === operationId) fs.unlinkSync(lock);
  }
}

export class Native {
  #plans = new Map();
  constructor(env = process.env, run = dispatch) {
    this.env = env;
    this.run = run;
  }
  root() { return workspace(this.env.SIEMENS_NX_WORKSPACE); }

  async inspect(name) {
    const root = this.root();
    const operationId = newId();
    return leased(root, operationId, async () => {
      const file = sourceFile(root, name);
      const data = read(file);
      try {
        const { snapshot } = await this.run(this.env, "inspect", operationId, data);
        requireThat(read(file).equals(data), "Source changed during inspection.");
        return { source_sha256: sha256(data), snapshot: validateSnapshot(snapshot) };
      } catch (error) {
        if (!(error instanceof Uncertain)) throw error;
        // Keep the lease even if the filesystem cannot persist the recovery record.
        try {
          const out = fresh(path.join(subdir(root, "operations", true), operationId));
          writeJSON(path.join(out, "uncertain.json"), { operation_id: operationId, operation: "inspect",
            state: "uncertain", source_sha256: sha256(data), at: new Date().toISOString(), reason: error.message });
        } catch {
          throw new Uncertain(error.message + " Cannot save receipt. Inspect the lock for operation " + operationId + ".");
        }
        throw new Uncertain(error.message + " Operation " + operationId + ".");
      }
    });
  }

  async plan({ part, expression: name, value_mm, expected_mm }) {
    liveChangeAllowed(this.env);
    requireThat(typeof name === "string" && lengthName.test(name), "Use a single named NX length expression.");
    requireThat(Number.isFinite(value_mm) && Math.abs(value_mm) <= 10000
      && Number.isFinite(expected_mm) && Math.abs(expected_mm) <= 10000 && Math.abs(value_mm - expected_mm) <= 100
      && !sameNumber(expected_mm, value_mm), "Use a different finite target within ±100 mm of the old value and ±10000 mm overall.");
    const { source_sha256, snapshot } = await this.inspect(part);
    requireThat(expression(snapshot, name).value_mm === expected_mm, "Unexpected old expression value.");
    const now = Date.now();
    for (const [key, spec] of this.#plans) if (spec.deadline < now) this.#plans.delete(key);
    requireThat(this.#plans.size < 32, "Too many pending plans. Restart the session or let old plans expire.");
    const operation_id = newId();
    const deadline = now + planAge;
    const change = { expression: name, expected_mm, value_mm };
    this.#plans.set(operation_id, { part, source_sha256, snapshot, change, deadline });
    return { operation_id, part, source_sha256, change, dependencies: expression(snapshot, name), expires_at: new Date(deadline).toISOString(),
      output: "operations/" + operation_id + "/candidate.prt", protected: measure(snapshot),
      action: "Review the exact delta. Apply once in this session. The Windows user must also confirm in NX." };
  }

  async apply(operationId) {
    liveChangeAllowed(this.env);
    const plan = this.#plans.get(id(operationId));
    this.#plans.delete(operationId);
    requireThat(plan && plan.deadline > Date.now(), "Unknown, expired or already consumed plan. Reinspect before planning.");
    return this.execute("edit", plan.part, operationId, plan);
  }

  async execute(operation, name, operationId = newId(), plan) {
    requireThat(["edit", "export", "fixture"].includes(operation) && (operation !== "edit" || plan), "Unsupported operation.");
    const root = this.root();
    return leased(root, operationId, async () => {
      const out = fresh(path.join(subdir(root, "operations", true), id(operationId)));
      const receipt = { operation_id: operationId, operation };
      const mark = (state, details = {}) => writeJSON(path.join(out, state + ".json"),
        { ...receipt, state, at: new Date().toISOString(), ...details });
      mark("started");
      try {
        const file = operation === "fixture" ? null : sourceFile(root, name);
        const original = file && read(file);
        const sourceHash = file && sha256(original);
        const invoke = async (task, input, args) => {
          const r = await this.run(this.env, task, task === "edit" ? operationId : newId(), input, args);
          validateSnapshot(r.snapshot);
          if (file) requireThat(read(file).equals(original), "Source changed during the operation.");
          return r;
        };
        let candidate = original, change = null, before;
        if (operation === "edit") {
          requireThat(sourceHash === plan.source_sha256, "The planned source has changed.");
          before = (await invoke("inspect", original)).snapshot;
          requireThat(isDeepStrictEqual(before, plan.snapshot) && Date.now() < plan.deadline,
            "Part snapshot changed or plan expired. Inspect and plan again.");
          change = plan.change;
          candidate = (await invoke("edit", original, { ...change, expires_ms: plan.deadline })).candidate;
          requireThat(Date.now() < plan.deadline, "The edit plan expired during confirmation.");
          requireThat(!candidate.equals(original), "Candidate is unchanged.");
        } else if (operation === "fixture") {
          candidate = (await invoke("fixture")).candidate;
        }
        const snapshot = (await invoke("inspect", candidate)).snapshot;
        if (before) {
          conserved(before, snapshot);
          requireThat(expression(snapshot, change.expression).value_mm === change.value_mm,
            "The saved expression did not survive reopening.");
        }
        const exported = await invoke("export", candidate);
        requireThat(isDeepStrictEqual(exported.snapshot, snapshot), "Model changed between inspection and export.");
        checkStep(exported.step);
        if (plan) requireThat(Date.now() < plan.deadline, "The edit plan expired before publication.");
        const manifest = {
          schema: 1, kind: "nx-export", provider: "NXOpen batch", operation_id: operationId,
          nx_version: snapshot.nx_version, mode: "file", units: "mm", frame: "part-absolute",
          created_utc: new Date().toISOString(), operation, revision: sha256(candidate), clean_on_reopen: true,
          protected_comparison: before ? "matched envelope, body and feature counts, cylindrical descriptors" : "no change requested",
          source_sha256: sourceHash, candidate_sha256: sha256(candidate), change,
          native_reopened: true, snapshot, translator: "NX STEP AP242", step_sha256: sha256(exported.step),
          coverage: "solid bodies of one self-contained part", step_geometry: "awaiting independent review",
        };
        write(path.join(out, "enclosure.step"), exported.step);
        if (operation !== "export") write(path.join(out, "candidate.prt"), candidate);
        writeJSON(path.join(out, "nx-manifest.json"), manifest);
        const details = { source_sha256: sourceHash, candidate_sha256: manifest.candidate_sha256,
          manifest_sha256: sha256(read(path.join(out, "nx-manifest.json"))), step_sha256: manifest.step_sha256 };
        mark("completed", details);
        return { ...receipt, ...details, folder: out, state: "completed", native_reopened: true,
          engineering_result: "unverified", change, measurement: measure(snapshot) };
      } catch (e) {
        try {
          mark(e instanceof Uncertain ? "uncertain" : "failed", { reason: e instanceof Refusal ? e.message : "Native operation failed." });
        } catch {
          throw new Uncertain("Could not record the failure. Reconcile operation " + operationId + " before continuing.");
        }
        throw new (e instanceof Uncertain ? Uncertain : Refusal)(
          (e instanceof Refusal ? e.message : "Native operation failed.") + " Operation " + operationId + ".");
      }
    });
  }
}
