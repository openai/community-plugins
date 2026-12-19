# Verification scope — 2026-12-07

## Observed live behavior
- Official endpoint accepted Codex OAuth sign-in.
- `rewarx_get_account` returned successfully through the loaded MCP tools.
- `tools/list` exposed 17 tools during connection inspection.
- A 2K model-photography request returned `status=done`, one output and 2 credits used.
- A blocked source image returned HTTP 403; an accessible alternative succeeded.

No account identifiers, OAuth tokens, private paths, customer photos or copied third-party runway images are bundled as fixtures. The earlier runway generation is not a redistributable marketing demonstration in this package.

## Automated checks
The canonical `npm run test:rewarx-studio` suite checks endpoint allowlisting, package references, installation policy and the absence of executable hooks or embedded credentials. It performs no network requests and no paid generations.

## Not yet qualified
- Each generation tool individually, ChatGPT/mobile, browser OAuth revocation and recovery, and long-running or concurrent generation.
- Public directory eligibility, OpenAI developer verification, and service-side storage, retention and provider behavior.
- Automatic CI does not authenticate or spend real account credits.
