# File analysis service

This is the separate backend for the opt-in mode on [ScholarLens Pages](https://xinnylll.github.io/ScholarLens/#live). The static distribution uses the file protocol only. The article server and legacy review service have separate contexts, secrets and histories.

## Deployment

1. Create an isolated Sites Worker project at `.local/sol-upload-service` and use the platform helper to initialize its project manifest. The source of truth for the backend lives here. The ignored project is a deployment copy with its own Git repository. Never use the earlier review checkout.
2. From the repository root, run `node service/stage.mjs` with the locked npm dependencies installed. This projects the supported method descriptions, visual grammar metadata and versioned prompts into a single Worker module using the pinned esbuild. It copies the migration and build script into the separate repository. There is no runtime dependency download.
3. Use the Sites secrets manager to set `FILE_PROVIDER_KEY` to the authorized 168hours credential. Generate independent, high-entropy `FILE_ACCESS_CODE` and `FILE_SIGNING_KEY` values. A minimum of 18 and 32 random bytes respectively before encoding is recommended. All three are secrets. The access code is the only one visitors need. Send it separately to each trusted reviewer. Keep credentials out of source, build logs, program output, browser configuration and URLs.
4. Use the Sites workflow with `node build.mjs` and `node --check dist/server/index.js` from the staging checkout. The manifest binds `DB` and Sites applies the D1 migration during deployment. Run private verification with authorized service access. The service entry uses the exact Pages origin. Verify that the single exact origin in `pages/file-access.json` matches the final service URL.
5. Keep platform access restricted until explicitly authorized for external reviewers. Anonymous routing at the hosting layer is required for code-only access from another origin. It does not remove application authentication. Check a refused unauthenticated request before changing the Pages audience from `owner` to `reviewers`. Run `npm run pages:build` and `npm run pages:check`, then verify a complete interactive turn in a separate browser session. Changing the Pages audience alone never grants server access.

Revoke a disclosed code by replacing both the code and signing secret and redeploying. This makes existing sessions unusable. Restrict the site's audience to the owner or remove its provider secret and redeploy to stop new analyses. Provider-side suspension is independent of the application.

## Protocol

All requests use the exact Pages origin with credentials omitted, no cookies, no redirects and JSON bodies. The server rejects unknown resources and checks actual request byte lengths. The Cloudflare fetch adapter uses manual redirect handling and accepts only an HTTP 200 response from the configured upstream. The site never follows a redirect carrying credentials. No request can supply a provider host, model, message list, system prompt or JavaScript.

* `POST /session` accepts just a random access code. It issues a two-hour opaque session carried in an in-memory header. Repeated authentication failures are throttled within ten-minute windows.
* `POST /step` accepts a UUID, a step number, approved context and an optional measured report. The first step accepts only an allowlisted field profile and a question. A one-use HMAC in D1 authenticates the previous context at every later step. D1 conditional writes reserve the stage before contacting the provider. The browser holds the context. Step-specific reports contain counts, visual catalog keys and boolean checks. The server validates their shape and consistency. Browser measurements are not a cryptographic attestation.
* `POST /logout` invalidates the session and its pending turns. Cancelling a turn stops later requests. A provider call already issued may complete and incur charges.

A completed turn makes four model requests. There is **no cumulative spending, turn or request limit**. Each session can have one in-flight call, with up to four across the deployment. Each call has a 90-second deadline and a maximum of 1,600 output tokens. Upstream failures and refusals do not trigger silent retries. The service stores opaque login window identifiers, token digests, random turn IDs, pending proofs, stage and expiry metadata. Expired entries are cleared on a subsequent login. Provider and platform logging or retention are outside this application.

## Review

Run `npm run pages:build` and `npm run test:agents`. The automated service harness uses the migration against SQLite and a fake streaming provider. It never reads a real key. Use only public or synthetic fields for a separately authorized live check. Do not use a real teacher's data for verification.
