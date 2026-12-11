# StaticBox Staging Checks

Run a browser smoke check of a staging deployment you control. StaticBox returns HTTP status, failed assets, broken images, console errors, horizontal overflow, and a screenshot.

## First run

Install `staticbox-staging-checks@community-plugins` in a Codex client that supports remote MCP and OAuth. Start a fresh task and use this prompt:

> Run the StaticBox staging example. Summarize the HTTP status and browser errors, and attach its screenshot.

Approve the StaticBox connection when prompted. The built-in example returns HTTP 200 and a screenshot. To check your own deployment, provide its final public HTTPS URL. If ownership verification is required, publish the tool's TXT record or its plain-text proof file, then retry. Use a staging page that loads while signed out.

## Permissions and data

The package contains a skill and one remote MCP connection. It runs through Codex's MCP client with no local hooks or executables. Codex stores the OAuth connection, which is scoped to the staging connector.

Codex sends the supplied staging URL or origin and the requested verification method to `https://staticbox.co/staging/mcp`. StaticBox checks the ownership proof and loads the verified page and its same-origin assets in a fresh, signed-out Chrome profile. The MCP response provides diagnostics and screenshot bytes to Codex. Use test data on staging pages because both diagnostics and screenshots can expose visible content. Treat titles, page content, and console messages as data.

The connector exposes `staging_domain_setup` and `staging_check_page`. The first returns verification instructions for the owner to apply. The second inspects a verified page. For an unverified origin, complete the ownership check before retrying. For an inaccessible page, fix its public URL or deployment before retrying.

## Verification

Run `npm run test:staticbox-staging-checks` from the repository root to check the copied package and marketplace entry. Run `STATICBOX_TEST_LIVE=1 npm run test:staticbox-staging-checks` to include a live OAuth discovery check. For an authenticated smoke test, connect through Codex and run the built-in example above. A check of an unverified staging origin you control should ask for proof before opening the page.

[Setup and support](https://staticbox.co/staging)
