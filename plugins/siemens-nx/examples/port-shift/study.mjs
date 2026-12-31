// A fresh, portable engineering review. This path never starts the native provider.
import path from "node:path";
import { fresh, requireThat, write, writeJSON } from "../../runtime/files.mjs";
import { Native } from "../../runtime/native.mjs";
import { registry, version } from "../../runtime/tools.mjs";

const order = ["baseline", "shifted", "contact", "limit", "corrected", "wide"];
const labels = ["Board A · panel A", "Board B · panel A", "Move +0.50 mm", "Move +1.00 mm",
  "Move +2.00 mm", "Existing wide panel"];
const close = (a, b) => Math.abs(a - b) < 1e-6;

function markdown({ fits, differences, minimum_mm }) {
  const table = order.map((id, index) => {
    const fit = fits[id], delta = differences[id];
    const folder = "reviews/" + fit.review_id + "/fit/";
    const common = fit.overlap_count ? "[" + fit.pairwise_overlap_mm3.toFixed(2) + "](" + folder + "interference.step)" : "0.00";
    return "| [" + labels[index] + "](" + folder + "fit.step) | [" + fit.status.toUpperCase() + "](" +
      folder + "fit.json) | " + fit.measured_mm.toFixed(2) + " | " + common + " | " +
      (delta ? delta.removed_mm3.toFixed(2) + " | " + delta.added_mm3.toFixed(2) : "— | —") + " |";
  });
  return [
    "# Can we keep the panels?",
    "",
    "The connector moved 2 mm. Hold panel A for Board B. The wide variant clears as supplied. For new panels with a 13 mm opening, center the cutout on J1.",
    "",
    "## Measured alternatives",
    "",
    "After the baseline, all cases use the same installed Board B and a " + minimum_mm.toFixed(2) + " mm minimum gap. The last two columns compare panel material against panel A. Select a design for its STEP assembly or a verdict for the measured pairs.",
    "",
    "| Design | Fit | Gap (mm) | Overlap (mm³) | Removed (mm³) | Added (mm³) |",
    "| --- | --- | ---: | ---: | ---: | ---: |",
    ...table,
    "",
    "## Engineering decision",
    "",
    "- Confirm the connector move with the interface owner. If J1 is frozen, return the board change for review before changing the panel.",
    "- **New production.** A +1 mm move has no margin above the requirement. The +2 mm option restores 1.50 mm clearance. For the native exercise, review port_center_x from 0 to 2 mm on a copy.",
    "- **Existing stock.** The centered opening needs " + differences.corrected.added_mm3.toFixed(2) +
      " mm³ of material on the left. Cutting away the right wall alone cannot make that shape. Widening is a separate design decision that needs its own approval.",
    "- **Existing wide variant.** Keep it unchanged if that variant is allowed. Its opening is 16 mm wide.",
    "",
    "Board B SHA-256  \n" + fits.shifted.board_sha256,
    "",
    "The [measurement record](change-review.json) includes original request digests and both directions of each solid comparison. These are new Open CASCADE measurements of synthetic STEP models. No native NX session ran. Tolerances, plug access, insertion and hardware fit remain unverified.",
    "",
  ].join("\n");
}

export async function runStudy(destination) {
  const python = process.env.SIEMENS_NX_FIT_PYTHON;
  requireThat(python, "Set SIEMENS_NX_FIT_PYTHON to the standalone OCP interpreter.");
  const folder = fresh(destination);
  const tools = registry(new Native({ SIEMENS_NX_WORKSPACE: folder, SIEMENS_NX_FIT_PYTHON: python }));
  const reference = await tools.call("nx_review_example", {});
  const fits = {}, differences = {};
  for (const id of order) {
    const { review_id, request_sha256 } = await tools.call("nx_prepare_example", { case_id: id });
    const keys = { review_id, request_sha256 };
    await tools.call("nx_check_fit", keys);
    const fit = await tools.call("nx_verify_handoff", keys);
    requireThat(fit.output_digests_verified && fit.solid_pairs === 17 && fit.limiting_pair[1] === "moving/J1[1]",
      "Check the limiting component and solid coverage.");
    fits[id] = { review_id, ...fit };
    if (id === "baseline" || id === "shifted") continue;
    const result = await tools.call("nx_compare_revisions", {
      before_review_id: fits.shifted.review_id, before_request_sha256: fits.shifted.request_sha256,
      after_review_id: review_id, after_request_sha256: request_sha256,
    });
    const expected = reference.results.find(row => row.id === id).from_panel_a;
    requireThat(close(result.removed_mm3, expected.removed_mm3) && close(result.added_mm3, expected.added_mm3),
      "The solid differences disagree with the design section.");
    differences[id] = result;
  }
  const record = { schema: 1, plugin_version: version, scope: "Synthetic STEP, nominal installed position",
    native_nx_executed: false, minimum_mm: reference.minimum_mm, fits, differences };
  writeJSON(path.join(folder, "change-review.json"), record);
  write(path.join(folder, "change-review.md"), markdown(record));
  return { report: path.join(folder, "change-review.md"), measurements: path.join(folder, "change-review.json"),
    scope: record.scope, native_nx_executed: false, cases: order.length, comparisons: Object.keys(differences).length };
}
