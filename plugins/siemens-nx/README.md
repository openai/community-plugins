# Siemens NX for Codex

**Can we keep the panels we already cut?** A board revision moves connector J1 by 2 mm. The board outline and mounting pattern stay the same, but the connector hits the wall. Use [The 2 mm shift](examples/port-shift/README.md) to decide which panel still fits, what to change for the next batch and why moving an opening is different from widening it.

[![Board B overlaps the original opening by 4 mm³. Recentering gives 1.50 mm of clearance.](examples/port-shift/overview.svg)](examples/port-shift/index.html)

This standalone community preview includes an [interactive review](examples/port-shift/index.html), a local solid checker and a [licensed NXOpen exercise](references/nxopen.md#run-the-licensed-test). The exercise creates a parametric panel, changes `port_center_x` on a copy and checks the reopened model. Physical Engineering is optional. No Siemens binaries, licenses or customer models are included.

| What you want to do | What you need | Evidence you get |
| --- | --- | --- |
| Explore the example | Local browser, or Codex with Node.js 22.19+ | Six recorded cases, hashes and a cross-section calculation |
| Measure STEP files and compare revisions | Node and a local Python environment with Open CASCADE | Reopened solids, closest points, collision volumes, material added and removed, and STEP previews |
| Inspect, export or change a native part | A licensed Windows NX 2512 workstation and local qualification | Experimental NXOpen batch provider. Native execution still needs verification on the target build |
| Review in Physical Engineering | The two STEP files and evidence folder, plus the reviewer's CAD runtime | A fresh fit report and optional revision tracking |

## Install

From a checkout containing this preview, run at the repository root. The separately packaged ZIP uses the marketplace name `siemens-nx-preview` instead. Its top-level README has the two corresponding commands.

```sh
codex plugin marketplace add .
codex plugin add siemens-nx@community-plugins
```

Start a new chat with Node on the host's PATH. Try this before configuring any CAD software.

> Use $use-nx to review the 2 mm connector shift. Board B is frozen. Which panels can we keep? Can we recut panel A or do we need a new part? Show where material changes. Stop before editing.

From this plugin directory you can also run the following commands without a Codex session. No npm install, compiler, network service or NX installation is needed for the first three commands.

```sh
node runtime/cli.mjs status
node runtime/cli.mjs example shifted
node runtime/cli.mjs tools
```

## Measure a pair of STEP files

Use a dedicated local directory that you own, outside the plugin. Put only explicitly selected trusted CAD inputs under `inputs/`. Use simple names without subdirectories or links. This example uses a POSIX shell, Python 3.11–3.14 and a new local virtual environment. Use a Python build with a wheel for the [pinned dependency](runtime/requirements.txt).

```sh
python3 -m venv "$HOME/nx-fit"
"$HOME/nx-fit/bin/python" -m pip install -r runtime/requirements.txt
export SIEMENS_NX_FIT_PYTHON="$HOME/nx-fit/bin/python"
mkdir -p "$HOME/nx-review/inputs"
export SIEMENS_NX_WORKSPACE="$(cd "$HOME/nx-review" && pwd -P)"
```

On Windows, use `py -3.14 -m venv C:\nx-fit` followed by `C:\nx-fit\Scripts\python.exe -m pip install -r runtime\requirements.txt`. Set `SIEMENS_NX_FIT_PYTHON` to that Python executable. The fit environment is separate from the interpreter installed with NX.

From the installed plugin root, run the full study into a **new** directory. It needs only `SIEMENS_NX_FIT_PYTHON` and never launches NX. Open `change-review.md` in the output folder for the design decision, six measured assemblies, the interference solid and four material comparisons.

```sh
node runtime/cli.mjs study "$HOME/nx-review/port-shift"
```

For interactive tool calls, restart Codex with the environment available to its process. A shell export in a different app does not configure an already running desktop client. Ask for a **fresh measurement** with [$verify-nx-design](skills/verify-nx-design/SKILL.md). For step-by-step commands, see [Reproduce it](examples/port-shift/README.md#reproduce-it).

For your own designs, see [handoff and verification](references/handoff.md). You can start with two owner-supplied STEP files or an NX export from this plugin. A fit requires explicit revisions, known solid counts, matching SHA-256 digests, confirmed placement and a minimum gap. Never accept a matching file hash as the fit decision.

## Use a native NX part

**The NXOpen provider is experimental.** Run the [licensed qualification procedure](references/nxopen.md#licensed-acceptance) before trusting it with engineering work. It targets one fully loaded, self-contained, file-managed millimeter solid part on Windows NX 2512. It starts a clean batch session for each operation. It has no access to a user's current selection or unsaved desktop state, and excludes assemblies, Teamcenter, linked designs, drawings and CAM.

1. Have the operator set `SIEMENS_NX_WORKSPACE` to an existing private local directory. Create `inputs` there and place a trusted engineering copy in it. Keep the source revision with its owner. Use a local disk, no shared or synchronized folders, symlinks or junctions.
2. Set `SIEMENS_NX_RUNNER` to the absolute Siemens `NXBIN\run_journal.exe` path and `SIEMENS_NX_RUNNER_SHA256` to its independently approved SHA-256. Check the vendor installation and signature before pinning. Refresh the pin after an approved upgrade. A matching launcher alone does not verify the NX libraries or license.
3. Start Codex with those settings. Use [$use-nx](skills/use-nx/SKILL.md) to inspect expressions and their direct dependents, body bounds and cylindrical faces. Use `nx_export` to write a fresh STEP and manifest. Confirm the exported bodies in an independent reader.
4. Edits start disabled. An operator may set `SIEMENS_NX_ALLOW_EDIT=1` for a controlled session. Use [$modify-nx-design](skills/modify-nx-design/SKILL.md) to plan one independent numeric length change. Verify the input hash, exact previous value, proposed value, dependencies and protected geometry. A plan is local to one process, expires after ten minutes and is consumed once. The Windows prompt defaults to No.
5. An approved edit runs on a private staged copy. The provider regenerates, saves, reopens and exports. Check the receipt, original digest, changed dimensions, protected features and new fit on the released candidate. Do not promote a candidate while any required check remains unresolved. Unset the edit switch and restart Codex when done.

The CLI uses the same tool registry. For a preview of the command surface run `node runtime/cli.mjs help`. The `change` command starts the complete plan and interactive confirmation flow. For a **plan only**, use `nx_plan_change` in a persistent MCP session.

## Tool map

| Purpose | Local tools |
| --- | --- |
| Check configuration and explore evidence | `nx_status`, `nx_review_example` |
| Inspect or export an NX copy | `nx_inspect`, `nx_measure`, `nx_export` |
| Author the synthetic native panel for qualification | `nx_create_fixture` |
| Review, apply and reconcile an edit | `nx_plan_change`, `nx_apply_change`, `nx_operation_status` |
| Create a review from a sample, NX operation or supplied files | `nx_prepare_example`, `nx_prepare_handoff`, `nx_prepare_step_pair` |
| Remeasure solids or reconcile saved evidence | `nx_check_fit`, `nx_verify_handoff` |
| Compare single-solid panel revisions against the same board | `nx_compare_revisions` |

The local stdio server accepts typed requests. It exposes no arbitrary journal, shell command, network listener, output path, interpreter or confirmation override. The server config forwards only named operator settings. Native execution starts installed Siemens software with the user's permissions. Use trusted models, workspaces, interpreters and installation media. Staging cannot isolate malicious vendor extensions or other processes running as that user. Tool responses may include local paths, dimensions, expression names and fingerprints. Follow your organization's rules for sharing design information with Codex and with reviewers.

## Recover an interrupted operation

The workspace contains `operations/<id>` for native outputs and `reviews/<id>` for fit exchanges. Preserve both when investigating a failure. Only a `completed.json` receipt identifies a published native operation. `started.json` by itself, `uncertain.json`, a timeout or lost connection leaves completion unknown. A failed operation may have partial artifacts. Do not reuse them.

- Look up the ID with `nx_operation_status` for a write. Inspect `.siemens-nx.lock` for the owning process and job identity. A timed-out read also retains its lock and attempts to record an uncertain inspection. If disk writes failed, reconcile directly from the lock and the local diagnostic.
- Have the workstation operator reconcile any remaining NX process, prompt and private job directory. Decline stale prompts. Confirm the original source digest and check any retained files before archiving them.
- Only after the operator establishes the job has stopped and reconciles its outputs should they clear an abandoned lock. The plugin never steals one. Return to inspection and create a new plan. Never retry an uncertain edit automatically.

## Remove

Remove `siemens-nx@community-plugins` in Codex or use `codex plugin remove siemens-nx@community-plugins`. Use the preview marketplace name if installed from the ZIP. Unset the five `SIEMENS_NX_*` settings shown above and restart the client. User workspaces, Python environments and Siemens software are separately owned and remain in place.

Licensed under [Apache 2.0](LICENSE). Siemens and NX are trademarks of their respective owners. This community project is independent of Siemens.
