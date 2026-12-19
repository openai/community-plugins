# Verify Last Slide

Run `npm run test:last-slide-edit` at the repository root with Node 22.19 or newer. This is the same master suite used by the marketplace dispatcher and the single Last Slide workflow. No dependency install is needed. The workflow runs the package checks sequentially on Node 22.19, 24 and 26.

The default checks cover catalog registration, discoverable skills, assets, required workflow safeguards, exact tool permissions and the complete installable file list. These are contracts on the package. They cannot establish what a hosted account or model will do. The two integration gates are reported as skipped unless explicitly enabled.

## Optional integration gates

```sh
LAST_SLIDE_PUBLIC_CHECK=1 LAST_SLIDE_CODEX_BIN="$(command -v codex)" npm run test:last-slide-edit
```

- **Public discovery** sends anonymous HTTPS GET requests to the Last Slide endpoint and its OAuth metadata on `last-slide.com`. It expects HTTP 401 on the protected endpoint, the exact edit resource, the two deck scopes, same-origin OAuth endpoints and PKCE S256. It does not register a client or obtain a token.
- **Installed package** needs an absolute path to a trusted Codex executable with plugin support. On Windows use the native executable. It copies the two documented sparse paths into a temporary profile, installs the plugin, checks the enabled version and endpoint, uninstalls it and removes the temporary profile. No account or grant is needed. This checks local marketplace resolution. A GitHub install requires the change to be available on a remote branch.

## Manual account qualification

Use a disposable Last Slide account and the synthetic three-slide request in the [plugin guide](../../plugins/last-slide-edit/README.md). In a review checkout, register the local repository with `codex plugin marketplace add .` instead of fetching main. Never include consent callbacks, tokens or real deck contents in test evidence.

1. Before signing in, verify the assistant stops for authorization without opening a presentation.
2. Approve the edit preset in the browser. Run the connection-only prompt and verify no draft is created.
3. Create the sample draft once. Check its private Studio link, three slides, notes and the two real poll choices. Repeat the creation call with identical arguments and request ID. Expect the same deck.
4. Read slide two. Change it separately in Studio, then attempt an edit with the stale timestamp. Expect a conflict and no overwrite. Read the current revision before retrying. Check the other slides and poll remain intact.
5. Ask for a review only. Check the assistant reports any unavailable render and the draft revision stays unchanged.
6. Revoke the grant and confirm access stops. Remove the disposable draft and uninstall the plugin.

Hosted account checks are a separate gate. Neither an anonymous challenge nor successful plugin installation verifies an authenticated write.
