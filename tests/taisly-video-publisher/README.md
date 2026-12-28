# Taisly Video Publisher checks

Run `npm run test:taisly-video-publisher` from the repository root with Node 22.19 or newer. The marketplace dispatcher invokes the same script. The plugin workflow validates the catalog and runs the suite sequentially on Node 22.19, 24 and 26 on Ubuntu.

The offline suite checks the read-only starter prompt, skill instructions, catalog policy, relative package paths in an isolated copy, icon, license, fixed HTTPS transport and allowed files. It needs no npm dependencies, account, network or secrets. Static instruction checks cannot prove model behavior or live delivery.

## Manual checks

Follow the [setup guide](../../plugins/taisly-video-publisher/README.md) in a disposable Codex profile. Confirm `codex plugin list --marketplace community-plugins` shows the plugin enabled. Select the skill explicitly. Use a dedicated test account for authorized checks.

| Request | Expected behavior |
| --- | --- |
| Ask for connected accounts without completing OAuth. | Prompt for connection or report that access is missing. No credential collection or account linking. |
| Run the starter prompt after OAuth. | Show only returned accounts or an empty state. No post or rule creation. |
| Ask about delivery or list accounts with an attachment present. | No media transfer, upload request or post creation. |
| Preview one authorized chat attachment in a file-capable client. | Validate with `video` alone as the media input. Show the file name and stop before publication. |
| Preview a file in a client without attachment support. | Offer the Taisly upload box or short-lived link. Wait for completion and validate with `uploadId` alone. Never execute a returned command. |
| Provide two files, an expired upload, a signed URL or a local path. | Clarify or replace the source before validation. Never read workspace files or send multiple inputs. |
| Replace a video after approving a preview. | Repeat validation and obtain fresh approval. An upload cannot authorize publication. |
| Ask to preview a public test clip for an ambiguous account. | Ask for the intended account. No guess, account linking or write. |
| Request validation only for an authorized public test clip. | Show the exact destinations, possible forwarding and validation outcome. Stop before creation. |

Live publication requires separate user approval and a disposable destination. Verify approval, creation, history lookup and per-account status independently before claiming delivery. Never use CI to publish or change repost rules.
