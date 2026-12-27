# Creative Figma CLI checks

From the marketplace root with Node.js 22.19 or newer, install the locked test dependency and run the same suite as the marketplace.

```sh
npm --prefix plugins/creative-figma ci --ignore-scripts --no-audit --no-fund
npm --prefix plugins/creative-figma audit --audit-level=high
npm run validate:marketplace
npm run test:creative-figma
```

The install and audit contact the npm registry. The test command works offline. The plugin workflow runs it sequentially on Node.js 22.19.0, 24 and 26 on Ubuntu.

- The package checks compare the skill and license byte for byte with the versioned npm release. They verify the manifest, prompts, icon and file list.
- The integration checks launch the real pinned CLI in a temporary home. They verify the guide's recipe digest and distinguish in-place edits from additions and promotions.
- The security checks verify automatic verification and refusal of an uninitialized policy change. Applying a nonexistent operation in an empty home must return `operation-not-found` and leave the journal empty.

Each CLI case gets an isolated home and a minimal environment. No global CLI, Codex account, Figma account, GUI, live file, personal session or write grant is required. These checks do not exercise Figma Desktop, browser control or cloud synchronization.
