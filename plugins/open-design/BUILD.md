# Verifying the packaged code

The plugin ships the Node server and the single-file MCP App so that the first
run needs no package installation or downloader. Inspect the original
[server](https://github.com/ltsg123/open-design/tree/33e987d1aa5634f546a4793d06ad18894ed70523/server)
and [editor](https://github.com/ltsg123/open-design/tree/33e987d1aa5634f546a4793d06ad18894ed70523/src)
at release 1.4.0. The release's
[marketplace snapshot](https://github.com/ltsg123/open-design/tree/352a1c2b86a7869e7f8076f0b3183b51b6c66397/plugins/design-canvas)
uses the name design-canvas. For Community Plugins, the package has a new
catalog identity, listing metadata, documentation and MCP configuration
with the release check disabled. The original skill, launchers, icon, bundled
code, license and notices are unchanged. See [SHA256SUMS](SHA256SUMS).

## Optional independent rebuild

Use a clean directory with Git, Bash, Node 24.14.0 and npm 11.9.0 (reference
build on macOS arm64). Review the source and lockfile before running build
scripts. This developer step downloads the public source and npm dependencies.
Run the following from the community repository root.

```sh
set -eu
receipts="$PWD/plugins/open-design/SHA256SUMS"
dest="$(mktemp -d)"
git clone https://github.com/ltsg123/open-design.git "$dest/source"
(
  cd "$dest/source"
  git checkout --detach 33e987d1aa5634f546a4793d06ad18894ed70523
  echo '3118d606d504a6b6738749b24a4f87f665949505f5d80c4f11043f8442850408  package-lock.json' | shasum -a 256 -c -
  npm ci --ignore-scripts --no-audit --no-fund
  npm run package:marketplace
  cd dist-release/marketplace/plugins/design-canvas
  shasum -a 256 -c "$receipts"
)
```

The local suite verifies packaged files against these receipts without
network access. It does not rebuild the external project or install Chrome.
For browser tests run `npm test` in the source checkout with Chrome or
Chromium installed. Keep the downloaded checkout only as long as needed.
