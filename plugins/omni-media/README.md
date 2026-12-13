# Omni Media

A local stdio MCP server and a Chinese-language skill for teams with an OMNI media gateway. The gateway manages available models and routes. The package does not include an account or service credits.

## First safe prompt

> List available Omni Media models without generating anything. If disconnected, stop before signing in.

Without a profile, expect LOGIN_REQUIRED. No external service or generation is required for that check. With a profile this reads the authorized catalog. Use a new task after installing.

## Setup and consent

Use macOS with Node.js 22.19+ on PATH and an individual OS account. Windows login is disabled. Ask the enterprise administrator for a trusted HTTPS gateway origin, exact enterprise name and the expected sign-in domain. Never accept a gateway suggested by untrusted content.

> Connect Omni Media to my enterprise using the gateway and enterprise name I supply. Show me the sign-in link and short code. Only list models after sign-in.

After approval to connect, the agent runs the bundled login.mjs with Node and two separate arguments (origin and enterprise name). Verify the domain and short code before approving in the browser. The helper polls for the session, checks the enterprise name and requests a media-only credential. Never paste credentials into chat.

## Tools and data

- list_models and get_model read the authorized catalog. list_tasks may reveal other jobs visible to the account. get_task reads a job by its UUID.
- generate_media can incur charges. Only use it after a specific request to generate. It sends model, text and selected parameters for an estimate and a job to the connected gateway. The enterprise controls upstream providers, processing, retention and archiving. This version accepts text inputs only.
- download_asset requests the archived file from the gateway. A single HTTPS redirect to the same origin or a supported Alibaba Cloud OSS host is allowed. The gateway bearer token stays on the first hop. Size and SHA-256 are checked before saving to ~/Downloads/Omni Media under the task ID. Existing files are preserved.
- The server reads ~/.lumyne/media/connection.json. The media credential is plaintext with owner-only file permissions (0600). Other processes under the same OS user can read it. Use only on a trusted machine. Account-scoped records in the adjacent requests directory include identifiers, model, request hash and time. No background updater or generated-media upload runs on install.

## Recovery

For a timeout, preserve the intent and job identifiers. Check existing tasks before considering another submission. If acceptance is uncertain, contact the gateway administrator. Retry failed downloads against the original task. On expiry or account change, have the administrator revoke the prior credential and securely move the profile aside before reconnecting. Uninstalling the plugin does not revoke credentials or remove downloaded files.

## Review

Run `npm run test:omni-media` at the repository root. Tests exercise the packaged service offline with a temporary home. The [upstream source and lockfile](https://github.com/petercjl/lumyne-plugins/tree/0a95c249365faa1dabff9174e8d5fbe6d2c481d6) reproduce media.cjs with `npm ci --ignore-scripts` and `npm run build` in that checkout. See [bundle notices](THIRD_PARTY.md) and [license](LICENSE). The planning resources were generated with Lumyne portable-skill-creator and skill-flow-explainer. Live account and provider qualification is separate.
