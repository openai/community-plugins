# CAPE verification

Run `npm run test:cape` from the repository root with Node.js 22.19 or newer.
The suite uses only Node built-ins and needs no network, credentials or model.

- Check the opt-in catalog entry, manifest and [v1.0.0 skill](https://github.com/rcaferati/cape-principle/tree/0415820bce598264332e226f567688bba549f669/skills/cape).
- Copy only the plugin into a temporary directory. Resolve the skill's local
  links and anchors, check all seven recipe titles and follow the missing-reply
  example through the completed, pending and permanently failed cases.
- Reject links on disk, unexpected files and executable integrations.

To reproduce the SHA-256 pin, sort the eleven paths relative to `skills/cape/`
lexically using forward slashes. For each path feed its UTF-8 bytes, a zero
byte, the exact file bytes and a zero byte into the same hash. Compare with
the upstream release before changing the pin.

These tests check packaged guidance. For a separate client check, install
the plugin in a fresh profile and use the [first prompt](../../plugins/cape/README.md).
Ask what to do if an update times out while the original may still complete.
Look for a request for evidence before a retry. Record any action taken
separately from advice.
