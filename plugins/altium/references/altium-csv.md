# Export Altium tables for one board and variant

Use the same saved revision, variant and single-board origin for both reports.
Keep the original files. The `capture` command in `scripts/altium.py` accepts
UTF-8 comma-delimited CSV with optional UTF-8 BOM, column names and decimal
points. Keep part numbers as text so leading zeros survive. Re-export custom
layouts with the columns below if the converter rejects them.

## Bill of materials

In the [Report Manager](https://www.altium.com/documentation/altium-designer/preparing-for-manufacture/output-jobs/bom-report-manager)
select one variant and **CSV (Comma Delimited)**. Do not use Consolidated
View: a row may be fitted in one variant but absent in another. Capture
rejects columns such as `Qty@Desk` and `Desk - Qty`.
Start with the column headings. Export
`Designator`, `Quantity`, `Footprint`, `Comment`, `Manufacturer 1` and
`Manufacturer Part Number 1`. Select one approved part per group. Group only
identical parts with the same fit status. Omit subtotals and alternative choices.

- List individual designators. A quoted cell such as `"R1, R2"` expands to
  two rows. Spaces and semicolons also separate references. Expand ranges in
  Designer. If present, `Quantity` or `Qty` counts references on **one board**.
- For a variant with exclusions, enable **Show Not Fitted** and the `Fitted`
  column. Use `Fitted` or `Not Fitted`. The latter also accepts quantity zero.
  Alternatively use `DNP` with yes/no values. A blank DNP cell adds no exclusion.
  Without status columns every row is treated as fitted. Capture lists the
  explicitly excluded references in `components.excluded_dnp`.
- For a fitted part absent from machine placements, include a custom BOM
  column `Manual Reason` with a short explanation, e.g. `Fit J1 after washing`.
  Leave this column empty for all other parts. Copy the resulting
  `components.manual` mapping into the [snapshot notes](altium.md#share-a-snapshot-with-physical-engineering).
- `Manufacturer` and `MPN` or `Manufacturer Part Number` also work. The
  converter carries through `Value`, `Role`, `Supplier`, `OrderCode`, `Pack`,
  `MOQ` and HTTPS `Source`. The numbered pair `Supplier 1` and
  `Supplier Part Number 1` maps to supplier and order code. Fill gaps in a
  separate sourcing CSV. Other report fields stay in the originals.

## Pick and place

In [Pick and Place Setup](https://www.altium.com/documentation/altium-designer/preparing-for-manufacture/output-jobs/assembly-data)
select **CSV**, **Metric** and **Show Units** with a space or no unit
separator. Include both sides. Leave **Y-Flip Bottom Side Components** off.
Exclude unpopulated parts, manual fits and non-BOM markers such as fiducials.

| Export column | Interpretation |
| --- | --- |
| `Designator` | Exactly one row per machine-placed reference, with matching spelling and case. |
| `Center X`, `Center Y` | A matching `Mid X`, `Mid Y` pair also works. Ref and Pad columns are ignored. |
| `Layer` or `T/B` | Top, Bottom, Top Layer, Bottom Layer, T or B. |
| `Rotation` | Signed decimal degrees, preserved without wrapping or rounding. |

Spaces and hyphens in headings are interchangeable. The reader accepts the
Altium pick-and-place title, printed Windows export path, separator,
File Design Information block and common metadata above the headings.
The printed path is never opened. Check the original for private paths
before sharing it anywhere.
Use the exact `--variant` spelling in the placement preamble and any
`Variant` column in either report. Capture and verification reject conflicting
names. Check blank or missing values manually. Review the saved project
revision separately: the [placement report's Revision](https://www.altium.com/documentation/knowledge-base/altium-designer/pick-and-place-revision-does-not-match-revision-project-parameter)
can be a version control identifier rather than the project revision.
Declare one unit throughout, using the report's `Units`, axis headings such
as `Mid X (mm)`, or suffixes on each coordinate. For bare coordinates pass
`--units mm` or `--units mil` after checking the export setting. Conflicting
declarations fail. One mil converts to exactly 0.0254 mm.

The resulting `bom.csv` and `placements.csv` retain the reported coordinate
frame. Capture applies no translation, mirroring or angle correction. Record
the actual origin and conventions with `--origin`. Compare the variant,
counts, a known location and pin-one orientation on each populated side with
the saved project and shop preview. Matching files alone cannot establish
which project generated the reports or whether electrical and layout checks
passed.
