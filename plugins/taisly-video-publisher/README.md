# Taisly Video Publisher

Check one short video against the requirements of multiple social accounts, preview the exact post, then track delivery per destination. Taisly supports TikTok, Instagram Reels, YouTube Shorts, Facebook and X. You can inspect connected accounts without publishing anything.

## Install and connect

Use a Codex client that supports plugins and remote Streamable HTTP MCP with OAuth. Your workspace must allow Taisly. You need a Taisly account and a connected social account for each publishing destination. Account permissions, platform restrictions and plan limits apply.

From a checkout containing this plugin, run the following in the repository root. Skip the first command if this checkout is already configured.

```sh
codex plugin marketplace add .
codex plugin add taisly-video-publisher@community-plugins
```

In a new task, select **Cross-post a short video** or use the full skill name. Start with this read-only prompt.

> Use $taisly-video-publisher:cross-post-video to list my connected accounts. Do not publish or connect any accounts.

Approve Taisly OAuth in the client when prompted. If authorization is missing or expires, reconnect through the client. If no accounts are connected, link them in Taisly before preparing a post. Keep credentials out of chat. If you already use a Taisly integration, choose one connection for the task.

## Check before publishing

Choose one video you have permission to share with Taisly. Give the exact caption, intended accounts and timing. The client can send media to Taisly during validation, before you agree to publish.

| Video source | How to provide it |
| --- | --- |
| Chat attachment | Attach one video and identify it in your request. The client must support passing attachments to tools. |
| Upload | If the client cannot pass attachments, ask for a Taisly upload. Drop the video into the upload box or open the short-lived Taisly link and choose the file. Wait for the transfer to finish. Each upload works for one post. |
| Public link | Share a direct, publicly downloadable HTTPS video URL. Avoid signed links, private addresses and watch pages. |

Ask for a preview to check the account mapping, forwarding rules, platform settings and validation results. If uploads are unavailable, refresh the Taisly connection's tools or use a public link to a video you already share publicly. [Video input guide](https://docs.taisly.com/en/docs/agents/upload-video-with-mcp)

The skill asks for approval of the exact preview before creating a post. A post can become public immediately or later at the selected time. A history ID confirms acceptance. Check delivery separately for every account. After a timeout, inspect history before considering another attempt. If an account is missing, a rule conflicts or validation fails, resolve the issue and request a fresh preview.

## Permissions and data

- The package contains instructions, an icon and a remote server declaration. Codex manages installation and OAuth. The skill runs no shell commands, reads no workspace files and installs no dependencies. The client or browser transfers only the video you choose.
- Tool calls send the required account IDs, caption, settings, optional schedule, history queries and one video source to [Taisly MCP](https://app.taisly.com/mcp) over HTTPS. That source can be an attachment, the ID of a completed upload or a public URL that Taisly retrieves. Keep temporary upload links private.
- Taisly delivers approved posts to the selected networks. Existing repost rules can forward posts to other accounts. Account details, rule routes and delivery results can appear in chat.
- The shared server also advertises tools to start social account linking and create persistent repost rules. This skill excludes those operations. Instructions and explicit skill selection do not narrow server permissions. Review client permission prompts and decline unexpected actions.

[MCP guide](https://docs.taisly.com/docs/mcp) · [Privacy](https://taisly.com/privacy-policy) · [Terms](https://taisly.com/terms-and-conditions) · [MIT license](LICENSE)
