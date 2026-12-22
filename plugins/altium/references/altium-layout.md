# Place components and route a board in Designer

Start with a saved, synchronized PCB and a reviewed schematic. The
[layout helper](../scripts/altium_layout.py) stages either translations of
existing components on an unrouted board or complete paths between pairs of
pads. It makes a disposable copy. The [Designer script](../scripts/altium_designer/Layout.pas)
performs the native operations. **Licensed Windows qualification is pending.**
Use this workflow on test copies until you have checked your Designer build.

## Route the indicator

Use the unrouted 24 × 14 mm [indicator](altium-qualification.md) with the
header on the left, resistor in the middle and LED cathode on the right.
Review the layout and original pin connections first. Copy the
[example plan](altium-indicator/layout.json) to your working folder as
`layout.json` and adapt the names, widths and bends to your board.
It uses three two-pad nets, six track segments and no vias.

```json
{
  "routes": [
    {"net":"VCC", "pins":[["J1","1"],["R1","1"]], "layer":"Top Layer", "width_mm":0.35, "bends_mm":[]},
    {"net":"LED_A", "pins":[["R1","2"],["D1","2"]], "layer":"Top Layer", "width_mm":0.35, "bends_mm":[]},
    {"net":"RETURN", "pins":[["D1","1"],["J1","2"]], "layer":"Top Layer", "width_mm":0.35,
     "bends_mm":[[19.4,6],[18.4,5],[5.46,5]]}
  ]
}
```

The script takes the endpoints from the actual pads. The example assumes
D1.1 at (19.4, 10) and J1.2 at (3, 7.46). With different footprints,
adjust the bends to keep the path clear. Measure coordinates in millimetres
from the **lower-left corner of the board outline bounding box**, X right
and Y up, as viewed from the top. This convention also applies to the bottom
layer. Check the origin and axes before using coordinates from another editor.

- For a known path, replace `bends_mm` with `path_mm` including **both**
  endpoints. The script checks the ends against the pad centres within
  0.0005 mm per axis and snaps them to the live coordinates. Use integer
  micrometre precision. Keep 0–62 interior points. Avoid backtracking.
- Start on `Top Layer` or `Bottom Layer`. Each pad must be on its
  respective end layer or be a multilayer pad. Check hole plating separately.
  To cross layers, add a `vias` list to that route. For example,
  `"vias":[{"at":1,"diameter_mm":0.6,"hole_mm":0.3}]` puts a plated
  through-via at the first bend and switches the remaining path to the
  opposite layer. A second via at a later bend switches back. For the
  example RETURN net, try a single via at bend 1 on a second copy only
  if J1.2 is plated through. Inspect the stack and verify the annular ring.
- Each net must have exactly the two named pads and no assigned copper.
  Use 1–16 distinct nets per plan. Reuse the [straight-track naming and
  width limits](altium-routing.md). Diameter limits are 0.1–3 mm and hole
  limits are 0.05–2 mm, with diameter greater than hole size. These are
  input bounds. Check the actual constraints against the board rules.
  Use Designer's interactive router for branching, internal layers, blind
  vias, impedance control or obstacle avoidance.

## Move existing components first

For placement, start with an unrouted board before adding assigned copper.
Keep routings and moves in separate plans. This example moves one resistor
from a known footprint reference point without changing side or rotation.

```json
{"moves":[{"ref":"R1","from_mm":[10,10],"to_mm":[9,10]}]}
```

On the placed example confirm that R1 starts at (10, 10) after import.
Test the move to (9, 10), then Undo and verify the original position before
staging routes on a fresh copy.

Supply 1–16 distinct designators. Check the start coordinates and footprint
origins. The script rejects locked components, unexpected starts and boards
with assigned tracks, vias, arcs, fills, regions or pours. Review actual pad
positions, polarity, labels and package clearance before routing.

## Inspect, apply and verify

1. Save and close the source PCB. Set `ALTIUM_PLUGIN` to the plugin folder.
   Stage a fresh directory outside the input board folder in PowerShell.

   ```powershell
   py -3.14 -IS "$env:ALTIUM_PLUGIN\scripts\altium_layout.py" .\project\Indicator.PcbDoc .\layout.json .\layout-review
   ```

2. Review `prepared.json`, `plan.json`, the data-only `.layout.txt` request
   and fixed script. Keep these trusted files together. Staging checks the
   copied bytes against the original SHA-256. Designer checks the board
   name and adjacent request path, but cannot authenticate file contents.
   Open the unique `PE-Layout-….PcbDoc` copy, repour and run full batch DRC.
   Record every open connection and existing violation. For the example
   confirm the only opens are the three planned pairs.
3. In **File → Run Script** select `Layout.PrjScr`, run `InspectLayout`
   and select the paired `.layout.txt`. Export the optional `.pending.txt`
   report and review **all** points, layers, dimensions, pad identities and
   clearances before applying. The bounding box check cannot detect cutouts,
   concave edges, obstacles, electrical shorts or rule violations.
4. Run `ApplyLayout`. First cancel and confirm the board is unchanged.
   Then apply the reviewed plan. Expect all requested geometry to match in
   memory. Inspect connectivity. Test Undo and reapply on a scratch copy.
   On an error, **discard the copy without saving**. A failed native call can
   leave partial changes. The script never saves a board.
5. Repour and run batch DRC. Check the exact intended opens have cleared,
   unrelated connections remain unchanged and no findings were introduced.
   On the example expect zero opens. Verify the layer changes and drill
   registration if trying the via option. Save the reviewed copy explicitly,
   close and reopen. Rerun `InspectLayout` and retain the `.matched.txt`
   report from this reopened board. Inspection compares the exact segments,
   widths, via dimensions and net assignments or the requested component
   locations. It leaves the board untouched. Reapplying the identical plan
   should add nothing. On separate copies, duplicate one segment and then
   try assigning the duplicate to another net. Both inspections must reject
   the conflict regardless of drawing order. Discard these copies.
   Existing inspection reports are left in place.
6. Continue the [project qualification](altium-qualification.md) in a separate
   revision with the reviewed PCB restored to its project slot. Compare the
   compiled schematic with the PCB, rerun ERC and DRC and regenerate outputs.
   Geometry reports alone cannot establish electrical correctness.

The script uses Altium's public [PCB server and iterator interfaces](https://www.altium.com/documentation/altium-dxp-developer/pcb-api-system-interfaces-reference),
[primitive and component interfaces](https://www.altium.com/documentation/altium-dxp-developer/pcb-api-design-objects-interfaces-reference)
and [net membership methods](https://docs.developer.altium.com/ad-sdk-docs/reference/pcb/IPCB_Net/).
