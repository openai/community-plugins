# Trace an installed part into a supplier request

Keep the populated board or purchased subassembly on one installed line in
`catalog/parts.csv`. Its children belong in a separate breakdown. For example,
a product might use one board, while the shop quotes five boards and the
distributor sells resistors in strips of ten. Those are three different counts.

## Add the breakdown to an assembly recipe

1. Keep the original manufacturing exports in the recipe's `boards/` directory.
   For KiCad, retain the complete export folder including its receipt. Use the
   actual populated BOM and placement files intended for the supplier. Preserve
   native sources, drawing revisions, origin conventions and review reports.
2. Add `catalog/procurement.json`. Each `parent_id` must match a distinct ID with
   a whole quantity on the first (installed) sheet. The lot counts **parents**.
   Replace every example field below with the actual revision and shop choices.
3. Fill gaps in the exported component data with a separate sourcing CSV. Run the
   normal [assembly build, verification and rebuild](assembly-designs.md).
   Omitting the JSON file keeps the original two-sheet workbook.

```json
{
  "schema": 1,
  "subassemblies": [
    {
      "parent_id": "PCB1",
      "revision": "B",
      "lot": 5,
      "stack": "Two-layer 1.6 mm FR-4, 1 oz copper, lead-free HASL. Populate both sides and deliver individual boards.",
      "bom": "boards/control/export/bom.csv",
      "placements": "boards/control/export/placements.csv",
      "fabrication": ["boards/control/export/gerbers", "boards/control/export/drill"],
      "sourcing": "boards/control/sourcing.csv"
    }
  ]
}
```

For a mechanical kit use `stack` for the build specification. Omit `placements`
and `fabrication` when inapplicable. The latter accepts files or whole directories,
including nested files. Name the exact archive if a shop needs a ZIP. Keep any
private estimates outside those directories. Review which files are present
before distributing a handoff, since it includes the entire `boards/` tree.

## Bind a request to an Altium snapshot

Follow the [Altium capture and procurement example](altium.md). Set `altium`
to the snapshot manifest under `boards/` and `altium_sha256` to the digest
retained when the revision was reviewed. Use its normalized tables, matching
revision, manual exceptions and exact fabrication set. Keep supplier additions
outside the snapshot. The build rechecks the original project snapshot, hashes
and CSV conversion. Native ERC, PCB DRC and output review stay separate.
The request fingerprint covers the entire snapshot including supplied reports.

## Bind a request to a saved KiCad export

When the shop can use the exact [native board export](board-design.md), keep
the saved project and the complete successful export in separate directories.
Put the sourcing supplement outside both. Add this field to the subassembly.

```json
{
  "native": {
    "project": "boards/control/project/control.kicad_pro",
    "manifest": "boards/control/export/manifest.json"
  }
}
```

Use that export's `bom.csv`, `placements.csv` and either its complete `gerbers`
and `drill` directories or its `fabrication.zip`. The build rechecks the saved
project and output inventories, the recorded ERC and DRC findings and the
selected files. It also requires the DRC log to confirm schematic parity ran.
The quote log and request fingerprint include the manifest hash.
An edit to the project requires a fresh export. This check relies on a trusted
local export receipt. It does not rerun KiCad, authenticate a supplier or
verify the proposed shop settings against the design.

If a shop needs transformed placements, a remapped BOM or a repacked archive,
omit `native` and supply the exact shop files. The log labels these as supplied
inputs. Keep the original release, conversion steps and independent comparison
alongside them. Review coordinate and part mappings before requesting a price.

## Match every fitted reference

Use UTF-8 CSV. The following **illustrative** sourcing rows assume the exported
BOM already has Manufacturer and MPN. Include those columns here if missing.
Use one short phrase about the part's job in this design. Check the exact order
code, package, variant and current availability against the supplier page.
Keep dated evidence for any availability or price claims.

```csv
Reference,Role,Supplier,OrderCode,Pack,MOQ,Source
U1,Measures ambient light,Example distributor,00123,1,1,https://parts.example/00123
"R1,R2",Pull up the sensor bus,Example distributor,00456,10,1,https://parts.example/00456
```

- Supply Reference, Role, Manufacturer, MPN, Supplier and OrderCode across the
  BOM and optional sourcing CSV. Footprint and an HTTPS Source are supported.
  The join rejects conflicting identities. Use individual references, grouped
  with commas or spaces if needed. For native exports keep one reference per row.
  If a grouped range combines different part numbers, re-export the individual
  rows from the schematic. Guessing which part fits each reference can silently
  change the build. A supplied Quantity or Qty must count the listed references.
  Exclude unpopulated parts and document exclusions alongside the original design.
- Native KiCad position headings and shop `Designator,Mid X,Mid Y,Layer,Rotation`
  are accepted, as are Designator and LCSC Part # in the BOM. Supply millimeters
  and degrees. Coordinates and angles retain the export convention. Check the
  origin, bottom-side mirroring and pin-one rotation against the shop preview.
  If a fitted part is installed by hand, record e.g.
  `"manual": {"J1": "Hand solder after washing"}` next to `placements`.
  Every other fitted reference must have exactly one placement.
- Pack means units per order increment. MOQ means minimum **units**. Both
  default to one. Confirm both before pricing. Preserve leading zeros by
  using the workbook or importing order codes as text.

## Read the handoff and obtain a real quote

Open `bom.xlsx` and follow the installed ID across these additional sheets.

| Sheet | Companion file | What to check |
| --- | --- | --- |
| Component refs | `procurement/references.csv` | One row per fitted reference on one parent, including its purpose, exact part, supplier and any placement. |
| Purchase lots | `procurement/purchases.csv` | Per parent and supplier code, multiply fitted count by lot, apply MOQ, then round up to full packs. Two resistors on each of five boards require ten resistors. Check shared stock across lots separately. |
| Quote log | `procurement/quotes.csv` | Installed count, requested lot, revision, build specification, request fingerprint and any recorded evidence. |

Open `procurement/requests.md` for local draft text, requested part matches and
SHA-256 hashes of the original inputs. The companion CSVs are for review. Use
the shop's required files and verify every auto-matched part, exception and
substitution. Check stack, finish, drilled layers, quantities and placement
orientation. Resolve shortages before accepting a substitution.

**Get explicit approval before uploading or sending any files.** Identify the
supplier and exact attachments. A quote or saved cart does not authorize
ordering. Obtain separate approval for a purchase, including the final total
and delivery details. These tools do no network lookup, upload or ordering.

To record a returned estimate, keep a redacted supplier receipt or screenshot
under `boards/`. Add a `quote` object to the same subassembly and rebuild into a
new directory. Copy the fingerprint from the **actual request quoted**. Include
the real currency, total, covered lot, parts matches, freight, taxes, discounts,
lead time, validity and exclusions in `terms`. Mark unknowns. For example, fill
in this template before use.

```json
{
  "request_sha256": "<fingerprint from the quoted draft>",
  "supplier": "<shop>",
  "date": "YYYY-MM-DD",
  "terms": "<quoted amount, scope, matched parts, exclusions and validity>",
  "evidence": "boards/quotes/redacted-estimate.pdf"
}
```

The builder checks the request fingerprint and hashes the evidence file.
A changed lot, revision, specification or input invalidates the recorded
match. Remove the stale record and obtain an updated quote. Inspect the
evidence yourself to confirm its contents, price and status. A matching hash
alone cannot establish supplier acceptance, manufacturability or payment.
