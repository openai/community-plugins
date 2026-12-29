# Compatibility and qualification

Physical Engineering `0.5.0-preview.4` ships three Codex skills and local command-line tools. Choose dependencies by task. The [exchange guide](tool-exchange.md) lists the files to bring from each editor.

| Task | Requirements | What the checks establish |
| --- | --- | --- |
| Record and compare local revisions | Python standard library, no CAD runtime or vendor account | Named files match the recorded hashes. External results and remote versions need separate review. |
| Measure STEP fit, build parts and rebuild assemblies | Tested on macOS arm64 with Python 3.14 and a runtime prepared by uv | Measurements on the supplied solid geometry in the declared pose. Check missing bodies, units and tolerances. |
| Author or verify native KiCad work | Separate KiCad installation. See [board checks](board-design.md) and [circuit commands](circuit-authoring.md). | The native CI run uses KiCad 9.0.2 and matching stock libraries. Review results on other versions. Explicit signal paths and the saved board are checked within the documented command limits. |
| Exchange files with other CAD, ECAD, PLM or analysis tools | Selected exports and access to the owning tool for native edits | The package can check local solids, mapped tables and file records. No live sync, native round trip or solver qualification is implied. |
| Trace downstream effects | Python standard library and [exchange records](tool-exchange.md#trace-a-change-through-the-project) | Lists recorded work that needs review, including unchanged intermediates. Check unrecorded dependencies separately. |
| [MuJoCo diagnostic](simulation/mujoco.md) | Separate Python 3.12 environment with MuJoCo 3.8.0 and NumPy 2.2.1. Exercised on macOS arm64. | Checks center and off-center force response on a free body. Each project model needs its own checks. |
| [Isaac Sim diagnostic](simulation/isaac-sim.md) | Tested with NVIDIA’s Isaac Sim 6.2.0 Linux container on a Brev RTX A6000 and driver 595.91.07. | The CPU PhysX force cases and two RTX frames passed. Repeat the diagnostic on the target host and verify project physics separately. |
| Run repository tests | Node.js 22.19 or later, prepared CAD runtime and test dependencies | The master job runs Node 22.19, 24 and 26 sequentially. Native KiCad and full replay coverage run on the configured first pass. Read skips for each run. |

The CAD runtime pins Text-to-CAD `cad` and `cad-server` 0.10.3, build123d 0.13 and OCP 8.0. See [dependency pins](../scripts/requirements.txt). The inspected Text-to-CAD source revision was `4d42cb0bd9a61b46254bc8cf9bd9ae1f45c3295b`. Each build records runtime versions. The assembly viewer is included in the delivery. The optional [Text-to-CAD editor tools](https://github.com/earthtojake/text-to-cad/blob/v0.10.3/docs/install.md) have separate setup instructions.

[Published STEP examples](step-examples.md) exercise solid import, placement, interference and rejection of unsupported surfaces. Those tests use saved files.

## Install from the command line

For the published version, add the marketplace once. If you already use its Git-backed `main` catalog and it includes this plugin, refresh it with `codex plugin marketplace upgrade community-plugins` instead.

```sh
codex plugin marketplace add openai/community-plugins --ref main \
  --sparse .agents/plugins --sparse plugins/physical-engineering
```

To also prepare Altium snapshots in the same checkout, include `--sparse plugins/altium` in the command above and install `altium@community-plugins` separately. Receiving a [reviewed snapshot](tool-exchange.md#receive-an-altium-snapshot) needs only Physical Engineering, starting with `0.5.0-preview.4`.

For a local checkout, use `codex plugin marketplace add /absolute/path/to/community-plugins` in place of that command. Then install or reinstall the plugin.

```sh
codex plugin add physical-engineering@community-plugins
codex plugin list --marketplace community-plugins --json
```

Check the installed version and start a fresh chat. For the shell examples, use the **Installed plugin root** printed by `codex plugin add` as `PE_PLUGIN`. The list command's `source.path` points to the marketplace copy. In Desktop, ask Codex for the installed folder containing both `scripts/engineering.py` and the loaded `skills/engineer-subsystem/SKILL.md`.

```sh
export PE_PLUGIN="/replace/with/the/installed/plugin/root"
python3 "$PE_PLUGIN/scripts/engineering.py" --help
```

Run examples in a separate writable project folder. For CAD work, [prepare the runtime](assembly-designs.md#prepare-the-runtime-once). The pins changed in `0.5.0-preview.4`. If upgrading, run setup again with a new `PE_RUNTIME` directory and use its `bin/python` for `PE_PYTHON`. Keep the earlier runtime for reproducing older studies.

### Try a commit without replacing your catalog

Codex can register only one source per marketplace name in a profile. To check a change under review, open a new terminal outside any marketplace checkout. Use a temporary CLI profile and replace `COMMIT_SHA` with the full commit ID.

```sh
export CODEX_HOME="$(mktemp -d)"
codex plugin marketplace add openai/community-plugins --ref COMMIT_SHA \
  --sparse .agents/plugins --sparse plugins/physical-engineering
codex plugin add physical-engineering@community-plugins
codex plugin list --marketplace community-plugins --json
```

Use the printed installation path in this shell. The temporary profile has separate settings and may need sign-in for a Codex chat. Closing the terminal leaves your usual profile selected elsewhere.

## Upgrading

- For a [purely mechanical assembly](new-assembly.md), set `"mechanical_only": true` in `assembly.json` to omit `boards.md`. Existing recipes still require their board notes. Rebuild mechanical-only deliveries with the scripts they include.
- Bare `init` and the Python `initialize()` helper now select [mechanical-part](custom-part.md). For the two-part tray example use `init STUDY --profile drone-module`. Saved studies retain their selected profile. Studies pin their tools. Keep the matching package to resume one, or start a separate study after upgrading.
- [Assembly recipes](assembly-designs.md) use the general inspector unless they select a specialized example. Before upgrading, check whether a recipe already has a directory called `inputs/`. Move unrelated files out. Set `"include_inputs": true` in `assembly.json` to deliver the remaining contents. The build stops if the directory is present without this setting. Reserve `inputs/records/` for [exchange records](tool-exchange.md).
- Recheck earlier clearances if a STEP export included any surfaces or edges outside solid bodies. Older fit reports could ignore loose geometry in a compound. Use `inspect-step` to locate it and the [fit guide](fit.md) to repeat the measurement.
- Recheck `inspection.gaps` results for multi-solid parts where one body could sit entirely inside another. Earlier checks could report a positive surface distance despite overlapping material. Preserve the original delivery and run the current `assembly-verify` on a copy. An archived checker still uses its original algorithm.
- Use an archived handoff's own rebuild script. An assembly rebuild remeasures exported geometry, reconstructs the workbook and checks its files. It preserves supplied sources and reports. Review executable code before running it. Hashes detect differences from a trusted baseline.

## What still needs testing

Run the [repository suite](https://github.com/openai/community-plugins/tree/main/tests/physical-engineering) for automated coverage. Test discovery in a fresh Codex session, interactive viewer behavior, each native editor and the physical design separately. Historical recordings describe their own revisions. Recheck a current design against its actual requirements.

The community marketplace and the official Plugins Directory have separate review processes.
