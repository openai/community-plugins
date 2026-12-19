# Rewarx Studio: AI Product Photography for Codex

Rewarx Studio connects Codex to an existing Rewarx account through a remote MCP server. Ecommerce sellers and creative teams can turn their own product images into studio product photography, lifestyle images, fashion model photos, mockups, background cutouts and listing assets.

- Official service: https://www.rewarx.com
- Connection guide: https://www.rewarx.com/lang/en/rewarx-mcp
- Remote MCP endpoint: `https://www.rewarx.com/mcp`
- Transport: Streamable HTTP. Authentication: OAuth 2.1 with a browser sign-in.
- This package is a client connection definition, not the Rewarx server source code.
- A GitHub marketplace entry is separate from approval in the public ChatGPT/Codex Plugins Directory.

## Install from this marketplace

Add the repository containing this package as a Codex plugin marketplace, then install `rewarx-studio` from its catalog. For the community contribution, installation from `main` is available only after that PR is merged:

```sh
codex plugin marketplace add openai/community-plugins --ref main --sparse .agents/plugins --sparse plugins/rewarx-studio
codex plugin add rewarx-studio@community-plugins
```

For immediate direct MCP access, without waiting for a marketplace review:

```sh
codex mcp add rewarx --url https://www.rewarx.com/mcp
codex mcp login rewarx
```

Choose either plugin installation or direct MCP setup to avoid registering the same server twice. OAuth opens the official Rewarx website. Use the account whose images and credits you intend to access. Credentials stay in your MCP client's credential storage; do not paste tokens into prompts or commit them. If newly added tools do not appear, refresh MCP connections or restart the client and return to your chat.

## First safe prompt

> Check my Rewarx account credits. Do not generate images or spend credits.

This should call `rewarx_get_account` and return the connected account and balance. The read-only check does not create a generation job.

## Product photography workflow

1. Supply a product image that you own or have permission to process, using a client-supported image input or a publicly accessible HTTPS URL.
2. Describe the subject, background, composition, lighting, aspect ratio and output resolution.
3. Use `rewarx_estimate_cost` for the selected action, count and resolution. Confirm the brief and credit usage before generation.
4. Call the relevant image tool with an `idempotency_key`. Reuse the same key when retrying the same request.
5. Retrieve the result, check product details and inspect the output before using it in a listing or campaign.

Example brief:

> Estimate one 2K, 1:1 white-background studio image of my product. Keep its shape, material and label accurate. Show the estimate and wait for my approval before generating.

No image, tool, package or marketplace entry guarantees product fidelity, intellectual-property clearance or compliance with a storefront's image rules.

## Available tools

| Task | MCP tool |
| --- | --- |
| Account profile and balance | `rewarx_get_account` |
| Cost estimate | `rewarx_estimate_cost` |
| Product photography | `rewarx_product_photography` |
| Product visuals with style references | `rewarx_product_visual_x` |
| Background removal | `rewarx_background_removal` |
| Model photography | `rewarx_model_photography` |
| Virtual try-on | `rewarx_ai_try_on` |
| Mockups | `rewarx_mockup` |
| Invisible mannequin | `rewarx_ghost_mannequin` |
| Multi-product composite | `rewarx_group_shot` |
| Ecommerce detail images | `rewarx_ecommerce_detail` |
| Advertising poster | `rewarx_ad_poster` |
| Reference style matching | `rewarx_lookalike` |
| Template photography | `rewarx_template_photography` |
| Image editing | `rewarx_image_edit` |
| Own job status and output | `rewarx_get_job` |
| Own recent jobs | `rewarx_list_jobs` |

The hosted server controls the live schemas and tool inventory. Tool availability can change independently of this package.

## Permissions, data and credit usage

**Read:** access the authenticated account's profile, credits, cost estimates and own generation jobs. **Write:** send image-generation requests, consume Rewarx credits and save outputs in the Rewarx Media Library. This package does not install dependencies, run a local server, execute shell hooks, scrape websites or publish content to ecommerce or social accounts.

User-supplied product images, image URLs, prompts, generation settings and OAuth credentials needed for authentication are sent to the official Rewarx HTTPS service by the MCP client. The service may use processing providers under its own terms. Output image URLs can use `cdn.rewarx.com`. Treat output URLs as shareable links unless the service documents stronger controls. Do not submit confidential images without checking Rewarx's current data-handling terms. This client-only package makes no claim about server-side retention or training practices.

The connected Rewarx account pays generation costs, not a GitHub account. Use the live estimator rather than relying on prices copied into documentation. No purchase, subscription upgrade or checkout flow is included in the package.

## Errors and safe retries

- **Not authenticated / 401:** complete the client's OAuth flow; do not expose tokens.
- **Insufficient credits:** report the limitation and stop. Do not purchase credits automatically.
- **Image URL returns 403:** request an accessible image or upload; do not bypass source access controls.
- **Timeout or uncertain result:** check your recent jobs before retrying. Use the original idempotency key for the same generation.
- **No image supplied:** ask for the input image instead of claiming to generate the user's product.
- **Incorrect image:** report what needs correction; a new variation can consume additional credits.

## Verification

The package includes dependency-free structural and security-boundary tests. Run `npm run test:rewarx-studio` at the marketplace root. These tests do not contact Rewarx and do not spend credits.

A manual Codex OAuth connection, account read and one 2K model-photography generation were successfully exercised on December 7, 2026. One image URL failed with HTTP 403 before a reachable source succeeded. This is a bounded manual service check, not a claim that all 17 tools or all client platforms have passed E2E testing. See `docs/verification.md` for scope and limitations.

## FAQ

### Can I use Rewarx Studio in Codex without a local server?
Yes. The connection targets the hosted HTTPS MCP endpoint. No Node or Python runtime is needed for the remote server itself.

### Does this install a ChatGPT directory app?
No. This repository distributes a Codex plugin connection package. Public ChatGPT/Codex directory listing requires a separate platform review.

### Do I need an OpenAI API billing plan to connect this remote MCP?
The direct Codex connection tested here used Rewarx OAuth and Rewarx credits. Publishing to OpenAI's public directory has separate developer-verification requirements.

### Can it make Amazon, Shopify or Etsy product images?
It can generate imagery for ecommerce workflows. You must check each result against the actual product and the destination's current requirements; no marketplace compliance is promised.

### Is this free image generation?
No. Generation uses the connected Rewarx account's credits. Check the live account and estimator before generating.

## 中文说明

Rewarx Studio 是面向电商商品图的远程 MCP 集成，可在 Codex 中连接自己的 Rewarx 账号，生成商品摄影、模特展示、背景抠图、样机和详情图。先查询账户与预估积分，再按用户批准的需求生成。图片需要人工检查商品细节。本仓库发布客户端连接配置，不包含服务端代码；GitHub 收录不等于 ChatGPT 官方目录审核通过。

## Support and license

For service and account questions, contact `studio@rewarx.com`. For packaging defects, open an issue in the repository containing this package; omit credentials and private customer images. Package files are licensed under Apache-2.0. Rewarx trademarks, hosted services, source images and generated outputs are not licensed by this package's code license.
