# Podhoc for Codex

Turn a reading list into a private podcast. You can compare the credit cost of a five-minute and a ten-minute episode before choosing one. After generation, the plugin retrieves a signed audio download for the account owner.

## Connect an existing account

1. Sign in to Podhoc with an active or trialing Pro account. In API access, create a delegated key with an expiry, a credit limit and the scopes you need. `read` is sufficient to check your balance and get a quote. Add `generate` to create an episode. [Podhoc API access](https://app.podhoc.com/account/api-access)
2. Supply the key to your **local Codex CLI** as `PODHOC_API_KEY` through your shell’s secret manager. The native MCP transport reads it from the process environment and sends it only to `https://api-ext.podhoc.com/v1/mcp` in `X-Api-Key`. Start a new Codex session after setting the variable. Remote executors may require separate administrator configuration for custom headers.
3. Add the marketplace with `codex plugin marketplace add openai/community-plugins`, then run `codex plugin add podhoc@community-plugins`. Ask **“Use $podhoc to estimate a five-minute English episode from one source with one voice. Show my account balance and wait for approval.”** This first prompt spends zero credits.

## Data, charges and permissions

This package contains a skill, an icon and the native remote MCP configuration. It has no install hooks or local executables and does not read local files. When you choose to generate, Podhoc receives the source URLs and episode settings. The service uses your account’s delegated permissions and enforces the credit cap server-side. Both production and test keys can spend real account credits. A timeout can be retried using the original idempotency key.

A successful generation starts private. Sharing or deleting an episode requires the owner’s separate direction and the matching grant. A denied or expired key is reported when connecting. Keep the key and signed audio links out of shared transcripts. Remove the plugin in Codex and revoke the key in Podhoc to end access. [Integration guide](https://podhoc.com/integrations/ai-agents/) · [Privacy](https://podhoc.com/privacy/) · [Support](https://podhoc.com/support/)

## Verification

Run `npm run test:podhoc` from the marketplace root for offline package, header and skill validation. The tests use a synthetic key. The plugin and skill are distributed under the included MIT license by Nexo Apex SL. The Podhoc logo identifies the service. [First-party source](https://github.com/nexoapex/podhoc-agents)
