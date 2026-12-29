# Route one connection in Altium Designer

Use this optional script on a disposable board copy when a single straight
track can join two surface-mount pads on the same outer layer. For example,
the [indicator](altium-design.md#build-the-indicator) has a two-pad net between its resistor
and LED. Verify the pin numbers, net and width against your schematic,
footprint and rules.
Use Designer's interactive router for bends, vias, pours on this net, or a
path that needs obstacle avoidance.

**Native qualification is pending.** Python prepares files on any host with
Python 3.14. Running the DelphiScript requires a licensed Windows
installation of Designer with scripting enabled. Record the exact build and
perform the checks below before relying on it.

## Prepare the copy

Start with a saved native `.PcbDoc`. For the [indicator test](altium-qualification.md),
keep a fully routed baseline. In a copy remove only the LED_A track and
confirm exactly one unrouted connection. Save and close the PCB. Create
`route.json` using the actual names. If Designer shows `LED_A`, omit the slash.

```json
{
  "net": "/LED_A",
  "pins": [["R1", "2"], ["D1", "2"]],
  "layer": "Top Layer",
  "width_mm": 0.35
}
```

Use exact case. Names are strings of 1–64 ASCII letters, digits, underscores,
plus signs or hyphens. A net can also have one leading slash.
Choose `Top Layer` or `Bottom Layer`. Width is a JSON number from 0.050
to 1.000 mm in whole micrometres. These are input limits.
Check the applicable routing rule for the actual width. The script takes both
centers from the live pads.

Set `ALTIUM_PLUGIN` to the installed plugin directory. In a working directory,
choose a **new** destination outside the board folder. In a POSIX shell, run

```sh
python3.14 -IS "$ALTIUM_PLUGIN/scripts/altium_route.py" project/Indicator.PcbDoc route.json route-review
```

In Windows PowerShell, the equivalent command is

```powershell
py -3.14 -IS "$env:ALTIUM_PLUGIN\scripts\altium_route.py" project\Indicator.PcbDoc route.json route-review
```

Move the whole result folder together. The [helper](../scripts/altium_route.py) copies only the board
and checks its bytes against the source SHA-256 in `prepared.json`. It treats
the board as opaque. A `prepared` result means staging succeeded. It includes
your plan, a plain-text request and the fixed [script](../scripts/altium_designer/Route.pas)
and [project](../scripts/altium_designer/Route.PrjScr). Review these locally.
Use trusted files. The filename and request checks prevent common mix-ups.
Designer does not authenticate the board contents or enforce the initial hash.

## Inspect, apply and check the saved revision

1. On Windows, open the uniquely named `PE-Route-….PcbDoc` copy. Keep it
   active. Repour polygons, review enabled rules and exclusions, and save a
   baseline [batch DRC report](https://www.altium.com/documentation/altium-designer/pcb/drc).
   Confirm that the intended connection is open, with a clear straight path
   inside the board and away from other copper, cutouts and keepouts.
2. Use **File → Run Script** to browse to `Route.PrjScr`. Run `InspectRoute`
   and select the matching `.route.txt` beside the active copy. Check the
   displayed path, net, layer, width and pad centers against the plan and board.
   The coordinates use Designer's internal origin. Inspection changes nothing.
3. Run `ApplyRoute` and select that request again. It repeats the checks and
   asks before adding one track. Cancel if the geometry or target is wrong.
   Both procedures reject ambiguous pins, a net with extra pads, incompatible
   pad layers and conflicting tracks, vias, arcs, fills, regions or polygons on
   the net. A matching track is reported without adding another.
4. The script reads back the track geometry and net membership in memory.
   **It does not save, check clearances, repour or run DRC.** Inspect the
   track properties and connectivity. To reject the edit, use Undo and verify
   removal, or close without saving. An error after insertion can leave a
   partial edit. In that case discard the copy and stage a fresh one.
5. Repour, rerun batch DRC and compare both reports. Enable at least unrouted
   nets, shorts, clearance, width and board clearance. Require that the intended
   open disappears, unrelated connections are unchanged and no new findings
   appear. If acceptable, explicitly save the copy, close, reopen and repeat
   `InspectRoute` and DRC.
6. To carry the edit forward, use a separate project revision with the reviewed
   board in its intended document slot. Check all document and Output Job
   references. Validate the project, review ERC and compare schematic to PCB.
   Repeat repour and DRC there. Regenerate the variant's fabrication, assembly
   and mechanical outputs from that saved revision and inspect them before
   [capturing the snapshot](altium.md#update-the-pcb-and-export-one-revision). Retain the plan and both native reports.

For first use on a Designer build, also test cancellation, selecting a request
from a different copy, a mismatched pad, applying twice and Undo on scratch
copies. Record the results, including the saved and reopened track. Stop on any
API error or unexpected edit. Portable staging tests cannot establish these
native results.

Altium documents [running scripts](https://www.altium.com/documentation/altium-designer/scripting/running-scripts),
[PCB editing and undo notifications](https://www.altium.com/documentation/altium-dxp-developer/pcb-api-system-interfaces-reference),
[pad and track objects](https://www.altium.com/documentation/altium-dxp-developer/pcb-api-design-objects-interfaces-reference)
and [net membership](https://docs.developer.altium.com/ad-sdk-docs/reference/pcb/IPCB_Net/).
The scripting interfaces can vary by release.
