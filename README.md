# Community Plugins

A public, Git-backed marketplace of Codex plugins that developers, prospects,
and enterprise teams can inspect before they install. Each plugin is packaged
with its manifest, setup guide, tests, and license or third-party notices.

The CDE team stewards this collection of public plugins for enterprise use
cases. CDE maintainers review contributions and provide support through
repository issues on a best-effort basis; this
repository does not provide an enterprise support commitment or service-level
agreement.

Inclusion in OpenAI's official Plugins Directory requires a separate review. See
[OpenAI's plugin packaging docs](https://developers.openai.com/plugins/build/plugins)
for the distinction between public directory publishing and repo marketplaces.

## Add it to Codex

In Codex, choose **Add plugin marketplace** and use a repository slug or clone
URL, not a raw `marketplace.json` URL:

```text
Source: openai/community-plugins
Git ref: main
Sparse paths:
.agents/plugins
plugins
```

Those two sparse paths load the complete plugin catalog without pulling the
top-level test suites or demo media. Package-owned source, contract fixtures,
licenses and build receipts remain included. To fetch every repository file,
leave **Sparse paths** blank. To fetch only Grafana Observability, use these two
paths instead:

```text
.agents/plugins
plugins/grafana-observability
```

To fetch only ReviewOps Auditor + Benchmark, use:

```text
.agents/plugins
plugins/reviewops-auditor-benchmark
```

To fetch only React Native to SwiftUI, use:

```text
.agents/plugins
plugins/react-native-to-swiftui
```

To fetch only Altium, use these paths.

```text
.agents/plugins
plugins/altium
```

To fetch only Autodesk Fusion interoperability, use:

```text
.agents/plugins
plugins/autodesk-fusion
```

To fetch only Siemens NX, use:

```text
.agents/plugins
plugins/siemens-nx
```

To fetch only Physical Engineering, use:

```text
.agents/plugins
plugins/physical-engineering
```

Adding a marketplace makes its catalog available to browse. It does **not**
install, enable, or authenticate every plugin. After adding it, install only
the plugin you want.

The same flow from the CLI:

```sh
# Load the full catalog efficiently.
codex plugin marketplace add openai/community-plugins \
  --ref main \
  --sparse .agents/plugins \
  --sparse plugins

# Install one plugin from that catalog.
codex plugin add grafana-observability@community-plugins

# Or install the offline ReviewOps package.
codex plugin add reviewops-auditor-benchmark@community-plugins

# Or install the bounded native-migration workflow.
codex plugin add react-native-to-swiftui@community-plugins

# Or compare Altium pin lists and check supplied board exports.
codex plugin add altium@community-plugins

# Or install the Fusion interoperability preview (starts in synthetic fixture mode).
codex plugin add autodesk-fusion@community-plugins

# Or explore the offline NX connector study and local STEP checks.
codex plugin add siemens-nx@community-plugins

# Or connect mechanical, board, analysis and sourcing work in a local project.
codex plugin add physical-engineering@community-plugins
```

If you want a full checkout instead of a sparse one:

```sh
codex plugin marketplace add openai/community-plugins --ref main
```

The `@community-plugins` selector comes from the top-level `name` in
[the marketplace manifest](.agents/plugins/marketplace.json), not from the
GitHub URL. Start a new Codex task after installation so its skills and tools
are picked up.

## Available plugins

| Plugin                                                                         | Purpose                                                                                                                    | Learn more                                                                                                                |
| ------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------- |
| [Grafana Observability](plugins/grafana-observability/README.md)               | Inspect administrator-approved, read-only Grafana evidence for infrastructure, APM, logs, IoT/edge, and business KPIs.     | [Guide](plugins/grafana-observability/README.md) · [23-second demo](docs/media/grafana-production-monitoring-demo-8x.mp4) |
| [ReviewOps Auditor + Benchmark](plugins/reviewops-auditor-benchmark/README.md) | Normalize sanitized review-run exports, audit evaluation validity, benchmark lanes, and emit shadow-only guidance offline. | [Guide](plugins/reviewops-auditor-benchmark/README.md)                                                                    |
| [Local Review Workbench](plugins/local-review-workbench/README.md) | Explain a change, guide human review, and validate findings from bounded local review passes. Skills-only preview. | [Guide](plugins/local-review-workbench/README.md) |
| [React Native to SwiftUI](plugins/react-native-to-swiftui/README.md)           | Plan a bounded React Native/Expo feature migration, then port one explicitly approved slice with deterministic SwiftUI parity checks. | [Guide](plugins/react-native-to-swiftui/README.md) |
| [Altium](plugins/altium/README.md) | Compare schematic and PCB pins, stage changes on copies and check manufacturing exports. | [Find the reversed LED](plugins/altium/README.md#safe-first-run) |
| [Autodesk Fusion](plugins/autodesk-fusion/README.md) | Connect typed CAD/CAM operations, scoped Autodesk data, reviewed cloud recipes and engineering evidence; live qualification required. | [Guide](plugins/autodesk-fusion/README.md) |
| [Siemens NX](plugins/siemens-nx/README.md) | Review an NX part change, compare material and verify fit. Native operations require licensed Windows qualification. | [The 2 mm shift](plugins/siemens-nx/examples/port-shift/README.md) |
| [Physical Engineering](plugins/physical-engineering/README.md) | Design parts and assemblies, check fit and motion, and trace which results a revision affects. | [Lantern 65 Studio](docs/media/physical-engineering/lantern-65-studio/README.md) · [Watch the flight](docs/media/physical-engineering/lantern-65-studio/README.md#four-rings-and-a-roll) · [Examples](docs/media/physical-engineering/README.md) |
| [PCBA Engineering](plugins/pcba-engineering/README.md) | Reconcile assembly data, apply bounded revisions, and independently verify an offline PCBA handoff. | [Guide](plugins/pcba-engineering/README.md) · [2:27 demo](docs/media/pcba-engineering/README.md) |

Grafana Observability requires Codex and Node.js 22.19 or newer. Its manifest
declares both `Read` and `Write`. `Write` is limited to
plugin-owned local audit and evidence files; it does not write to Grafana,
datasources, dashboards, services, or deployments.

Its default startup uses a credential-free fixture, so you can verify the
install without touching a Grafana instance:

```text
Use $setup-grafana-observability to check the fixture profile and available packs.
```

ReviewOps Auditor + Benchmark requires Codex and Node.js 22.19 or newer. Its
manifest declares only `Read`; it has no app, MCP server, authentication,
network call, model replay, workflow execution, or writeback path. Its first
run is also synthetic and credential-free:

```text
Use $normalize-review-runs on the bundled synthetic fixture only. Explain the normalization summary, provenance checks, safety boundaries, and next safe step.
```

React Native to SwiftUI requires Codex and Node.js 22.19 or newer. Its
manifest declares both `Read` and `Write`: planning is read-only, while
writes are limited to an explicitly approved target directory for one feature
slice. It has no app or MCP dependency, does not copy source or assets into
the plugin, and does not promise App Store approval. Its first run is a
read-only parity-planning prompt:

```text
Use $plan-react-native-port to inspect only the declared React Native feature and propose a SwiftUI parity contract. Do not edit files yet.
```

[Altium](plugins/altium/README.md) includes an offline three-net example. Try it with Python 3.14 and no Designer installation. Live schematic access requires a separate Designer MCP connection. Native imports, edits and checks still need [licensed Windows testing](plugins/altium/references/altium-qualification.md).

```text
Use $use-altium to review the indicator example. Which pins changed? Leave the files untouched.
```

Autodesk Fusion requires Codex and Node.js 22.19 or newer. It declares `Read`
and `Write` for scoped desktop changes, local evidence and configured Autodesk
cloud operations. Authentication is `ON_USE`: the initial synthetic fixture
requires no Autodesk account or running Fusion process. Real desktop, cloud and
manufacturing use requires the appropriate license, profile, authority and
independent qualification; installation grants none of these.

```text
Use $setup-autodesk-fusion to check the synthetic fixture and explain the available connection modes. Do not connect to Autodesk or change a real model.
```

[Siemens NX](plugins/siemens-nx/README.md) includes a [six-case panel review](plugins/siemens-nx/examples/port-shift/README.md), a standalone STEP checker and a [licensed NXOpen exercise](plugins/siemens-nx/references/nxopen.md#run-the-licensed-test). In a fresh Codex session, try this with Node.js 22.19 or newer.

```text
Use $use-nx to review the 2 mm connector shift. Which panels can we keep, and can we recut existing stock? Keep Board B fixed.
```

Physical Engineering connects mechanical design, electronics and simulation. In **[Lantern 65 Studio](docs/media/physical-engineering/lantern-65-studio/README.md)**, follow one flight controller from the first fit check to a four-ring course in NVIDIA Isaac Sim on Brev.

| [1. CAD](docs/media/physical-engineering/lantern-65-studio/fit/README.md) | [2. PCB Design](plugins/physical-engineering/references/lantern-65-studio/README.md#2-trace-a-signal-to-a-physical-location) | [3. Simulation](docs/media/physical-engineering/lantern-65-studio/README.md#four-rings-and-a-roll) |
| --- | --- | --- |
| [<img src="plugins/physical-engineering/assets/lantern-exploded.jpg" width="280" alt="Exploded view of the frame and electronics">](docs/media/physical-engineering/lantern-65-studio/fit/README.md) | [<img src="plugins/physical-engineering/assets/lantern-board.jpg" width="280" alt="Populated Rev A board">](plugins/physical-engineering/references/lantern-65-studio/README.md#2-trace-a-signal-to-a-physical-location) | [<img src="plugins/physical-engineering/assets/lantern-takeoff.jpg" width="280" alt="Lantern 65 lifting off in Isaac Sim">](docs/media/physical-engineering/lantern-65-studio/README.md#four-rings-and-a-roll) |

All four screws line up, but the square board hits the frame in eight places. [Compare three outlines](docs/media/physical-engineering/lantern-65-studio/fit/README.md), trace M4 to the front-left motor and [watch the flight](docs/media/physical-engineering/lantern-65-studio/README.md#four-rings-and-a-roll).

At that motor, widening the guard caught a power lead. [See how Codex revised the assembly](plugins/physical-engineering/references/lantern-65-studio/revision/README.md) or [run the challenge](plugins/physical-engineering/README.md#revise-the-guard).

## Copy-paste Codex prompts

Try Local Review Workbench with its bundled synthetic example:

```sh
codex plugin marketplace add openai/community-plugins --ref main \
  --sparse .agents/plugins --sparse plugins/local-review-workbench
codex plugin add local-review-workbench@community-plugins
```

For an unmerged contribution, replace `main` with its candidate branch.
Start a new task and select **Review Local Changes** from the skill picker
or use its full name in the prompt.

```text
Use $local-review-workbench:review-local-changes on the bundled API example. Trace the caller and skip the answer key.
```

This preview contains instructions and fixtures, with no additional server,
authentication or runtime dependency. It uses the current Codex session's
available tools and configured model provider. ReviewOps evaluates review-run
exports; Local Review Workbench reviews code changes. See the plugin guide for
its data boundaries and manual evaluation steps.

Browse before installing:

```text
Add the Git-backed marketplace from openai/community-plugins at ref main. Use sparse paths .agents/plugins and plugins. List the available plugins and recommend the best fit for this repository, but do not install or authenticate anything yet.
```

Install one plugin:

```text
If community-plugins is not already configured, add it from openai/community-plugins at ref main using sparse paths .agents/plugins and plugins/grafana-observability. Install grafana-observability@community-plugins, explain its permissions and authentication policy, and give me the credential-free smoke-test prompt for a new Codex task.
```

Install ReviewOps without private data:

```text
If community-plugins is not already configured, add it from openai/community-plugins at ref main using sparse paths .agents/plugins and plugins/reviewops-auditor-benchmark. Install reviewops-auditor-benchmark@community-plugins, explain its read-only offline boundary, and give me the synthetic-fixture smoke-test prompt for a new Codex task.
```

Install React Native to SwiftUI with a read-only first run:

```text
If community-plugins is not already configured, add it from openai/community-plugins at ref main using sparse paths .agents/plugins and plugins/react-native-to-swiftui. Install react-native-to-swiftui@community-plugins, explain its Read and Write boundaries and ON_USE authentication policy, and give me the read-only parity-planning prompt for a new Codex task.
```

Install Physical Engineering:

```text
Add openai/community-plugins at ref main with sparse paths .agents/plugins and plugins/physical-engineering if needed. Install physical-engineering@community-plugins. Show me how to check two STEP files in a fresh chat and which dependencies I still need.
```

Review before adoption:

```text
Review openai/community-plugins before I install it. Inspect .agents/plugins/marketplace.json, each plugin manifest, declared capabilities, authentication policy, external endpoints, licenses, and setup instructions. Flag anything that needs security or admin review.
```

## Update or remove

```sh
# Refresh the Git-backed marketplace snapshot.
codex plugin marketplace upgrade community-plugins

# Reinstall a plugin after a new version is published.
codex plugin add grafana-observability@community-plugins
codex plugin add reviewops-auditor-benchmark@community-plugins
codex plugin add altium@community-plugins
codex plugin add react-native-to-swiftui@community-plugins
codex plugin add autodesk-fusion@community-plugins
codex plugin add siemens-nx@community-plugins
codex plugin add physical-engineering@community-plugins

# Remove the configured marketplace source.
codex plugin marketplace remove community-plugins
```

For an enterprise fork or private mirror, use its HTTPS or SSH clone URL and
make sure Git credentials already work non-interactively. Keep the same
`.agents/plugins/marketplace.json` and `plugins/<name>/` layout.

## Repository layout

Plugin master suites follow `npm run test:<plugin-name>` and are discovered by
`npm run test:marketplace`. Fusion's companion tests live under
[`tests/autodesk-fusion`](tests/autodesk-fusion/README.md), grouped into unit,
integration and security checks. The cold package suite needs no development
dependencies; the full master also rebuilds and runs the deeper Node/Python
contracts:

```sh
npm run test:autodesk-fusion:package
npm --prefix plugins/autodesk-fusion ci --ignore-scripts
npm run test:autodesk-fusion
```

Python 3.12 or newer is required for Fusion's development contract suite, not
for normal Codex startup. The test guide distinguishes synthetic, licensed,
installed-client and native-credential checks; a skipped gate is not a pass.

```text
.agents/plugins/marketplace.json      # Catalog and install policy
plugins/<plugin-name>/                 # One installable plugin
  .codex-plugin/plugin.json            # Required plugin manifest
  README.md                            # Cold-start setup and safety guidance
tests/<plugin-name>/                   # Plugin-specific verification
scripts/                               # Marketplace and package checks
```

## Trust and contributions

Treat every plugin as code you are choosing to run. Review its manifest,
capabilities, authentication policy, setup guide, and license before installing
it. This repository never needs credentials committed to it.

See [CONTRIBUTING.md](CONTRIBUTING.md) to add or update a plugin,
[SECURITY.md](SECURITY.md) to report a vulnerability, and
[CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) for participation expectations. The
repository is Apache-2.0 licensed; individual plugins may carry their own
license and third-party notices.

External contributors submit pull requests from forks. All non-owner PRs
require [human code-owner approval](SECURITY.md#code-owner-approval) on
the latest revision. CLA, test and security requirements apply to every PR.
Maintainers follow the
[repository access and merge policy](docs/maintainer-guide.md).
