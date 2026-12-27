# 微信桥 · Weixin Bridge for Codex

Continue a desktop Codex chat from personal WeChat. The package includes a connection skill and local MCP server configuration.

## 从这里开始

电脑需要 Node.js 22.13+、npm、npx 和支持插件的 Codex。已手动配置微信桥的用户请先选择一种方式，避免双开。启动时可能恢复已有微信授权。

在 Codex 插件中添加市场 `joinwell52-AI/weixin-bridge`，选择「微信桥 · Weixin Bridge」。也可以使用下方命令。新开对话，先问「解释连接步骤，先不要配对或发消息」。需要连接时说「连接微信」，选个人线路和账号，首次在电脑本地页面扫码确认。群聊须用独立的新对话。电脑保持开机、联网和唤醒。工作台等移动页面另需 HTTPS 转发服务。

## Install and check

Use a plugin-enabled Codex desktop or CLI, Node.js 22.13+ with npm and npx on PATH, and a trusted npm registry. Avoid duplicate manual registrations. For the author's marketplace:

```sh
codex plugin marketplace add joinwell52-AI/weixin-bridge
codex plugin add weixin-bridge@weixin-bridge-plugins
```

To review a community marketplace checkout instead, add its local root path and select weixin-bridge@community-plugins. Use a fresh OS profile for isolated evaluation. An existing authorized profile can reconnect at startup. In a new chat ask “Explain Weixin Bridge setup without calling any tools.” Expect instructions without a new pairing request.

To connect, request a personal route, choose your account and confirm on your phone via the local QR page. Send a harmless test question from your phone and verify the reply in the chosen chat. Keep the host awake and online with Codex running. Native desktop queue support depends on host and platform. Mobile web pages require a separate HTTPS relay.

## Execution, privacy and removal

- Runs `npx --yes --ignore-scripts --package=weixin-bridge-mcp@0.3.3 weixin-bridge-mcp` over stdio. First launch downloads the MIT package and dependencies from the configured registry into the npm cache. The direct version is pinned, transitive resolution may vary. No global install. Review [source](https://github.com/joinwell52-AI/weixin-bridge/tree/v0.3.3) before enabling.
- The server can start a background channel and a local pairing page. It reads and writes host registration, local settings, credentials, SQLite records and attachments under local app data or home (Weixin-Bridge*), or a configured WX_MCP_DATA_DIR. Protect these files and never share QR links, tokens or raw logs.
- Pair only accounts you control. Linked senders can request desktop actions under host permissions. Messages and selected files travel via Tencent iLink and media services. Chat content may reach your model provider. Optional pages send content through your chosen relay. Group members see shared files and messages. Check recipients and permissions before sharing.
- Missing npx or a blocked registry prevents startup. Check PATH, Node version and registry access, then reopen the chat. Check route status before retrying. Queue acceptance alone does not establish delivery.
- Disconnect routes and revoke pairing in bridge settings before uninstalling. Removal does not erase profiles or stop an independent service. See the [manual](https://github.com/joinwell52-AI/weixin-bridge/blob/main/docs/user-manual.en.md).

MIT. Icon from the author's Weixin Bridge project. Offline tests check package wiring without a live phone.
