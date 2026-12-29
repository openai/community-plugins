# Trace an installed part into a supplier request

Keep the populated board or purchased subassembly on one installed line in
`catalog/parts.csv`. Its children belong in a separate breakdown. This keeps
the quantity in one product distinct from the quantity to order for a build.

## Map a PLM or supplier export

Keep the original extract. Select the product revision, variant and effective
date first. One internal item can have several approved manufacturer parts.
Confirm the selected one before joining to a supplier code.

The installed catalog requires exactly these columns, in order. The example
assumes the first worksheet scope in `assembly.json` is `Fitted`. Use the
actual scope and a source link relative to the delivered workbook or an HTTPS URL.

```csv
ID,Scope,Group,Part,Qty,Unit,Supply,Specification,Source
PCB1,Fitted,Electronics,Control board,1,ea,Assemble,Rev B,boards/control/project/control.kicad_pro
```

| File in the recipe | What belongs there |
| --- | --- |
| `catalog/parts.csv` | Stable item ID, revision in `Specification` and quantity per product. Convert units explicitly. |
| Populated board BOM and placements under `boards/` | Fitted references and package locations for the same variant. Account for hand placements and exclusions. |
| Board BOM or separate sourcing CSV under `boards/` | Manufacturer, manufacturer part number (MPN), supplier, order code, role, pack size, minimum and dated source. Preserve leading zeros. |
| `catalog/procurement.json` | Join the installed parent ID to its board revision, file paths, build specification and requested lot. |

Use a reviewed mapping script when columns differ. [Record its inputs and
outputs](tool-exchange.md) so changes to the PLM extract or script flag the
derived catalog for review. Return proposed changes to the PLM owner.

## Add the breakdown to an assembly recipe

1. Keep the original manufacturing exports in the recipe's `boards/` directory.
   For KiCad, retain the complete export folder including its receipt. Use the
   actual populated BOM and placement files intended for the supplier. Preserve
   native sources, drawing revisions, origin conventions and review reports.
2. Add `catalog/procurement.json`. Each `parent_id` must match a distinct ID with
   a whole quantity on the first (installed) sheet. Set `lot` to the number of
   **parent assemblies** to order. If each product takes two boards, 20 products
   need a lot of 40 boards before spares. The builder uses the lot you enter.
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

[Verify the capture](tool-exchange.md#receive-an-altium-snapshot) and keep it intact under `boards/`. For the subassembly above, replace the file paths and add the two Altium fields as shown. Use the original reviewed digest, the exact revision and the actual installed parent and lot.

```json
{
  "parent_id": "PCB1",
  "revision": "B",
  "lot": 5,
  "stack": "Two copper layers, 1.6 mm FR-4. Confirm finish and tolerances.",
  "bom": "boards/rev-b/bom.csv",
  "placements": "boards/rev-b/placements.csv",
  "fabrication": ["boards/rev-b/fabrication"],
  "altium": "boards/rev-b/manifest.json",
  "altium_sha256": "<manifest_sha256 from the reviewed capture>",
  "sourcing": "boards/sourcing.csv"
}
```

Use the captured `components.manual` mapping as `manual` if present. Include every captured fabrication file, omitting the field when none were supplied. Keep sourcing supplements outside the capture. Reserve `native` for the KiCad path below. The build and archived rebuild check the reviewed digest and exact files without Designer or the Altium plugin. The quote fingerprint includes the full snapshot. The workbook labels it as supplied evidence. Review any native findings separately.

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
"R1,R2",Pull up the sensor bus,Example distributor,00456,8,1,https://parts.example/00456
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
  When a placement file is supplied, every other fitted reference must have
  exactly one placement. Omitting the file skips placement reconciliation.
- Pack means units per order increment. MOQ means minimum **units**. Both
  default to one. Confirm both before pricing. In the example, five boards
  need ten resistors. Buy two packs of eight. Import order codes as text to keep
  leading zeros, or open the workbook.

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
A change to the specified lot, revision, build specification or files in the
request invalidates the recorded match. Changes elsewhere, such as a different
installed count in PLM, need a separate check. Recalculate the lot when the
build changes. Retain the old request with its revision and obtain an updated
quote for any changed request. Inspect the evidence yourself to confirm its
contents, price and status. A matching hash alone cannot establish supplier
acceptance, manufacturability or payment.
