# Physical Engineering for Codex

Design mechanical parts and circuit boards together in Codex. Start with a sketch, an existing assembly or a board revision. Keep the editable sources, measure how the parts fit and hand the next engineer a model they can inspect and rebuild.

**[Install](#install)** · **[Build Pip](references/pip/README.md)** · **[Bring your own files](references/tool-exchange.md)**

## Meet Pip

Pip is a palm-sized quadcopter with two circuit boards. One gives it a smile and two LED eyes. The other reads a motion sensor and tells four motors how to keep it level.

[![CAD render of Pip with mint guards, an orange hood and a smiling eye board](assets/pip.png)](references/pip/README.md)

[Build Pip in Codex](references/pip/README.md). Follow a gyro reading into the STM32F405 and trace a motor command across the four-layer KiCad board. Then try to install it. The screw holes line up perfectly, but the board catches on all four propeller guards.

[![A section through the CAD model shows why the flight controller goes in from below](assets/pip-entry.svg)](references/pip/assembly.md)

Fit the board from below, follow its power leads to the eyes and [turn the front propeller](references/pip/README.md#watch-the-front-left-blade). The first blade position clears. The next few degrees show why the face needs to move back.

The example includes editable CAD, both KiCad projects, an exploded viewer, a parts workbook and a [Betaflight target](references/pip/controller/firmware/README.md). The [bench guide](references/pip/bench.md) covers the checks that still need hardware. Pip has yet to fly.

## What you can do today

| Task | What you get |
| --- | --- |
| [Design a part](references/custom-part.md) or [build an assembly](references/new-assembly.md) | Editable Python CAD, STEP solids, printable meshes and measurements against your requirements. |
| [Design or revise a KiCad board](references/circuit-authoring.md) | Schematic wiring, specified copper routes, native checks and [fabrication exports](references/board-design.md) with a populated model. |
| [Check the fit](references/fit.md) | Align solids from different tools. Measure gaps, inspect the exact overlap and allow for moving parts. |
| [Prepare a handoff](references/assembly-designs.md) | Rebuild a design with its sources, exploded viewer, bill of materials (BOM) and checks. |

The plugin works directly with Python CAD and KiCad. For FreeCAD, Onshape, Altium Designer and similar editors, bring [STEP exports](references/step-examples.md) and keep native edits in the original project. You can attach existing reports, parts tables and revision records as local files. The [tool guide](references/tool-exchange.md) explains those handoffs. Dedicated simulation, PLM, supplier and custom analysis integrations are outside this release.

## Install

1. In Codex Desktop, choose **Add plugin marketplace** if you need the community catalog. Enter `openai/community-plugins` and Git ref `main` for the published version. To fetch only this plugin, enter `.agents/plugins` and `plugins/physical-engineering` on separate lines under **Sparse paths**.
2. Install **Physical Engineering** from that catalog. Start a new chat in a writable project folder.

For a specific revision, a local checkout or shell commands, see [CLI installation and updates](references/compatibility.md#install-from-the-command-line).

### Try Pip in Desktop

The [Pip walkthrough](references/pip/README.md) uses the [CAD runtime](references/assembly-designs.md#prepare-the-runtime-once) on Apple silicon macOS with Python 3.14, uv and the **KiCad 9.0.2** app with its stock libraries. In a new project, try this prompt.

```text
Use $engineer-subsystem to build Pip from the bundled example.
Show me the flight controller in KiCad. Trace a gyro reading and a
motor command. Can I get the populated board into the frame from
above? Show me the interference, the fix and the exploded assembly.
Then let me turn the front blade next to the little board with the eyes.
```

### First measurement

For a CAD-only introduction, try the [sensor enclosure](references/assembly-designs.md). The plugin includes the board model. Or [measure two STEP files](references/fit.md) you already have.

```text
Use $engineer-subsystem. Prepare the CAD runtime if needed. Copy the
sensor-enclosure example here and build it. Show me the exploded assembly.
Can we raise the board 0.50 mm and still leave at least 6.10 mm under
the lid? Measure both positions, keep the original and show me the gap.
```

Expect **6.20 mm** originally and **5.70 mm** after the move. Only the original meets the requirement.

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
| [Lantern 65 film](https://github.com/openai/community-plugins/tree/main/docs/media/physical-engineering/lantern-65) | Follow a custom board from schematic to frame clearance and a supplier quote. The [Whoop 65 recipe](references/whoop-65.md) uses purchased board envelopes. The [tray exercise](references/session-guide.md) has its own inspection rules. |

For new single-part studies, `init` now defaults to `mechanical-part`. Select `--profile drone-module` explicitly for the tray exercise. For a new multi-part product, use the [general assembly recipe](references/assembly-designs.md). Existing studies retain their saved profile.

<a id="data-flow-and-scope"></a>

## Permissions

The plugin reads and writes local project, runtime and delivery files. CAD setup downloads pinned dependencies. Builds execute Python, native tools and reviewed project code. Inspect received source, shell scripts, libraries and executables before running them. The CAD backend uses local state and disables upstream telemetry. Codex still uses the model provider and policies configured by its host.

If an assembly recipe contains `inputs/`, review that directory and set `"include_inputs": true` in `assembly.json` to package it. Review the delivery before sharing it. Editable sources, analysis inputs, native board files, supplier terms, logs and viewer links can contain sensitive information. Treat viewer URL tokens as credentials. A quote request is prepared locally. Get approval before disclosure and separate approval before purchase or release.

A passing check covers the specified files, models and limits. Physical fit, electrical performance, environmental tests and any regulated product approvals need their own evidence.

## Development

From the repository root, set `PE_RUNTIME` to the prepared runtime, export `PE_PYTHON="$PE_RUNTIME/bin/python"`, and run `npm run test:physical-engineering`. See the [test guide](https://github.com/openai/community-plugins/tree/main/tests/physical-engineering) for native prerequisites and skips.

[Apache 2.0](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md)
