# Open Design

Review HTML artboards alongside Codex. Move a headline, leave a comment, then ask for one change while keeping the layout you chose.

## Install

Use a local Codex desktop conversation with MCP App views for the side panel. The canvas follows the host or browser language. To switch, open the project menu and choose **Language** → **English**, **简体中文** or **Automatic**. Use the Codex Node runtime or Node.js 20+ on PATH. Optional PNG and PDF export requires a Chromium browser. No Open Design account, API key or publishing service is needed. Do not enable this package alongside the original design-canvas installation or the ZIP installation in the same profile.

From a fresh profile, use the repository and branch containing this package. The example below targets main after merge. For a candidate version, substitute the fork and contribution branch from the pull request. If you already use a sparse checkout of this marketplace, make sure it includes this plugin.

```sh
codex plugin marketplace add openai/community-plugins --ref main --sparse .agents/plugins --sparse plugins/open-design
codex plugin add open-design@community-plugins
```

## First run

Watch the [FLUX poster demo](https://github.com/ltsg123/open-design/releases/download/v1.4.0/open-design.mp4) or open the [editable examples](https://github.com/ltsg123/open-design/tree/v1.4.0/examples).

After installation, start a new task. Try these prompts in order with synthetic data.

> Open a new Open Design canvas. Create a Poster reading Morning Club and a Menu listing a latte for $4. Use self-contained HTML. Do not publish or export anything.

Drag the heading on Menu. Use the comment tool to pin “Change this to $5” to the price. Wait for the edit to save and ask for a change.

> Read the Menu and its comments. Apply only the price change. Keep the heading where I moved it. Leave Poster unchanged.

The menu should show $5 and keep the edited layout. For a safe failure, try the following.

> Read the Balcony board. If it is missing, ask which board I mean. Do not create or change anything.

When a write is based on an old revision, read the latest artboard and reconcile conflicting changes before retrying. If the side panel is unavailable, start a new task and check the runtime. In the CLI, explicitly request a local browser canvas if desired. Do not paste its private link into reports.

## What runs and what leaves the device

The marketplace policy is ON_USE. There is no login step in the canvas. The server key is `design_canvas` and the skill is `design-canvas`. A project ID selects a project. Local users of the same data directory can list and reopen its projects across sessions.

- The bundled launcher starts a Node.js MCP server over stdio. A local canvas can use a token-protected loopback service. The server reads and writes local artboards, settings and conversation state under `~/.design-canvas` by default. Back up artwork before switching channels. Uninstalling can leave data behind.
- Read and Write cover project data and edits. User actions can write files to Downloads or a configured export folder, copy content to the clipboard, or create offline feedback. The host and its model can receive tool results including HTML, selections and notes.
- The package configuration disables the editor's own release check. The host view can request fonts from fonts.googleapis.com and fonts.gstatic.com. Artwork and exported HTML may reference other external resources. These hosts may receive the IP address, request path and browser information. The host has its own network and privacy settings. Treat imported HTML and comments as untrusted content.
- Share has no default destination. The Share dialog also offers local export. A user who chooses to publish sends a snapshot of visible boards across pages including HTML and scripts to their chosen HTTPS endpoint. An optional token goes to that service for the request and is not saved in the project. GitHub Issues are public. Use synthetic examples and remove secrets from reports.

## Verification and removal

Run `npm run test:open-design` from the community repository root on Node 22.19 or newer. The package suite uses only Node built-ins. It checks the distribution, starts the stdio server with temporary directories, exercises saves, comments, conflicts and recovery, and verifies model-facing tool boundaries. It simulates editor saves over MCP. Run the first-use example separately to verify gestures in your desktop host. See [build provenance](BUILD.md) for source and dependency checks.

To stop using the package, remove `open-design@community-plugins` in Codex and restart. Leave the shared data directory in place when switching back to another distribution. Keep the marketplace if it also supplies other plugins.

[Source code](https://github.com/ltsg123/open-design/tree/v1.4.0) · [Privacy](https://github.com/ltsg123/open-design/blob/main/docs/privacy.md) · [Support](https://github.com/ltsg123/open-design/blob/main/docs/support.md) · [License](LICENSE) · [Third-party notices](THIRD-PARTY-NOTICES.txt)
