# GitHub Pages file reviewer

## Scope

Use the existing public xinnylll/ScholarLens repository. Publish from /docs of codex/scholarlens-p0. Leave main, the protected review site, its login, usage ledger and model credentials, earlier interactive exports, evidence and video intact. The public page needs no login, installation, backend, provider key or paid model calls.

## Interfaces

The local pipeline for articles is question → Planner → Analyst SQL → Visualization JS → preflight → Reviewer → history. The file pipeline is bytes → table selection → type inference → deterministic method plan → calculation with source memberships → technique card → verified interactive view → in-memory revisions. It must work on the web without sending a table, question or result to a server.

* Host only pinned runtime assets and browser code, using project-relative URLs. Prefer the original Python readers, planner and numerical routines inside a dedicated worker with a same-origin WebAssembly runtime. Verify npm SRI and package license, wheel hashes, notices and exact inputs. No dependency scripts or runtime package installation from another host.
* Keep file inputs separate from code. Limit compressed and expanded sizes, table dimensions and computation time. Use returned values only as data. Isolate pictures with a sandboxed frame, make row membership inspectable and keep file removal explicit. The file mode has no path to the article API.
* Give the landing page a file picker, drag and drop, an optional question and real examples. Support table choice, editable calculations and column types, reanalysis from selected records, inspection of used and excluded rows, history and interactive export. Show progress, privacy, supported limits, and meaningful recoverable errors.
* Reject unsupported or malformed inputs, expose inference limits and leave successful studies available on a refused upload. Clear temporary workspace state when the page is discarded.
* Deploy the tested artifact from /docs on the authorized branch. To undo, disable the new Pages site or restore the previous output on this branch. The original review site stays independent.

## Verification

Use the Pages project prefix on a local static server. Confirm fresh user file uploads, public samples, the same-name one-cell control, numerical and source parity with the local engine, multitable choice, interaction, individual and full erasure, offline exports, no requests carrying file data, accessible mobile layout and refusal paths. Run the required Python and browser suites and verify historical files. Check the production site using public or synthetic data only.
