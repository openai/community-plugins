import assert from "node:assert/strict";
import test from "node:test";
import { endpoint, scopes } from "../support/package.mjs";

// Public, credential-free checks are opt-in so normal CI needs no third-party service.
test("an anonymous call is denied and directed to the exact edit grant", {
  skip: process.env.LAST_SLIDE_PUBLIC_CHECK !== "1" && "Set LAST_SLIDE_PUBLIC_CHECK=1 for public HTTPS checks",
}, async () => {
  const get = (url) => fetch(url, { redirect: "error", signal: AbortSignal.timeout(15000) });
  const denied = await get(endpoint);
  assert.equal(denied.status, 401);
  const challenge = denied.headers.get("www-authenticate");
  const metadata = challenge?.match(/resource_metadata="([^"]+)"/)?.[1];
  assert.equal(metadata, "https://last-slide.com/.well-known/oauth-protected-resource?preset=edit");
  const response = await get(metadata);
  assert.equal(response.status, 200);
  const grant = await response.json();
  assert.equal(grant.resource, endpoint);
  assert.deepEqual(grant.scopes_supported.toSorted(), scopes);
  assert.deepEqual(grant.authorization_servers, ["https://last-slide.com"]);
  const discovery = await get("https://last-slide.com/.well-known/oauth-authorization-server");
  assert.equal(discovery.status, 200);
  const issuer = await discovery.json();
  assert.ok(issuer.code_challenge_methods_supported.includes("S256"));
  for (const field of ["authorization_endpoint", "token_endpoint", "registration_endpoint"]) {
    assert.equal(new URL(issuer[field]).origin, "https://last-slide.com");
  }
});
