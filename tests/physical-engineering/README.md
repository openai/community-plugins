# Physical Engineering tests

Run the single master suite from the repository root:

```sh
export PE_RUNTIME="/absolute/path/to/physical-engineering-runtime"
python3.14 plugins/physical-engineering/scripts/engineering.py setup --runtime "$PE_RUNTIME"
export PE_PYTHON="$PE_RUNTIME/bin/python"
npm run test:physical-engineering
```

The [Lantern 65 Studio exercise](../../docs/media/physical-engineering/lantern-65-studio/README.md) uses the December 7 Rev A design. The suite measures three actual laminates against the frame and rescores both sets of recorded motion measurements. Solver diagnostics remain separate from these offline checks.

To rebuild the [archived November Lantern 65 interactive review](../../docs/media/physical-engineering/lantern-65/README.md) and the adjacent `frame-comparison.svg`, use the same environment. The builder reads the pinned public design kit and presenter prompts. It requires no KiCad installation, web service or supplier account.

```sh
(
  cd tests/physical-engineering
  "$PE_PYTHON" -B -m support.lantern_review.build
  "$PE_PYTHON" -B -m unittest integration.test_lantern_review
)
```

Use `--output /tmp/Lantern-65-review.zip` to stage both files elsewhere. The master suite checks the published download against a fresh build, allowing for differences in how the CAD kernel samples curved edges. For a manual check, unzip, open `index.html`, separate the aircraft, follow the gyro return trace and compare the last frame at 0.50 and 0.70 mm. Select U2 and verify C1850418 against the included BOM.

The master validates the installed package layout, metadata, local references and
absence of generated/private files, runs every Node `*.test.mjs` file under
`unit/`, `integration/` and `security/`, launches a cold copy's CLI, then runs all
Python `test_*.py` cases. It requires Python 3.14 and the actual Text-to-CAD CAD
kernel dependencies; a missing runtime is an error with setup guidance.

The copied-package check runs `--help`; it verifies that the package can start
without repository-relative imports. The functional suite separately builds
real BRep geometry, exports and re-reads STEP/STL, and runs the delivered
reproduction with independent CAD state. That automated reproduction uses the
prepared test runtime. It does not establish a fresh dependency installation or
prove that an installed Codex session loaded the skills and CAD tools.

## Simulation and revision handoffs

The master checks revision impact, relocated evidence, scoring and missing runtimes without installing any solver. To exercise native diagnostics, export the absolute path of one or both separate interpreters before running `npm run test:physical-engineering`.

- Set `PE_MUJOCO_PYTHON` to the [MuJoCo environment](../../plugins/physical-engineering/references/simulation/mujoco.md) executable.
- On an approved RTX host, set `PE_ISAAC_PYTHON` to the [Isaac Sim launcher](../../plugins/physical-engineering/references/simulation/isaac-sim.md). The test starts headless Kit, exercises PhysX and checks two rendered frames. Allow up to ten minutes.

An unset variable skips that native test. A failed invocation with a configured launcher fails the test. On a solver host without the CAD environment, run just these checks from the repository root with Python 3.10 or later.

```sh
python3 -B -m unittest discover -s tests/physical-engineering/integration -p test_simulation_probes.py -v
```

For persistent logs and images, use the diagnostic commands in the linked guides with new output directories. Record exits and inspect the measured vectors and frames. Follow the [clean-session qualification](support/simulation/qualification.md) to test an actual project and a second recipient.

## Pip, the CAD and PCB walkthrough

The native macOS pass runs the [published commands](../../plugins/physical-engineering/references/pip/README.md)
from a fresh copy. It builds the controller and face, checks the firmware pin map
against KiCad, measures insertion and rotor clearance, reconciles the two parts
lists and checks the displayed assembly and all three print meshes against STEP.
The [firmware build](../../plugins/physical-engineering/references/pip/controller/firmware/README.md)
is separate. CI does not flash hardware or establish flight performance.
See [how to reproduce the illustrations](support/pip/README.md).

## Exchanging models, parts and analysis

The native KiCad pass runs the [connector access walkthrough](../../plugins/physical-engineering/references/indicator-enclosure.md)
on its freshly exported board. It checks both failed fits, reopens the blocked
volume and measures the revised cover against the board and plug path.
The plug envelope is an explicit assumption. A separate assembly regression
distinguishes material buried inside another solid from a genuine air gap
inside a pocket.

The [handheld display walkthrough](../../plugins/physical-engineering/references/imported-assembly.md)
runs directly from its published commands. It reads an imported STEP and
parts row, checks the gap, follows evidence into the workbook and rebuilds
after the original inputs are removed. The replacement display misses the
original clearance limit. Separate checks cover modified inputs and reports,
path escapes and explicit consent to include a recipe’s `inputs/` directory.

The [analysis example](../../plugins/physical-engineering/references/tool-exchange.md)
records a calculation and detects a changed input. These checks establish
which files changed. They cannot validate solver assumptions or confirm the
current revision in an external PLM system. The optional
[external STEP cases](../../plugins/physical-engineering/references/step-examples.md)
describe the exact public exports to inspect when assessing file compatibility.

## Assembly, electronics and purchasing regressions

The master also exercises the Altium preview offline. It checks document
inventory, path confinement, route preparation, CSV, Protel v1 and KiCad XML pin comparisons, BOM and
placement normalization, stale snapshots, the purchasing workbook and an
archived rebuild. Fixtures cover report parsing, copper paths, X2 and drill checks and
rejected edits. The native KiCad test imports both EAGLE boards and compares their
geometry and connectivity with the independently built control. It checks
for three opens before routing and zero after, no DRC violations and a
pin match against the KiCad XML export. Run the separate [Windows qualification](../../plugins/physical-engineering/references/altium-qualification.md)
for Designer MCP, script execution, editor persistence, native reports and
Output Job behavior. Record the build and any skipped steps.

The [revision test](integration/test_altium_release.py) captures an example
board with a STEP model, builds the purchasing workbook and measures clearance
to an enclosure lid. A new supplier code affects only purchasing. A board
revision also flags the fit report and the lid travel calculation that depends
on it. This checks recorded dependencies offline. It runs neither Designer
nor a physics solver.

To prepare a Windows test ZIP, finish the [indicator walkthrough](../../plugins/physical-engineering/references/new-board/README.md).
From the repository root run the following command with the completed study path.
It includes the working copies of tracked plugin files, local marketplace metadata,
the verified indicator controls, placed and routed EAGLE imports and [setup instructions](support/altium/START-HERE.md).
Review local edits before transferring the archive. No customer files are needed.

```sh
python3.14 -B tests/physical-engineering/support/altium_kit.py /path/to/indicator-study ./altium-test.zip
```

One regression measures three archived board and frame pairs from the Lantern example. It must find
six intersections, reject the first clearance revision and accept the final
one at the original 0.5 mm limit. Separate tests exercise an unrelated rotating
part, nested placements, new print poses, altered evidence, supplier quantities
and older handoff reports. The original supplier files provide independent
expected values for 26 placements and 11 order lines.

The first Node run in the plugin workflow mounts a checksum-pinned KiCad 9.0.2
image read-only. It initializes the stock symbol table in isolated settings.
Use the following environment with the same master command for local release
qualification. Point the second variable at KiCad's own Python with `pcbnew`.

```sh
export PE_KICAD_CLI="/absolute/path/to/kicad-cli"
export PE_KICAD_PYTHON="/absolute/path/to/kicad/python3"
PE_TEST_FILM=1 npm run test:physical-engineering
```

Native tests run real wiring, routing, zone refill, ERC, DRC, schematic parity,
board export and a supplier-file comparison. They include a separate two-layer
accelerometer board. The [blank-board walkthrough](../../plugins/physical-engineering/references/new-board/README.md)
creates a third design from stock libraries, wires all three nets, routes each
connection and checks the populated STEP and fabrication outputs.
A missing native tool produces an explicit skip on ordinary
hosts. The offline command doubles exercise failure handling.

`PE_TEST_FILM=1` also runs the reviewed, digest-pinned design source from the
published kit. With both native tools above, it opens five schematic signals
and one routed connection in a disposable project, restores them, refills the
zones and exports that edited revision. It compares the populated board to
the published solid and the installed component, measures frame clearance,
builds the workbook and reproduces the delivery in a second directory.
Without KiCad it uses the
published board inputs. The kit is test data and never ships in the plugin.
No test submits files, checks live stock, obtains a new price or tests hardware.

The Python deadline is 55 minutes per run, or 95 with the full design rebuild.
The plugin job budgets for all three sequential runs and dependency audits.

The assembly suite runs the blank-workspace gauge instructions, revises a sensor enclosure with a board attachment and rebuilds the Whoop 65 after removing the copied plugin. Rebuilds remeasure the baseline and compare named, placed solids in the assembly and component STEP files. Negative cases cover an unreadable baseline with a refreshed checksum, an equal-volume moved bore, shifted PCB geometry, incorrect counts and stock quantities, incorrect print poses, exchanged coupons, altered workbook cells and missing local links. Opening the workbook or browsing the folder in Finder must leave verification usable.

Python tests under `unit/`, `integration/` and `security/` need package
`__init__.py` files so unittest discovery includes them. Keep every automated
test connected to this master command. Tests use disposable study/CAD state,
preserve meaningful failure receipts, and never stop an unrelated CAD engine.

Both profiles must work from the copied package without demo files. The generic
mechanical profile covers user-authored geometry and validated requirement files;
its cold-copy lifecycle changes a sensor plate mount pitch, checks the unchanged
geometry failure, rebuilds, hands off and executes the delivered source. Separate
geometry tests use another shape and label, including bore, dimensions, placement,
keepout, volume, invalid-solid and export-consistency failures. Thin end caps and
interior obstructions must fail through-bore probes even inside dimensional or
placement tolerances. Rebuild identity uses actual BRep differences; equal volume
and bounds cannot conceal a shifted feature.

STL readback compares sampled surfaces in both directions and checks whole
triangles against empty reference bore interiors. Missing individual bores,
thin end/interior caps, off-axis webs and a missing small non-bore feature must
fail even when bounds and volume pass. Curved, rotated and blind-pocket controls
preserve support for unrelated custom geometry. Surface sampling remains bounded;
it is not an exact certificate of equivalence for arbitrary shapes.

## Two-part battery tray regression

Select `--profile drone-module` to repeat this example. New studies default to
`mechanical-part`. Keep coverage for nominal geometry, battery B against old geometry, corrected
geometry, shifted mounting hole, accumulated assembly placements, stale export,
wrong units and attempted path escape. Include delivered-handoff reproduction and
the 110 × 60 mm transfer variant. The current test output is the authority for
which cases executed; this list alone is not a test receipt.

Test every admitted fixture combination when changing geometry: battery A/B
with frame X pitch 100/110 mm. Keep negative checks that expose misleading
success: an equal-volume shifted hole, an STL with matching bounds but changed
surface, excessive cavity clearance, and an unreadable or stale drawing. A
passing sidecar or unchanged overall mass cannot establish artifact correctness.
The fixture's nominal hole interfaces and declared planar wall measurements do
not qualify fasteners, a secured strap, arbitrary feature thickness or FDM
manufacture. Those limits belong in the public design rationale and handoff.

The drawing gate parses the actual two-page A3 PDF and checks its selectable
readback text for revision, part identity, units, measured dimensions, mounting
pitches, hole callouts, cavity width and declared wall/deck thickness. Negative
cases include unreadable, stale and inconsistent PDFs. The outlined dimension
artwork still needs visual review; text agreement does not establish that every
line, leader or label is legible and correctly placed.

The marketplace dispatcher invokes the same root command. The plugin workflow
uses one master job and sequential Node versions; the shared marketplace suite
prepares a compatible Python runtime too.

## Optional presentation materials

The Node checks under `unit/showcase.test.mjs` exercise the presentation's source
and measurement contract, unsafe paths, changed files, stale claims, failed-fit
evidence, actual rebuilt meshes, section provenance and offline HTML embedding.
They use deliberately small test fixtures and require no browser, CAD kernel or
presentation dependencies. They run through the same master command; they do
not establish that a video was rendered or visually reviewed. The optional
[showcase build](support/showcase/README.md) has separate executed render,
offline playback, media decode and visual review receipts.

`security/presentation.test.mjs` exercises the actual loopback server with normal
assets, nested vendor modules, optional narration, symlinks and alternate paths.
It also checks literal caption rendering with a DOM contract fixture. Browser
execution and offline playback need separate executed receipts.
`security/test_replay_paths.py` covers canonical artifact reads and publication,
source/destination containment, sealed journals and changed bytes. Its publication
tests stub encoding; they verify file handling, not video output.

`unit/construction.test.mjs` covers the separate construction evidence contract:
binding to the original baseline manifest and model/design/STEP hashes, exact
source checkpoints, mesh hashes and safe paths, identity poses, finite geometry
metadata, monotonic derivation times, and final source-to-STEP comparison limits.
Negative fixtures reject changed bytes, symlinks, stale source links, missing
stages and weakened tolerances. These are pure Node consistency tests with
synthetic bytes; they do not execute CAD. The optional construction helper's
actual AST execution and native Boolean comparison require their own retained
receipt, and intermediate solids are not acceptance-qualified fixture parts.

## Separate acceptance gates

- Sparse public installation and a real installed-Codex run.
- Fresh-session recovery of the saved requirements.
- Actual viewer/PDF visual review where those outputs are claimed.
- Optional demo: independent facilitator exercise, recording and playback review.
- Required maintainer review, CLA and release checks.

For the assembly viewer, open both generated `viewer.html` files offline at
1440 × 900, 390 × 844, 320 × 568 and 844 × 390. Check all four views, orbit
and zoom. The title, download links, model viewport and controls must occupy
separate space even when the title or buttons wrap. Check that Parts list and
STEP resolve to files beside the viewer. Inspect the screenshots as well as
the controls. A working button alone does not establish a readable layout.

Do not treat a skip, subprocess mock, cached receipt or geometry-only test as
proof of these gates.

The plugin CI job audits the fully pinned CAD and optional narration requirement
files with pip-audit 2.10.1 and the presentation lockfile with npm audit. Audit
network errors fail the job. These scans report known vulnerabilities; they do
not establish absence of defects. Node versions remain sequential in one job.
