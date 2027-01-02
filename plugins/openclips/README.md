# OpenClips

Create brand-consistent video ads, images, voiceovers and reels from prompts, photos or product links through the hosted OpenClips MCP server.

## First use

Install this plugin in Codex. If you already configured OpenClips as a custom MCP server, keep only one connection so tools are not duplicated.

When prompted on first use, sign in to [OpenClips](https://openclips.ai) through your client's OAuth flow.

Start with a read-only prompt that spends zero Credits:

```text
List available OpenClips video models and get an exact upfront Credit quote for a 5-second vertical product clip.
```

Expect the current model list and an exact Credit quote with no render started.

## Paid renders and Credit confirmation

Paid video, image, audio and Marketing Studio renders spend Credits from your OpenClips account balance. A request that needs less than 500 Credits in total is treated as approved when you ask for it, so it runs without a separate question and the cost is reported with the result. From 500 Credits, the exact Credit quote is shown first and nothing runs until you approve it. To approve every spend yourself, say so in the chat, or ask for a Credit quote first. Failed renders refund automatically.

You can then run a full workflow such as:

```text
Check an exact upfront Credit quote in OpenClips before turning this product link into a short video ad.
```

## Permissions, data boundaries and troubleshooting

- **Remote endpoint:** `https://mcp.openclips.ai` (Streamable HTTP with OAuth 2.1).
- **Data sent off the machine:** Only the prompts, product links, media references and tool arguments you choose to pass in tool calls are sent to OpenClips, and results return to your client.
- **No local execution:** This plugin declares no local shell commands, hooks or local file writes, and embeds no API keys or secrets. Your client manages OAuth credentials. Never paste secrets or private credentials into chat.
- **Failure and timeout handling:** If authorization expires, reconnect through your client's OAuth prompt. If a render request times out, check your OpenClips Library before submitting the same render again.
- **Disconnecting:** Sign out of OpenClips in your client and uninstall the plugin from Codex.

[MCP Setup](https://openclips.ai/mcp) · [Skills](https://openclips.ai/skills) · [Pricing](https://openclips.ai/pricing) · [Privacy](https://openclips.ai/legal/privacy) · [Terms](https://openclips.ai/legal/terms) · [Source](https://github.com/openclips/skills)
