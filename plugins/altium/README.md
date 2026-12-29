# Altium for Codex

**Six pins, three nets, one reversed LED.** Both versions of the indicator board have the same parts and pin count. Find the swapped pins before you approve the change.

This standalone community preview checks saved Altium Designer exports, prepares editable import files and stages PCB changes on copies. The offline tools use Python 3.14 and its standard library. You can try them without Altium, a second plugin or a network connection. Native workflows still need [licensed Windows qualification](references/altium-qualification.md).

## Install

From the root of a marketplace checkout containing this preview, run

```sh
codex plugin marketplace add .
codex plugin add altium@community-plugins
```

If you have the Windows test kit, follow its `START-HERE.md` instead. It uses `altium@altium-preview`. Start a fresh Codex chat with Python available.

## Safe first run

> Use $use-altium to review the indicator example. Which pins changed? Leave the files untouched.

Or run this read-only check from the **Altium plugin directory**. On Windows, replace `python3.14` with `py -3.14`.

```sh
python3.14 -IS scripts/altium.py compare-nets references/altium-indicator/expected.csv references/altium-indicator/swapped.csv
```

Expect **exit 1** with `"status": "mismatch"`. Compare the [circuit requirement](references/altium-indicator/expected.csv) with the [deliberately faulty pin list](references/altium-indicator/swapped.csv). D1 pin 2 is the anode in this example.

| Net | Required connection | Supplied connection |
| --- | --- | --- |
| VCC | J1.1 → R1.1 | J1.1 → R1.1 |
| LED_A | R1.2 → **D1.2** | R1.2 → **D1.1** |
| RETURN | **D1.1** → J1.2 | **D1.2** → J1.2 |

To see a passing comparison, generate the [routed indicator](references/altium-design.md) in a new folder outside the plugin. In a POSIX shell, start at the plugin directory.

```sh
example=references/altium-indicator
work=$(mktemp -d) &&
python3.14 -IS scripts/altium_design.py build "$example/parts.json" "$example/wire.json" "$work/routed" --layout "$example/layout.json" &&
python3.14 -IS scripts/altium.py compare-nets "$example/expected.csv" "$work/routed/expected.csv"
```

Expect `match` and exit 0. This checks the wiring plan against six specified pins. The generated schematic and board are EAGLE XML for Designer's Import Wizard. Import, synchronization, electrical rule checks (ERC) and PCB design rule checks (DRC) remain pending.

## Work with a board

| Skill | Start here | Evidence |
| --- | --- | --- |
| [Use Altium](skills/use-altium/SKILL.md) | [Inspect a saved project](references/altium.md#identify-the-source) or [query a live schematic](references/altium.md#work-in-the-live-schematic) | Selected documents and hashes, or compiled pins and rule findings from the active project |
| [Modify an Altium Design](skills/modify-altium-design/SKILL.md) | [Build an import pair](references/altium-design.md), [stage moves or routes](references/altium-layout.md) or [restore one straight track](references/altium-routing.md) | Import sources or a staged PCB, exact plan and inspection steps for the operator |
| [Verify an Altium Design](skills/verify-altium-design/SKILL.md) | [Compare pins](references/altium.md#compare-a-schematic-export-with-or-without-mcp), [capture a variant](references/altium.md#update-the-pcb-and-export-one-revision) or [check release outputs](references/altium-release.md) | Pin differences, normalized BOM and placements, source snapshot and optional fabrication package |

For live work, use a licensed Windows installation of Designer 26.5 or later. Scripting and the EAGLE importer are needed only for their respective workflows. Altium's optional [Designer MCP extension](https://www.altium.com/documentation/altium-developer-center/quick-starts/ad-mcp) requires separate access, licensing and setup. This plugin installs no MCP server. Inspect available tools on the target build. Schematic editing is experimental. Layout staging uses reviewed DelphiScript in Designer.

## Permissions and recovery

- **Read** only selected trusted files. Project inventory follows the listed local documents and explicitly included dependencies. Binary design files stay opaque to Python. Use native reports for electrical and layout conclusions.
- **Write** to fresh local folders outside the plugin and source project. Staging leaves the original intact. Review scripts, file paths, units and the active copy before applying any change. Only the operator should accept dialogs or save the edited board.
- **Offline checks** use no credentials and make no network calls. Designer and its workspace use the operator's account. File contents and tool responses used in chat enter the configured Codex session. Snapshots may contain editable sources, library assets and internal paths. Review sharing rights and contents before transfer. No uploads, orders or workspace releases are automatic.
- **Stop on errors** and investigate missing files, failed comparisons and unsupported reports. On a partial or uncertain native edit, preserve the evidence, discard the unsaved working copy and inspect the original before trying again. Never overwrite a previous result or treat skipped checks as passes.

## Use with Physical Engineering

For both plugins, include `.agents/plugins`, `plugins/altium` and `plugins/physical-engineering` in a sparse checkout. After refreshing the marketplace, run `codex plugin add physical-engineering@community-plugins` even if you had an earlier version. Check for `0.5.0-preview.4` or later and start a fresh chat.

An Altium-only review can stop at the checked board outputs. For enclosure fit, purchasing, revision impact or an engineering handoff, give the optional Physical Engineering plugin the [reviewed snapshot and separate digest](references/altium.md#share-a-snapshot-with-physical-engineering). Retain the editable design in Designer. A changed board needs fresh exports.

## Remove

Run `codex plugin remove altium@community-plugins` or remove the test kit's `altium@altium-preview` if you used that marketplace. Saved studies, Designer and any separately configured MCP connection remain in place.

Licensed under [Apache 2.0](LICENSE). This community project is independent of Altium.
