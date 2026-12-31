# Handoff and verification

The NX owner keeps the editable part. The reviewer needs one folder containing two **already placed millimeter solids or solid assemblies** and a versioned request. Give the reviewer the original request SHA-256 separately through a trusted channel. Check model ownership and sharing rights first.

## Choose the source

| Tool | Inputs |
| --- | --- |
| `nx_prepare_example` | One `case_id` from [The 2 mm shift](../examples/port-shift/README.md) |
| `nx_prepare_handoff` | A completed `operation_id` plus the board fields below |
| `nx_prepare_step_pair` | Supplied enclosure and board fields below. No NX session or native provenance is assumed |

Place supplied files directly under the configured `inputs` directory. Confirm the owner-approved revisions and SHA-256 values, body counts, axes, origin, handedness and one asymmetric datum on each model. Make sure the board includes all components relevant to the question. The fit uses the delivered pose with zero translation and rotation. Do not move or mirror a board to get a better answer. If placement or coverage is unknown, stop and request the missing export or configuration.

For example, copy the packaged [panel A](../examples/port-shift/step/panel-a.step) and [board B](../examples/port-shift/step/board-b.step) into a fresh workspace's `inputs` folder. Compare their hashes with [cases.json](../examples/port-shift/cases.json). From the plugin root in a POSIX shell, the following request exercises the owner-supplied path.

```sh
node runtime/cli.mjs call nx_prepare_step_pair '{
  "enclosure":"panel-a.step","enclosure_revision":"A","enclosure_solids":1,
  "enclosure_sha256":"6a39e898ef9493e4f22dbe881fb14574e0d2d54391c1f7df6c39d29267cc85a7",
  "board":"board-b.step","board_revision":"B","board_solids":17,
  "board_sha256":"101974b42a5bb339c5ffc8324ed634e122a28df53c1332c35555c9673b5ae311",
  "placed":true,"minimum_mm":0.5
}'
```

A pending result has `status: "unknown"`. Retain `review_id`, `folder` and `request_sha256`. Use the ID and digest for both MCP fit tools. Transfer the entire folder to a new location for a second measurement. Keep the first run separate. For the same inputs, create a new review or copy just the original evidence, receipt and exchange files into an empty folder.

## What travels

```text
review.json                     SHA-256 of the original request
evidence/fit-request.json       board revision, both STEP hashes, minimum, pose, manifest hash
evidence/nx-manifest.json       source type, fixed body identity and export evidence
exchange/enclosure.step         fixed body or bodies
exchange/board.step             populated board in installed position
fit/fit.json                    settings, input digests, every measured pair and result
fit/fit.step                    combined preview
fit/interference.step           shared material, only for positive intersections
```

Schema 1 recognizes `synthetic`, `supplied-step` and `nx-export`. Only the last records a reopened NX candidate. Its source and candidate SHA-256 values identify the exact revisions. The transfer omits the full expression inventory. It retains dimensional evidence and any edited expression name. Review these fields before sharing. The full operation manifest and `.prt` remain on the owner workstation. File checks identify changes relative to the receipt. They cannot authenticate the original author, prove the intended revision is current or establish the model's physical accuracy.

## Measure with the standalone checker

After [setup](../README.md#measure-a-pair-of-step-files), run `nx_check_fit` or use the command below. Use a trusted, absolute physical path in `REVIEW` and the original digest in `REQUEST_SHA256`. Work in a directory with no existing `fit` folder.

```sh
"$SIEMENS_NX_FIT_PYTHON" -I -B runtime/check_fit.py "$REVIEW"
node runtime/cli.mjs verify "$REVIEW" "$REQUEST_SHA256"
```

The checker reopens the STEP, rejects non-solid or incomplete coverage, measures every solid pair and computes a Boolean common volume even if one solid encloses another. It writes the report last and reopens its previews. It supports 1 to 10,000 pairs. Inputs are limited to 256 MiB each. Use trusted CAD only. No sweep, assembly motion or tolerance distribution is modeled. The standalone checker and Physical Engineering both use Open CASCADE and may share kernel limitations.

## Measure with Physical Engineering

On the receiving host, set `PE_PLUGIN` to the installed Physical Engineering plugin and `PE_RUNTIME` to its prepared CAD runtime. Work at the review root. Check that the request hashes match before measurement. Use `shasum -a 256` or an equivalent trusted utility. The example uses a 0.5 mm minimum. Substitute the original value for other requests.

```sh
cd "$REVIEW"
shasum -a 256 evidence/*.json exchange/*.step
python3 "$PE_PLUGIN/scripts/engineering.py" inspect-step exchange/enclosure.step --runtime "$PE_RUNTIME"
python3 "$PE_PLUGIN/scripts/engineering.py" inspect-step exchange/board.step --runtime "$PE_RUNTIME"
```

Stop on any inspection issue. Check the inventories, named occurrences and bounds against the request. For Port Shift expect one fixed solid, 17 moving solids, the panel indexing hole at X = −12 and Z = 6 mm, and J1 centered on X = +2 mm for board B. Then run the fit as a separate command.

```sh
python3 "$PE_PLUGIN/scripts/engineering.py" assembly-fit exchange/enclosure.step exchange/board.step fit --min-mm 0.5 --runtime "$PE_RUNTIME"
```

Exit 0 means a nominal pass, 2 means a measured failure, and 1 means a refused or incomplete run. Preserve the failure evidence. Verify `fit/fit.json`, the limiting pair and the preview. For an overlap, include `--output fit/interference.step` in the record as well.

```sh
python3 "$PE_PLUGIN/scripts/exchange.py" record . nx-fit-b --source "Port Shift, panel A, board B, installed, 0.5 mm" \
  --input evidence/nx-manifest.json --input evidence/fit-request.json \
  --input exchange/enclosure.step --input exchange/board.step \
  --output fit/fit.json --output fit/fit.step --output fit/interference.step
python3 "$PE_PLUGIN/scripts/exchange.py" check .
python3 "$PE_PLUGIN/tools/impact.py" . --changed exchange/board.step
```

The record command above is for the shifted failure. Omit the interference output for contact or a pass. A `files_match` result says the bytes still match the record. The impact preview should exit 2 for a changed board. This signals a review, without changing the file.

## Decide and return

On the NX side, call `nx_verify_handoff` with the original review ID and request digest after returning the fit folder, or use `node runtime/cli.mjs verify DIRECTORY ORIGINAL_DIGEST` from the installed root. A supplied report is reconciled without invoking a geometry engine. The verifier checks the input digests, pose, threshold, distinct solid pairs, closest points and summary. Standalone output hashes are checked against the report. Use the Physical Engineering exchange record to detect edits to that engine's output files. A changed input requires a fresh measurement, even if its bounds are identical.

Positive common volume always fails. With no overlap, the smallest gap must meet the inclusive threshold. An absolute roundoff allowance of 10⁻⁹ mm applies only to positive separations. Contact fails a positive minimum. A positive nominal result still leaves board population, manufacturing tolerance, insertion access and hardware validation to the responsible engineer. On failure, return the limiting location, the required clearance and a candidate change to the NX owner. Remeasure the revised export against the same board.

## Compare two revisions

Keep the failed review intact. Measure the candidate using the identical placed board, revision label, solid count and clearance requirement. Use two distinct reviews under the configured workspace. For a one-solid enclosure in each review, the following read-only tool opens both panel STEP files in the standalone OCP interpreter. Supply the retained identifiers and original request digests.

```sh
node runtime/cli.mjs call nx_compare_revisions "{
  \"before_review_id\": \"$BEFORE_ID\", \"before_request_sha256\": \"$BEFORE_SHA256\",
  \"after_review_id\": \"$AFTER_ID\", \"after_request_sha256\": \"$AFTER_SHA256\"
}"
```

The tool reconciles both saved fits, measures both solid differences and checks the shared volume against the material balance. It rejects a changed board, limit, missing fit or inconsistent evidence. Report the two panel hashes and both fit digests alongside the result. Each direction includes its full volume and count, plus the first 16 regions with bounding boxes. The comparison assumes the two exports already use the same engineering frame. It does not align them or infer whether a change was authorized.

**Removed** is material present only in the original. **Added** is material required only in the candidate. Equal part volumes can conceal large changes. In Port Shift the +2 mm option removes a 2 × 2 × 8 mm strip on the right and requires the same amount on the left. The 4 mm³ overlap in the original fit is a different measurement. Added material rules out cutting alone. An apparent removal-only change still needs tolerances, stock, process and access review.
