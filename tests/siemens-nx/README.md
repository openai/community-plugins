# Siemens NX verification

Run the master command from the repository root with Node.js 22.19 or newer and Python 3.11–3.14 on PATH.

```sh
npm run test:siemens-nx
```

The master discovers all Node test files and Python `test_*.py` modules, then runs the licensed harness only when explicitly enabled. It does not install tools, download models, change the real Codex profile or initiate a licensed operation by default. A missing optional runtime appears as a skip. A configured but broken runtime fails its tests.

| Layer | What is actually exercised |
| --- | --- |
| Package | Build the local marketplace ZIP twice, compare bytes, verify checksums, extract it, run its CLI, check skill links and load an isolated copy of its MCP server |
| Protocol and security | Initialize over actual stdio, list and call tools, bound request size, reject extra arguments, unexpected paths, aliases, duplicate keys, invalid units, substituted files and inconsistent measurement summaries |
| Native source | Exercise the fixed NXOpen journal against doubles and the Node transaction against an injected process double. Simulate refusal, expiry during confirmation, changed sources and geometry, failed translation and uncertain completion |
| Study | Compare the shipped STEP hashes and analytical volumes, run all six recorded decisions, test the slider, front projection, reset, source links and the generated [overview](../../plugins/siemens-nx/examples/port-shift/overview.svg). The JavaScript unit checks exercise handlers without a browser |
| Optional OCP | Reopen the actual solids, compute all 17 pairs per case, check containment, compare all five panels with solids built from the drawing dimensions and test the one-command study in a detached install |
| Optional Physical Engineering | Regenerate all seven models, inspect and remeasure them with the PE CLIs, reimport assemblies, check the failing solid, reconcile an NX-format handoff and trace changed inputs |
| Optional licensed NX | Author, inspect, decline, edit, save, reopen, translate and measure a real native synthetic part on an interactive Windows NX 2512 workstation |

## Enable the geometry checks

For the standalone checker use a clean Python environment and the package's fixed [dependency](../../plugins/siemens-nx/runtime/requirements.txt). No sibling plugin is imported by this path.

```sh
python3 -m venv "$HOME/nx-fit"
"$HOME/nx-fit/bin/python" -m pip install -r plugins/siemens-nx/runtime/requirements.txt
export SIEMENS_NX_FIT_PYTHON="$HOME/nx-fit/bin/python"
npm run test:siemens-nx
```

For the cross-plugin check, prepare the [Physical Engineering runtime](../physical-engineering/README.md) on its supported host and set `NX_EXAMPLE_PE_RUNTIME` to that environment. The master also recognizes the marketplace runner's `PE_RUNTIME`. It can use that environment for the OCP checks if a separate interpreter is absent. `NX_TEST_PYTHON` overrides the parent Python command. See [fixture reproduction](geometry/README.md).

To include a real local Codex install, set `NX_TEST_CODEX=1` with a supported Codex CLI on PATH. The test creates a temporary home and local catalog, verifies exactly one enabled server, renames the extracted source and calls the installed copy. All artifacts of this test are confined to its disposable folder.

```sh
NX_TEST_CODEX=1 NX_EXAMPLE_PE_RUNTIME="$PE_RUNTIME" npm run test:siemens-nx
```

For a live Windows qualification, follow the [licensed procedure](../../plugins/siemens-nx/references/nxopen.md#run-the-licensed-test) with `NX_REQUIRE_LIVE=1`. Both the master and the installed package run the same [example](../../plugins/siemens-nx/examples/port-shift/qualify.mjs). It requires operator participation, a trusted launcher pin and a fresh private workspace. The live flag on any other platform fails. Record the precise NX maintenance release, Windows build, license features and actual evidence. Doubles, successful installation and standalone STEP checks cannot qualify a native release.

From an installed package with only Node and the configured OCP interpreter, run `node runtime/cli.mjs study <new-directory>`. Expect a Markdown review and JSON record for six fits and four solid comparisons. Check that all five post-baseline fits used identical Board B bytes. A centered candidate must remove 32 mm³ on the right and add 32 mm³ on the left. The original wide option needs no change to fit. When comparing that wider shape to panel A, expect 48 mm³ removed and zero added.

## Visual and engineering review

Open [The 2 mm shift](../../plugins/siemens-nx/examples/port-shift/index.html) locally on a desktop and at 390 and 320 CSS pixels. Check all six tabs, keyboard navigation, both projections, the case-specific file links and the reset action. Drag the shifted panel control to +1 and +2 mm. The live preview must keep the saved evidence separate. On a centered wide opening, the top and bottom faces limit clearance to 2 mm even though each side has 3 mm. Review the [evaluation prompts](evals.md).

Regenerate the Markdown overview only when changing its corresponding viewer.

```sh
node --input-type=module -e 'import {preview} from "./tests/siemens-nx/support/study.mjs"; process.stdout.write(preview())' > plugins/siemens-nx/examples/port-shift/overview.svg
```

## Package for an offline reviewer

```sh
python3 -B tests/siemens-nx/support/package_preview.py /absolute/path/to/new-output
```

The archive contains a one-entry `siemens-nx-preview` marketplace, the standalone plugin, a checksum inventory and minimal setup instructions. The builder refuses to overwrite an archive. Its checksums detect subsequent changes relative to the original inventory. Distribute the archive digest separately if authenticity matters.

The [single CI job](../../.github/workflows/siemens-nx.yml) runs the same master suite on macOS with Node 22.19.0, 24 and 26 sequentially, independent OCP and Physical Engineering environments, and an audit of the OCP environment. The marketplace dispatcher calls the same command. The interactive Windows check, real Codex home smoke test and visual acceptance are separate from the default hosted job.
