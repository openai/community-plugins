// NX parts stay with their owner. Only two explicitly placed STEP files and their
// evidence have to move between the NX and Physical Engineering workstations.
import fs from "node:fs";
import path from "node:path";
import { isDeepStrictEqual } from "node:util";
import { bytes, directory, fresh, id, jsonFile, newId, packageRoot, parseJSON, read,
  requireThat, sha256, subdir, write, writeJSON } from "./files.mjs";
import { checkStep, operationPath, operationStatus, sourceFile, validateSnapshot } from "./native.mjs";

const exampleRoot = path.join(packageRoot, "examples", "port-shift");
export const cases = ["baseline", "shifted", "corrected", "wide", "limit", "contact"];
const near = (a, b) => Number.isFinite(a) && Number.isFinite(b) && Math.abs(a - b) <= 1e-7;
const vec = x => Array.isArray(x) && x.length === 3 && x.every(Number.isFinite);
const count = n => Number.isSafeInteger(n) && n > 0 && n <= 100000;
const length = n => Number.isFinite(n) && n >= 0 && n <= 10000;
const hash = s => typeof s === "string" && /^[a-f0-9]{64}$/.test(s);
const label = s => typeof s === "string" && /^[A-Za-z0-9][A-Za-z0-9._ -]{0,79}$/.test(s);
const pose = { translate_mm: [0, 0, 0], rotate_deg: [0, 0, 0] };

function sample(caseId) {
  requireThat(cases.includes(caseId), "Unknown Port Shift case.");
  const data = jsonFile(path.join(exampleRoot, "cases.json"));
  const entry = data.cases.find(x => x.id === caseId);
  requireThat(data.schema === 1 && data.units === "mm" && data.minimum_mm === 0.5 && entry, "Invalid example.");
  function get(name) {
    requireThat(/^step\/(board|panel)-[a-z]+\.step$/.test(name), "Invalid fixture path.");
    const blob = read(path.join(exampleRoot, name));
    requireThat(sha256(blob) === data.files[name]?.sha256, "Installed STEP digest mismatch. Reinstall a trusted package.");
    return blob;
  }
  const fixed = get(entry.panel), moving = get(entry.board);
  const [width, height] = data.geometry.connector_section_xz_mm;
  const halfSlack = (entry.opening_width_mm - width) / 2;
  const vertical = (data.geometry.aperture_height_mm - height) / 2;
  const offset = entry.connector_x_mm - entry.opening_x_mm;
  const margin = Math.min(halfSlack - Math.abs(offset), vertical);
  const gap = Math.max(0, margin);
  const overlap = Math.max(0, -margin) * data.geometry.panel_size_xyz_mm[1] * height;
  const pass = margin >= data.minimum_mm;
  requireThat(near(entry.signed_margin_mm, margin) && near(entry.measured_mm, gap)
    && near(entry.overlap_mm3, overlap) && entry.status === (pass ? "pass" : "fail"),
    "Example geometry record disagrees with the analytic section.");
  const decision = pass ? { action: "keep", shift_mm: 0 } : {
    action: "review", minimum_shift_mm: Math.sign(offset) * (data.minimum_mm - margin),
    recenter_shift_mm: offset, recentered_gap_mm: Math.min(halfSlack, vertical),
  };
  return { data, entry, decision, fixed, moving };
}

export function example(caseId) {
  return {
    scope: "Synthetic STEP evidence and analytic section check. No live NX or new CAD measurement.",
    brief: "Board B is fixed after the baseline. Keep the mounting pattern and datum. Distinguish new panels from already-cut stock.",
    viewer: path.join(exampleRoot, "index.html"), minimum_mm: 0.5,
    results: (caseId ? [caseId] : cases).map(key => {
      const { data, entry, decision } = sample(key);
      const original = data.cases.find(row => row.id === "shifted");
      const half = entry.opening_width_mm / 2, originalHalf = original.opening_width_mm / 2;
      const commonWidth = Math.max(0, Math.min(originalHalf, entry.opening_x_mm + half)
        - Math.max(-originalHalf, entry.opening_x_mm - half));
      const section = data.geometry.aperture_height_mm * data.geometry.panel_size_xyz_mm[1];
      const from_panel_a = {
        method: "Analytic rectangular cutout. Use nx_compare_revisions for a fresh solid difference.",
        removed_mm3: (entry.opening_width_mm - commonWidth) * section,
        added_mm3: (original.opening_width_mm - commonWidth) * section,
      };
      return { ...entry, decision, from_panel_a, panel_sha256: data.files[entry.panel].sha256,
        board_sha256: data.files[entry.board].sha256 };
    }),
  };
}

function deliver(folder, fixed, moving, manifest, settings) {
  requireThat(label(settings.board_revision) && count(settings.board_solids)
    && length(settings.minimum_mm), "Expected a board revision, solid count and finite nonnegative clearance.");
  checkStep(fixed);
  checkStep(moving);
  requireThat(sha256(fixed) === manifest.step_sha256, "The panel differs from its export manifest.");
  const request = { schema: 1, ...settings, units: "mm", frame: "already-placed", ...pose,
    fixed_sha256: sha256(fixed), moving_sha256: sha256(moving), manifest_sha256: sha256(bytes(manifest)) };
  const dir = fresh(folder);
  const exchange = subdir(dir, "exchange", true), evidence = subdir(dir, "evidence", true);
  write(path.join(exchange, "enclosure.step"), fixed);
  write(path.join(exchange, "board.step"), moving);
  writeJSON(path.join(evidence, "nx-manifest.json"), manifest);
  writeJSON(path.join(evidence, "fit-request.json"), request);
  writeJSON(path.join(dir, "review.json"), { schema: 1, request_sha256: sha256(bytes(request)) });
  return { folder: dir, request_sha256: sha256(bytes(request)), ...verify(dir) };
}

export function exampleHandoff(caseId, folder) {
  const { data, entry, fixed, moving } = sample(caseId);
  return deliver(folder, fixed, moving, {
    schema: 1, kind: "synthetic", case_id: caseId, units: "mm", native_reopened: false,
    provider: "Port Shift", step_sha256: sha256(fixed), source: entry.panel,
    geometry: data.files[entry.panel], datum_xz_mm: data.geometry.datum_xz_mm,
  }, { board_revision: entry.board.split("/")[1], board_solids: data.files[entry.board].solid_count,
    minimum_mm: data.minimum_mm });
}

export function makeReview(root, args) {
  const output = path.join(subdir(root, "reviews", true), newId());
  if (args.case_id) return exampleHandoff(args.case_id, output);
  const board = sourceFile(root, args.board, ".step");
  const moving = read(board);
  requireThat(args.placed === true && args.board_sha256 === sha256(moving),
    "Confirm a common frame and the exact populated board file digest before measuring.");
  const settings = { board_revision: args.board_revision, board_solids: args.board_solids, minimum_mm: args.minimum_mm };
  if (args.enclosure) {
    const enclosure = sourceFile(root, args.enclosure, ".step");
    const fixed = read(enclosure);
    requireThat(sha256(fixed) === args.enclosure_sha256 && !moving.equals(fixed)
      && count(args.enclosure_solids) && label(args.enclosure_revision)
      && read(board).equals(moving) && read(enclosure).equals(fixed), "Check the two distinct STEP revisions and digests.");
    return deliver(output, fixed, moving, {
      schema: 1, kind: "supplied-step", provider: "Owner-supplied STEP", units: "mm", native_reopened: false,
      revision: args.enclosure_revision, step_sha256: args.enclosure_sha256, solid_count: args.enclosure_solids,
    }, settings);
  }
  const receipt = operationStatus(root, args.operation_id);
  requireThat(receipt.state === "completed", "The NX operation must have a completed receipt.");
  const dir = operationPath(root, args.operation_id);
  const manifestFile = read(path.join(dir, "nx-manifest.json"));
  const manifest = parseJSON(manifestFile);
  requireThat(sha256(manifestFile) === receipt.manifest_sha256 && manifest.operation_id === args.operation_id
    && manifest.kind === "nx-export" && manifest.step_sha256 === receipt.step_sha256
    && manifest.candidate_sha256 === receipt.candidate_sha256 && manifest.source_sha256 === receipt.source_sha256
    && manifest.operation === receipt.operation && ["fixture", "export", "edit"].includes(receipt.operation),
    "NX export identity has changed. Re-export.");
  validateSnapshot(manifest.snapshot);
  if (receipt.operation !== "export") {
    requireThat(sha256(read(path.join(dir, "candidate.prt"))) === receipt.candidate_sha256,
      "The saved native candidate differs from the reopened part. Reinspect and export again.");
  }
  requireThat(read(board).equals(moving), "Board changed while preparing the handoff.");
  // Preserve full expression metadata in the local operation only.
  const exchangeManifest = { ...manifest, snapshot: { ...manifest.snapshot, expressions: [] },
    expressions_omitted: true, operation_manifest_sha256: receipt.manifest_sha256 };
  return deliver(output, read(path.join(dir, "enclosure.step")), moving, exchangeManifest, settings);
}

// Verifies consistency with the request; a supplied report is not a fresh kernel run.
function reconcileFit(folder, request, fixedCount, requestHash) {
  const expectedPairs = fixedCount * request.board_solids;
  const fit = subdir(folder, "fit");
  const reportData = read(path.join(fit, "fit.json"), 8 * 1024 * 1024);
  const report = parseJSON(reportData);
  const { summary, settings, pairs, inputs } = report;
  requireThat(inputs?.fixed?.sha256 === request.fixed_sha256 && inputs?.moving?.sha256 === request.moving_sha256
    && summary?.minimum_mm === request.minimum_mm && settings?.min_mm === request.minimum_mm
    && isDeepStrictEqual(settings.translate_mm, pose.translate_mm)
    && isDeepStrictEqual(settings.rotate_deg, pose.rotate_deg) && settings.sweep_radius_mm === null
    && settings.radial_play_mm === 0 && settings.axial_play_mm === 0,
    "Fit inputs, limit or installed pose differ from the request.");
  requireThat(Array.isArray(pairs) && pairs.length === expectedPairs && pairs.length > 0, "Incomplete solid coverage.");
  let minimum = Infinity, collisions = 0, volume = 0, limiting;
  const standalone = Object.hasOwn(report, "engine");
  if (standalone) {
    requireThat(report.schema === 1 && report.request_sha256 === requestHash
      && inputs.fixed.solid_count === fixedCount && inputs.moving.solid_count === request.board_solids,
      "Standalone measurements do not match this request.");
  } else {
    requireThat(inputs.fixed.file === "enclosure.step" && inputs.moving.file === "board.step",
      "Expected Physical Engineering measurements from the exchanged files.");
  }
  const keys = new Set(), left = new Set(), right = new Set();
  for (const pair of pairs) {
    const key = JSON.stringify([pair?.fixed, pair?.moving, pair?.solid_indices]);
    requireThat(!keys.has(key) && typeof pair?.fixed === "string" && typeof pair?.moving === "string"
      && Array.isArray(pair.solid_indices) && pair.solid_indices.length === 2 && pair.solid_indices.every(count)
      && Number.isFinite(pair.distance_mm) && pair.distance_mm >= 0
      && Array.isArray(pair.closest_mm) && pair.closest_mm.length === 2 && pair.closest_mm.every(vec)
      && Array.isArray(pair.intersections), "Invalid or duplicate solid measurement.");
    keys.add(key);
    left.add(JSON.stringify([pair.fixed, pair.solid_indices[0]]));
    right.add(JSON.stringify([pair.moving, pair.solid_indices[1]]));
    const [a, b] = pair.closest_mm;
    const distance = Math.hypot(...a.map((x, i) => x - b[i]));
    requireThat(pair.intersections.length > 0 || Math.abs(distance - pair.distance_mm) <= 1e-6,
      "Closest points disagree with separation.");
    // A touching pair and an actual clash both have zero separation. Name
    // the interference first even if the STEP reader returned contact first.
    if (pair.distance_mm < minimum || (pair.distance_mm === minimum
      && !limiting.intersections.length && pair.intersections.length)) {
      minimum = pair.distance_mm;
      limiting = pair;
    }
    for (const patch of pair.intersections) {
      requireThat(pair.distance_mm === 0 && Number.isFinite(patch?.volume_mm3) && patch.volume_mm3 > 0
        && Array.isArray(patch.bounds_mm) && patch.bounds_mm.length === 2 && patch.bounds_mm.every(vec)
        && patch.bounds_mm[0].every((x, axis) => x < patch.bounds_mm[1][axis]),
        "Invalid interference evidence.");
      collisions++;
      volume += patch.volume_mm3;
    }
  }
  requireThat(left.size === fixedCount && right.size === request.board_solids,
    "Pair inventory disagrees with the expected solids.");
  const clears = minimum >= request.minimum_mm || (minimum > 0 && request.minimum_mm - minimum <= 1e-9);
  const status = !collisions && clears ? "pass" : "fail";
  requireThat(near(minimum, summary.measured_mm) && collisions === summary.overlap_count
    && near(volume, summary.pairwise_overlap_mm3) && status === summary.status,
    "Fit summary disagrees with the individual measurements.");
  for (const name of collisions ? ["fit.step", "interference.step"] : ["fit.step"]) {
    const geometry = read(path.join(fit, name));
    checkStep(geometry);
    if (standalone) requireThat(report.outputs?.[name]?.sha256 === sha256(geometry), "Fit output digest mismatch.");
  }
  requireThat(collisions || !fs.existsSync(path.join(fit, "interference.step")), "Unexpected interference export.");
  return { status, fit_sha256: sha256(reportData), measured_mm: minimum, overlap_count: collisions, pairwise_overlap_mm3: volume,
    limiting_pair: [limiting.fixed, limiting.moving], closest_mm: limiting.closest_mm,
    first_interference_bounds_mm: limiting.intersections[0]?.bounds_mm ?? null,
    output_digests_verified: standalone, solid_pairs: pairs.length,
    preview_check: standalone ? "Matched the standalone report." : "Use the separate Physical Engineering exchange record.",
    method: "Checked supplied solid-pair report against the two input hashes, pose and requested minimum." };
}

export function verify(folder, expectedDigest) {
  const project = directory(folder);
  const exchange = subdir(project, "exchange"), evidence = subdir(project, "evidence");
  const receipt = jsonFile(path.join(project, "review.json"));
  const requestData = read(path.join(evidence, "fit-request.json"));
  const manifestData = read(path.join(evidence, "nx-manifest.json"));
  const request = parseJSON(requestData), manifest = parseJSON(manifestData);
  requireThat(receipt?.schema === 1 && receipt.request_sha256 === sha256(requestData)
    && (expectedDigest === undefined || expectedDigest === receipt.request_sha256)
    && request?.schema === 1 && request.manifest_sha256 === sha256(manifestData) && manifest?.schema === 1
    && request.units === "mm" && manifest.units === "mm" && request.frame === "already-placed"
    && isDeepStrictEqual(request.translate_mm, pose.translate_mm) && isDeepStrictEqual(request.rotate_deg, pose.rotate_deg)
    && length(request.minimum_mm) && count(request.board_solids) && label(request.board_revision),
    "Invalid, stale or mismatched handoff request.");
  const fixed = read(path.join(exchange, "enclosure.step")), moving = read(path.join(exchange, "board.step"));
  requireThat(sha256(fixed) === request.fixed_sha256 && request.fixed_sha256 === manifest.step_sha256
    && sha256(moving) === request.moving_sha256, "The reviewed STEP pair has changed.");
  checkStep(fixed);
  checkStep(moving);
  let fixedCount, expected;
  if (manifest.kind === "synthetic") {
    const { data, entry } = sample(manifest.case_id);
    requireThat(data.files[entry.panel].sha256 === request.fixed_sha256
      && data.files[entry.board].sha256 === request.moving_sha256 && request.minimum_mm === 0.5
      && request.board_solids === data.files[entry.board].solid_count
      && manifest.native_reopened === false, "Example case does not match the package.");
    fixedCount = data.files[entry.panel].solid_count;
    expected = entry;
  } else if (manifest.kind === "supplied-step") {
    requireThat(manifest.native_reopened === false && manifest.provider === "Owner-supplied STEP"
      && count(manifest.solid_count) && label(manifest.revision) && request.fixed_sha256 !== request.moving_sha256,
      "Unrecognized supplied STEP evidence.");
    fixedCount = manifest.solid_count;
  } else {
    requireThat(manifest.kind === "nx-export" && manifest.mode === "file"
      && manifest.native_reopened === true && manifest.provider === "NXOpen batch"
      && hash(manifest.candidate_sha256) && id(manifest.operation_id)
      && manifest.nx_version === manifest.snapshot?.nx_version, "Unrecognized NX evidence.");
    fixedCount = validateSnapshot(manifest.snapshot).body_count;
  }
  const result = { kind: manifest.kind, request_sha256: receipt.request_sha256, files_match: true,
    enclosure_sha256: request.fixed_sha256, board_sha256: request.moving_sha256, board_revision: request.board_revision,
    minimum_mm: request.minimum_mm, expected_solids: [fixedCount, request.board_solids], status: "unknown",
    scope: "Nominal placed STEP pair only. Confirm revision, datum and coverage with the source owner." };
  if (!fs.existsSync(path.join(project, "fit"))) return { ...result, reason: "No fit report yet." };
  const measured = reconcileFit(project, request, fixedCount, receipt.request_sha256);
  if (expected) requireThat(measured.status === expected.status && near(expected.measured_mm, measured.measured_mm)
    && near(expected.overlap_mm3, measured.pairwise_overlap_mm3), "Measured result disagrees with the reference case.");
  return { ...result, ...measured };
}
