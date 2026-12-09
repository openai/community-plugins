# Last Slide

Turn a meeting brief into a private presentation, correct a figure on one slide, rehearse with speaker notes or add a poll people can answer from their phones. Changes save directly to Last Slide. Review the result in Studio before presenting.

## Connect

Use a Codex client with plugin and remote MCP support, an internet connection, browser sign-in and a [Last Slide account](https://last-slide.com). Your organization must allow the external service. The publisher also distributes a marketplace with the same server name. Use one installation at a time so the selected grant is unambiguous.

```sh
codex plugin marketplace add openai/community-plugins --ref main --sparse .agents/plugins --sparse plugins/last-slide-edit
codex plugin add last-slide-edit@community-plugins
```

If the marketplace is already registered, make sure its checkout includes this folder and skip the add command. In Codex, open Plugins and authorize Last Slide when prompted. Check the account, destination and permissions in the browser. Start a fresh task after sign-in.

## Try a read first

> Use Last Slide to call check_connection. Tell me what this installation allows. Do not open or change any presentation.

Expect the selected account's effective capabilities. This works with an empty library. If sign-in fails, the check is missing or the destination differs from the one below, stop. Review the connection in Codex and [Last Slide settings](https://last-slide.com/settings/ai/connect). Never paste a password, token or authorization callback into chat.

## Make a disposable draft

> Create a private three-slide draft called “Bus trial”. We tried a later bus for six weeks. Attendance rose from 81% to 89%. We have no evidence of causation. Add brief speaker notes. On the last slide, add a real poll asking whether to extend the trial, with Yes and No as choices. Verify it and return the Studio link. Keep it unpublished.

Open the returned link. Check the three slides, notes and saved poll. To try a narrow edit, ask for just the speaker notes on slide two to mention the eight percentage point change. For a read-only rehearsal, ask for a 90-second talk track and explicitly leave the draft unchanged.

A lost create response can be retried with the same request ID and inputs. A stale edit must be reconciled against the latest slide. A successful write can outlive a failed verification request. Inspect the saved revision before repeating anything. A failed or partial visual check leaves the affected slides unverified.

## Access and data movement

- Codex connects to `https://last-slide.com/api/mcp?preset=edit` over HTTPS using browser OAuth. The service requests `decks:read` and `decks:write`. Codex manages credentials. No plugin file needs a secret. The read-only check does not make the grant read-only.
- The server limits this preset to presentation work. This package further limits the tools exposed in Codex to connection checks, starter and draft reads, previews, review, draft creation, edits and poll configuration. A client tool list is not an authorization boundary. File edits can replace or remove draft source, including shared components. Collaborators may see changes immediately.
- There is no tool here to publish, change access, delete a presentation, start a live session or read audience reports. A poll becomes available when the presenter runs it. Inspect any audience-facing copy separately.
- Only send material approved for **both** Codex and Last Slide. Tool inputs can include notes, slide source, identifiers and proposed changes. Last Slide stores drafts and revision history. Results can include titles, private notes, quiz answers, generated source, images, account or grant details and Studio links in the Codex conversation. A remote render may load resources referenced by the deck. Do not render untrusted content.
- Installation fetches the package from GitHub and stores it in the Codex plugin cache. This package contains instructions, configuration and an icon. It ships no executable, dependency installer, shell command, hook or background agent. Its workflows do not require local project files. Codex's own permissions and retention settings still apply. Check [privacy](https://last-slide.com/privacy) and [terms](https://last-slide.com/terms).

## Disconnect

Revoke the grant in [Connected apps](https://last-slide.com/settings/ai/connect), then remove this plugin.

```sh
codex plugin remove last-slide-edit@community-plugins
```

Other installations can have separate grants. Removing a plugin leaves saved drafts in the account. Delete disposable drafts from Studio or the library when finished.

## Source and license

Adapted from [the publisher's 1.0.1 Codex package](https://github.com/Anas-Lees/last-slide-plugins/tree/964a8b7c569f6ac81ff365ba2d45f9e74b973ddc/plugins/codex). The community package keeps the hosted workflows and narrows the client tool list. Local authoring and workspace transfers are outside this package.

Copyright 2026 Murhaf Abulees. The [MIT license](LICENSE) covers the plugin and its documentation. The Last Slide application and hosted service are excluded. No trademark rights are granted in its name or logo.
