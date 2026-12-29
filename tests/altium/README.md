# Test the standalone Altium preview

From a Git checkout, use Node.js 22.19 or newer and Python 3.14. The suite uses the standard library. Set `ALTIUM_PYTHON` to the Python executable path if needed, not a launcher command such as `py -3.14`. On Windows, use an approved test environment that permits creating symbolic links in a temporary directory for the path safety tests.

```sh
npm run validate:marketplace
npm run test:altium
```

The marketplace and [Altium workflow](../../.github/workflows/altium.yml) use the same master suite. It copies only [Altium](../../plugins/altium/README.md) into a fresh directory, checks skill discovery and guide links, runs the five command-line entry points and catches a reversed LED. A corrected six-pin comparison must pass. The remaining tests cover import generation, layout staging, pin and table readers, native report and plot fixtures, deterministic packaging, tampering and unsafe paths. None opens Designer.

The Altium job uses Node 22.19 with a pinned macOS KiCad 9.0.2 bundle, then Node 24 and 26 offline. The independent import test uses `PE_KICAD_CLI` and `PE_KICAD_PYTHON` from that bundle to [build the KiCad control](../../plugins/physical-engineering/references/new-board/README.md), import each EAGLE board and check the reopened geometry, pins, tracks and DRC. It skips without both executables on macOS.

The [receiving-side regression](../physical-engineering/integration/test_altium_handoff.py) runs with [Physical Engineering's master suite](../physical-engineering/README.md). It checks the reviewed digest, fit, purchasing, revision impact and a delivery rebuild. The installed plugins exchange data files only.

## Build the Windows kit

Choose a new output path. The builder includes the tracked Altium plugin, a one-entry local marketplace, the six-pin control, placed and routed pairs, a self-check and [Windows instructions](support/altium/START-HERE.md).

```sh
python3.14 -IS tests/altium/support/altium_kit.py ./altium-test.zip
```

To include an independent KiCad control, supply the directory from the completed KiCad 9.0.2 walkthrough. This option adds the saved project, BOM, placements and populated STEP.

```sh
python3.14 -IS tests/altium/support/altium_kit.py ./indicator-study ./altium-with-control.zip
```

Compare the printed SHA-256 after transfer. Extract the whole archive to a fresh directory and run `py -3.14 -IS .\check_kit.py` from its root. The self-check regenerates both import pairs and compares six pins. Follow the [licensed Designer checklist](../../plugins/altium/references/altium-qualification.md) separately for import, synchronization, editing, undo, save and reopen, native rules and Output Jobs. Record the exact build, variant, manual steps and which MCP tools were available.
