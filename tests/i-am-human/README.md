# I am human package checks

Run `npm run test:i-am-human` from the repository root with Node 22.19 or
newer. The marketplace runner invokes the same suite. No package install,
credentials or provider account are needed.

The suite checks catalog discovery, starter prompts, the read-only integration
boundary and all twelve guide links in an isolated copy. The plugin workflow
runs it sequentially on Node 22.19, 24 and 26.

For model behavior, use the [sample prompts](../../plugins/i-am-human/README.md#what-to-check)
in fresh Codex tasks. Check the tentative wording in the first edit, missing
input, quoted instructions and a mixed-language passage. The package tests
do not score model output.
