# Physical Engineering for Codex

Design mechanical parts and circuit boards together in Codex. Check how a design behaves in simulation and trace results back to the parts that matter. Start with a sketch, an existing assembly or a board revision. Keep the editable sources, measure how the parts fit and hand the next engineer a model they can inspect and rebuild.

**[Install](#install)** · **[Try Lantern 65 Studio](references/lantern-65-studio/README.md)** · **[Watch the flight](references/simulation.md#flight-test-in-isaac-sim-on-brev)** · **[Build Pip](#try-pip-in-desktop)** · **[Bring your own files](references/tool-exchange.md)**

## Lantern 65 Studio

[![Lantern 65 Studio with the four guards, populated controller and orange camera canopy](assets/lantern-65-studio.jpg)](references/lantern-65-studio/README.md)

**All four mounting holes line up. Will the board fit?** The square board hits the frame in eight places. Rounding the corners leaves just 0.558 mm. Follow the trimmed Rev A board from the first fit check to flight.

| [1. CAD](references/lantern-65-studio/README.md#1-choose-an-outline) | [2. PCB Design](references/lantern-65-studio/README.md#2-trace-a-signal-to-a-physical-location) | [3. Simulation](references/simulation.md) |
| --- | --- | --- |
| [![Board material intersecting a frame rib](assets/lantern-clash.jpg)](references/lantern-65-studio/README.md#1-choose-an-outline) | [![M4 trace on the Rev A board in KiCad](assets/lantern-route.jpg)](references/lantern-65-studio/README.md#2-trace-a-signal-to-a-physical-location) | [![Lantern 65 lifting off in Isaac Sim](assets/lantern-takeoff.jpg)](references/simulation.md) |
| Which outline fits the frame? | Which motor does M4 control? | Can Lantern 65 clear four rings? |

The [Studio walkthrough](references/lantern-65-studio/README.md) includes the board placements and [hover recovery measurements](references/lantern-65-studio/README.md#3-compare-two-simulations). You can check both without a GPU.

```text
Use $verify-engineering-design to walk me through Lantern 65 Studio.
Which outline leaves at least 0.60 mm of frame clearance? Trace M4
to its motor. Show me the course flight, then plot the separate
hover tests. Did both models recover within 0.90 s?
```

## What you can do today

| Task | What you get |
| --- | --- |
| [Design a part](references/custom-part.md) or [build an assembly](references/new-assembly.md) | Editable Python CAD, STEP solids, printable meshes and measurements against your requirements. |
| [Design or revise a KiCad board](references/circuit-authoring.md) | Schematic wiring, specified copper routes, native checks and [fabrication exports](references/board-design.md) with a populated model. |
| [Check the fit](references/fit.md) | Align solids from different tools. Measure gaps, inspect the exact overlap and allow for moving parts. |
| [Run or review a simulation](references/simulation.md#use-simulation-to-answer-a-design-question) | Editable project code, native measurements and a decision tied to the tested revision. |
| [Trace a change](references/tool-exchange.md#trace-a-change-through-the-project) | Find downstream checks that need review, even before an export changes. |
| [Prepare a handoff](references/assembly-designs.md) | Rebuild a design with its sources, exploded viewer, bill of materials (BOM) and checks. |

The plugin works directly with Python CAD and KiCad. For FreeCAD, Onshape, Altium Designer and similar editors, bring [STEP exports](references/step-examples.md) and keep native edits in the original project. You can attach existing reports, parts tables and revision records as local files. The [tool guide](references/tool-exchange.md) explains those handoffs. Keep PLM and supplier work in the owning systems.

## Install

1. In Codex Desktop, choose **Add plugin marketplace** if you need the community catalog. Enter `openai/community-plugins` and Git ref `main` for the published version. To fetch only this plugin, enter `.agents/plugins` and `plugins/physical-engineering` on separate lines under **Sparse paths**.
2. Install **Physical Engineering** from that catalog. Start a new chat in a writable project folder.

**Trying a preview?** [Install the commit under review in a temporary profile](references/compatibility.md#try-a-commit-without-replacing-your-catalog). Check for `references/lantern-65-studio/motion.csv` in the installed folder before starting. For a local checkout or shell commands, see [CLI installation and updates](references/compatibility.md#install-from-the-command-line).

<a id="meet-pip"></a>

### Try Pip in Desktop

For a shorter exercise, build **Pip** from the installed plugin. The controller’s mounting holes line up, but the guards block installation from above. Lift the board in from below, trace the two wires to the LED eyes and turn the blade next to them.

[<img src="assets/pip.png" width="340" alt="Pip with its smiling LED board and mint propeller guards">](references/pip/README.md)

The [Pip walkthrough](references/pip/README.md) uses the [CAD runtime](references/assembly-designs.md#prepare-the-runtime-once) on Apple silicon macOS with Python 3.14, uv and the **KiCad 9.0.2** app with its stock libraries. In a new project, try this prompt.

```text
Use $engineer-subsystem to build Pip from the bundled example.
Show me the flight controller in KiCad. Trace a gyro reading and a
motor command. Can I get the populated board into the frame from
above? Show me the interference, the fix and the exploded assembly.
Then let me turn the front blade next to the little board with the eyes.
```

Pip has its own [Betaflight target](references/pip/controller/firmware/README.md). Compiling it is optional. The [bench guide](references/pip/bench.md) covers the hardware checks still needed before flight.

### First measurement

For a CAD-only introduction, try the [sensor enclosure](references/assembly-designs.md). The plugin includes the board model. Or [measure two STEP files](references/fit.md) you already have.

```text
Use $engineer-subsystem. Prepare the CAD runtime if needed. Copy the
sensor-enclosure example here and build it. Show me the exploded assembly.
Can we raise the board 0.50 mm and still leave at least 6.10 mm under
the lid? Measure both positions, keep the original and show me the gap.
```

Expect **6.20 mm** originally and **5.70 mm** after the move. Only the original meets the requirement.

### Can a technician still insert the plug?

Start with the [indicator board and cover](references/indicator-enclosure.md). Give Codex the saved board, populated export, placements, cover and plug envelope. Then try this [handoff](references/handoffs.md).

> J1 moved. Which results need review? Keep the old cover and show me where insertion stops. Revise the opening, check the motion again and return the measured clearance and evidence to electrical. We need at least 0.50 mm. Leave enough for another engineer to repeat the check.

Use CAD to measure clearance and a motion study to test the insertion path. If only the acceptance limit changes, rescore the saved measurement. If the placement changes, refresh the export and revisit the affected geometry and motion.

The [MuJoCo diagnostic](references/simulation/mujoco.md) was exercised with 3.8.0. The [Isaac Sim 6.2 diagnostic](references/simulation/isaac-sim.md) passed the native PhysX and RTX camera checks on a Brev RTX A6000. Validate your model and runtime separately. Both runtimes are optional. You can use an existing solver project, review a supplied report or prepare a run for another machine.

## Try it on your project

Open the project folder in Codex. Pick the skill that matches the work. Name the revision and the decision you need to make.

**Design a handheld** from a [brief](references/brief-template.md).

```text
Use $engineer-subsystem. Design a handheld around the display drawing,
button travel and board outline in this folder. Compare two mounting
options. Keep the connector accessible and show how the case goes
together. Give me editable geometry and flag dimensions you had to assume.
```

**Check a board change** against an enclosure.

```text
Use $verify-engineering-design. Compare both KiCad board revisions with
the Onshape lid export at the mounting datums. We need 0.5 mm minimum
distance from the components to the lid. Show the closest pair. Use the
fitted BOM, placements and export logs to flag missing or uncertain models.
```

**Prepare a prototype build** for review.

```text
Use $prepare-engineering-handoff. Rebuild this assembly and check
its parts list against the fitted board. Flag missing models and assumed
dimensions. Give me the editable sources, printable parts and a short list
of measurements to take on the first unit.
```

See [how to take a design through review](references/product-workflow.md) and [how to prepare a parts workbook](references/procurement.md).

## Worked examples

| Start here | What you can repeat |
| --- | --- |
| [Handheld display and window](references/imported-assembly.md) | Bring a supplied solid into a new assembly, check the gap and rebuild with the original inputs. |
| [Two-piece gauge](references/new-assembly.md) | Write a complete assembly from an empty directory and measure a slot between two printable parts. |
| [Indicator PCB](references/new-board/README.md) | Learn schematic wiring and routing on a single LED. |
| [Sensor enclosure](references/assembly-designs.md) | Copy a working recipe with `assembly-init`, inspect the housing and board, and substitute your interfaces. |
| [Whoop 65 assembly](references/whoop-65.md) | Fit purchased board envelopes into an airframe. The [tray exercise](references/session-guide.md) has its own inspection rules. |

For new single-part studies, `init` now defaults to `mechanical-part`. Select `--profile drone-module` explicitly for the tray exercise. For a new multi-part product, use the [general assembly recipe](references/assembly-designs.md). Existing studies retain their saved profile.

<a id="data-flow-and-scope"></a>

## Permissions

The plugin reads and writes local project, runtime and delivery files. CAD setup downloads pinned dependencies. Builds execute Python, native tools and reviewed project code. Inspect received source, shell scripts, libraries and executables before running them. The CAD backend uses local state and disables upstream telemetry. Codex still uses the model provider and policies configured by its host.

The impact tool reads local records and their named files. The diagnostics run in separately installed environments and write to a new directory you select. Review runtime licenses, caches, network access and any external assets before launch. These helpers do not provision hosts or transfer projects. Obtain permission before using remote compute or sharing files.

If an assembly recipe contains `inputs/`, review that directory and set `"include_inputs": true` in `assembly.json` to package it. Review the delivery before sharing it. Editable sources, analysis inputs, native board files, supplier terms, logs and viewer links can contain sensitive information. Treat viewer URL tokens as credentials. A quote request is prepared locally. Get approval before disclosure and separate approval before purchase or release.

A passing check covers the specified files, models and limits. Physical fit, electrical performance, environmental tests and any regulated product approvals need their own evidence.

## Development

From the repository root, set `PE_RUNTIME` to the prepared runtime, export `PE_PYTHON="$PE_RUNTIME/bin/python"`, and run `npm run test:physical-engineering`. See the [test guide](https://github.com/openai/community-plugins/tree/main/tests/physical-engineering) for native prerequisites and skips.

[Apache 2.0](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md)
