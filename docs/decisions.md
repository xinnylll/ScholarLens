# Implementation decisions

The work stays on `codex/scholarlens-p0`. Every numbered step is a separate commit. Keep the original gallery, evidence and video files byte-for-byte. The public review site is outside this work.

| Step and question | Options | Decision and reason | Rollback |
| --- | --- | --- | --- |
| 0 · Spend on real model calls? | Mock only / paid calls if configured | **Mock only**. Both alternatives appeared in the request, so the conservative choice is to avoid charges. No access to the hosted environment is needed. | A maintainer can explicitly start the separate live command later. |
| 0 · Graph measurements | Custom routines / pinned graph library | NetworkX 3.5 with canonical ordered inputs and seed 42. Weight means tie strength for Louvain. Hops define betweenness, since using strength directly as distance would favor weak ties. Include isolates and report the seed, resolution, version and node population. | Revert this step's operator registration, integration and dependency pin together. Original recordings have no operator dependency. |
| 0 · Where does row provenance live? | Append source arrays into SQL cells / separate per-row references | A sidecar maps each output index to contributing SQL rows. Graph nodes also reference incident edges and explicitly record whole-graph dependency. A reused grouping becomes a separate tree. Original row order and the comparison fingerprint stay intact. | Read only the original SQL tables in old records. Remove optional lineage and hierarchy fields with the operator changes. |
| 0 · How to verify a design? | Accept the generated comment / check observable properties | Planner commits to alternatives and an observable contract. The verifier measures marks and encodings and observes declared calls and tree reads. These checks cannot establish algorithmic equivalence or subjective quality. | Keep v1 records on their original checks. Revert the v2 prompt and verifier together. |
| 0 · Where to write tests' generated files? | Replace recorded evidence / local scratch | Redirect captures and regenerated HTML to ignored `.local` directories to protect research evidence. | Remove those local outputs without changing the tracked evidence. |
| 1 · Parse renderers | Text pattern / locked TypeScript AST | Use the existing 5.9.3 JS parser in a short-lived process, fail closed on errors, and retain CSP, strict mode, message checks, OS timeouts and offline execution. Only a conservative subset of JS is accepted. | Revert the parser and validator together for trusted legacy replays. Disable new generation before removing checks. |
| 1 · Compare editions without site access | Hosted requests / local adapter snapshot | Local snapshot, six synthetic rows and four scripted responses. Rehydrate bundled libraries and use locked sql.js in a separate browser worker. Avoid administrative and model endpoints entirely. | Remove the isolated fixture and its test-only dependency. The live deployment is untouched. |
| 1 · Unix startup | POSIX shell / container | Use a small project-local venv launcher with the same build and tests as Windows. Keep the existing browser selection. Docker and additional adapters stay deferred. | Run the documented setup commands directly. |
| 2 · How to retrieve techniques without new calls? | Remote embeddings and parallel proposals / deterministic matching within the current Planner | Rank cards by compatible abstraction, measured or estimated size, task overlap and sparse term-vector cosine. The Planner compares alternatives in the existing call. Missing features and unknown sizes remain explicit. No external embedding model or parallel generations. | Restore v2 prompts and skip the retrieval input. Legacy records remain readable. |
| 2 · How to represent knowledge? | Arbitrary YAML / JSON-compatible YAML with Pydantic | Typed records prevent executable YAML tags and inconsistent dependency metadata. Validate the observed IR and keep proposals inside the run pending human review. New pins live in the project venv. | Remove an individual card file to withdraw a technique. Existing documents store a copy of their choice. |
| 2 · How to deliver libraries under CSP? | Remote imports / explicit offline install | Independently pin source SRI, review licenses and cap bytes. Build a single ESM bundle wrapped for inline classic-script use without external imports. Include notices and source URLs in optional bundles. The runtime checks each digest. Version changes require a review of both locks and digests. | Remove optional local bundles to exclude them from search. Reinstall an exact version from the registry to reopen dependent records. |
| 3 · Detect a wrong encoding | Trust DOM labels / inspect rendered channels | Compare every visible primary index with its result. Test numeric ranks, explicit scale inversions and palettes when declared. Recheck off-screen, keyboard and pointer behavior per viewport. Retain failing evidence before repair. | Disable a single advisory diagnostic or revert preflight and the v3 contract changes together. |
| 3 · Compare path layouts | Count SVG commands / screen-space sampling | Use 2 px samples, equal-width pixel unions and native-width unions. Count nonincident pairs once. Exclude 8 px at both ends for ambiguity. A baseline requires the exact table order, graph roles, viewport, coverage and settings. Over-budget geometry is unavailable, never zero. | Recompute measurements from the same source in a new report. Do not mutate the historical artifacts. |
| 3 · Policy for diagnostic warnings | Veto every warning / gate on core contracts | Block absent interaction, bad coverage or encodings, invalid geometry and misleading statistical practices. Label and topology tradeoffs remain explicit warnings for the Reviewer. Whole-view proxies do not justify human-performance claims. | Change only the critical set and rerun the paired fixtures. |
| 4 · How to exceed 3,000 rows? | Raise every SQL cap / pre-review fixed dataset projections | Keep the model's bounded SQL path and two immutable full-snapshot inputs with no extra SQL or row filters. Project up to 50,000 rows and 12 MB per table. Restrict large computations to supported undirected group operations. | Withdraw the dataset projection from the catalog. All ordinary queries keep their existing limit. |
| 4 · Surface interaction and scale | Per-row hidden elements / host grid index | Use original row IDs on point and segment handles, update camera transforms, and retain the existing selection semantics. Only compatible cards reach the Planner for complete populations. Keep fixture-specific layout code in tests. | Remove the optional WebGL dependencies to withdraw the card. Standard DOM marks remain available. |
| 4 · What is a frame? | Count every library callback / sample changed camera states | Sample at most once per browser animation frame and record intervals. Report the device and one short local trial. Treat host bindings and SVG geometry as different evidence. | Regenerate benchmark files under a new local path and compare raw intervals. |
| 5 · Two live options left in the request | Default to paid calls / keep a documented dry run | No provider contact. The study CLI strips credentials and the live flag only prints a checklist. Store each trial separately outside the gallery. | A separately authorized launcher can implement the limits in the checklist. |
| 5 · Cohort boundary and reliability | Exact count / retain ties | Include every author at the 40th position. Count works with insufficient known affiliations and missing author affiliations separately. Report the conditional uncertainty and preserve the exact graph for the final view. | Change the external study fixture, its reference calculation and the audit together, and rerun into a fresh directory. |
| 5 · Independent numeric checks | Trust result tables / rebuild from raw works | Check numerical output and visible text against fresh raw-data computations. Reuse pinned Louvain on a reconstructed graph, then independently calculate modularity. Verify ratios from observed geometry. | Revert the intent entry point and audit module together. Existing gallery audits stay separate. |
| 6 · Which measurements should be compared? | Measure on every UI change / compare saved values | Saved preflight measurements have known viewport sizes and settings. Show raw values, require exact data and metric compatibility for deltas, and keep missing values distinct from zeros. | Remove the comparison strip. Keep the original event log and the recorded checks. |
| 6 · Where should mock studies appear? | Add to normal history / temporary loopback preview | Use a separate temporary history, remove model credentials and label simulations. Keyboard tests wait for pane redraws before navigating history. | Stop the preview server. The normal history has no mock inserts. |
| 7 · Which figure to publish? | Overwrite the existing architecture files / add a separate edition | Keep the original diagram and publish the verified local workflow under `docs/figures/`. Exclude planned features. The two repair paths and linked replay have distinct labels. | Restore the previous README links. The old diagram files are unchanged and both original generators remain in Git. |
| 7 · Portable fonts | Browser variable font / static embedded subsets | The variable face yielded Type 3 PDF fonts. Freeze three weights with separately pinned optional tools, preserve attribution, rename the OFL derivatives and verify embedded TrueType. | Revert only the figure source and exporter. Neither optional package is imported by the application. |
| 8 · How to scope setup instructions? | Assume unrestricted downloads / explicitly separate setup and use | Document the permitted sources, exact locks, script-disabled installs and required offline library checks. Keep model calls separately authorized. | Revert the environment section and its cross-references without changing application code. |
| 8 · Local parity test environment | Keep an injected service-worker stub / use a clean offline browser context with explicit guards | A regression run made two extra simulated visual requests. The first failure had no repair reason in the log. The injected Playwright script also raised a reproducible SecurityError inside opaque iframes. Remove that injection, reject service-worker script requests, and fail on registration, page errors, repairs or extra calls. Keep SQL, geometry and response assertions. | Restore the old context option when it no longer reads service-worker state inside the sandbox. Do not change the saved Worker fixture. |
| 9 · How should we check slow WebGL devices? | Extrapolate the GPU run / measure a separate software backend | Reuse the same interaction off-line with explicit SwiftShader and verify the reported renderer. Wait for a stable camera before the post-timing pick. Keep the measurements separate. A software backend cannot stand in for every laptop. | Run the normal benchmark without the optional flag. The historical GPU measurement is unchanged. |
| 9 · How much of the report can be independently checked? | Check reported ratios alone / reconstruct geometry on demand | Reopen the three local frames in Chrome and implement a second measurement in Python. Use the same browser path API to ensure comparable samples. Also replay an edited selection from the interface. Keep intensive checks outside the application. | Omit the extended audit flags. No analysis data or runtime dependency changes. |
| 9 · Preserve numbers for a linked audit | Normalize types on read / store the original loopback response | Keep the exact response bytes. Converting 0.0 into 0 through a JavaScript round trip left numerical values intact but changed the ordered fingerprint. The new check requires both the fingerprint and independent row-level agreement. | Disable the optional linked replay test without changing history data or the original fingerprint scheme. |
| Files 0 · Which evidence determines the rehearsal conclusion? | Keep a fixed caption / derive each response from that run | Supply the scripted reviewer with actual interval endpoints, network totals and matched viewport diagnostics, then check the claims independently. Show an unavailable statistic for a constant outcome. | Keep the original archived studies. Revert the rehearsal and its independent assertions together without changing live prompts. |

## Review-time files · input boundary

**Question.** How should a reviewer bring a dataset without sharing an API key or changing the fixed article snapshot?

**Options.** Convert externally to the article schema, decode in the browser with an extra spreadsheet dependency, or use a bounded reader in a short-lived Python process.

**Decision and reason.** Use the Python reader and pin openpyxl, et-xmlfile, defusedxml and xlrd. Use an allowlist of environment variables, pass bytes on stdin, never resolve a submitted filename as a path, and return scalar values only. Preserve row addresses and original cells. Reject duplicate headers and mixed scales instead of choosing a value arbitrarily. Ask for a visible sheet when more than one is available. A timeout limits hangs. Process separation is not an OS sandbox.

**Rollback.** Disable the file entry point and remove the reader and its four pins. Article SQL, its cache and existing studies have no dependency on file values.

## Review-time files · local analysis

**Question.** How can unrelated datasets produce different results without a model call or a saved answer?

**Options.** Send sample records to a remote agent, require every field to be assigned first, or score compatible measurements using column types, observed cardinalities and optional intent words.

**Decision and reason.** Rank the methods declared in `engine/files/methods.yaml`. Compare measurements on the same record in stable column order, avoid ranking correlations by effect size, and state the scope of each statistic. Offer a type override and manual assignments. Preserve original source indices outside the exported tables. All counts, extrema, endpoint changes, correlations, binomial intervals and network findings depend on computed rows. Large results pool records explicitly. A graph uses an undirected projection with positive strengths, components, seeded Louvain and normalized minimum-hop betweenness. Statistical and graph operators use the existing registry.

**Rollback.** Remove the separate local planner, aggregation functions and method data together. The existing article planner and its SQL runner do not import their logic.

## Review-time files · rendering

**Question.** How can a local file use the same mark contract without trusting executable input or replaying a study?

**Options.** Generate a program from column strings, duplicate renderers per technique, or add data-only bindings to the existing cards.

**Decision and reason.** Retrieve compatible cards at the measured result size. A binding supplies abstract mark and scale parameters, and a single checked JavaScript implementation draws them. Pass labels as JSON values, always use text nodes, and never treat a cell as a URL or a selector. The frame keeps a separate source-key mapping. Align plotted centers and radii to a 1/4096 CSS-pixel grid so that browser bounding-box readback is consistent for coincident values. Leave the existing verifier strict. Coverage checks test bindings. Occlusion and overdraw remain separate quality warnings.

**Rollback.** Remove card-local bindings, the optional grammar parameter to the host and the local renderer. Existing recorded renderers do not use the parameter.

## Review-time files · history boundary

**Question.** How can a reviewer inspect original records, refresh the page and compare versions without writing their file into the article store?

**Options.** Save a full copy in SQLite, keep uploads in browser storage, or keep a temporary workspace behind a session cookie on the loopback server.

**Decision and reason.** Keep parsed values and derived studies in memory. Require the request token for uploads, profile changes, row pages and removal. Bind file reads to an HTTP-only same-site session cookie, verify that parent and selection come from the same file, and block all file requests from entering the model path. Reject attempts to save file studies to SQLite. Limit the process to eight uploads, 32 studies per file and a 128 MiB estimated data budget. The budget is accounting, not a bound on process RSS. Closing a tab alone does not reclaim server memory. Use Remove or shut down the server. A downloaded figure contains derived values and labels and survives removal.

**Rollback.** Remove file endpoints and the feature descriptor from the local server. The article application does not require a cookie for its existing endpoints.

## Review-time files · browser entry

**Question.** How can new reviewers reach the upload workflow without changing existing study links?

**Options.** Replace the existing home screen, add a separate application, or expose a header action with an optional direct entry URL.

**Decision and reason.** Keep the article workflow. Show file controls only when the backend declares file support. Use `/?upload=1` to open the local picker directly. Strip the flag after opening, preserve only an opaque study ID for refresh, and never put row or column values in a URL. Keep method, field types and row scope editable. Link both directions between rendered results and original records. The existing Worker has no file capability flag.

**Rollback.** Hide the feature flag. The local client continues to support the original data source and saved studies.

## Review-time files · independent runs and precision

**Question.** Should a failing, sequential batch settle the result of other review inputs? The first script expected lowercase UI text. After correcting for CSS capitalization it encountered a download timeout. The second adjustment verified three downloads, then stopped on the graph. The branch returned to the green UI revision `0226b84`. Temporary diagnostics remained outside the tracked files.

**Options.** Loosen the verifier, round away the underlying data, or separately declare the quantity the screen represents.

**Decision and reason.** Keep strict channel verification. A different lexical ordering of the same graph gave scores 0.029987373737373736 and 0.02998737373737374. No browser radius can express this difference at these sizes. Preserve the raw values and derive a four-decimal display field. Record both the field mapping and operator provenance. Report separate input outcomes and perform numerical checks on downloaded results independently.

**Rollback.** Revert the derived field, local binding and regression together. This restores rejection of the nearly tied graph. The original graph operator, article path and archived studies are unchanged.

## Review-time files · verification after the precision fix

**Question.** How do we distinguish analysis of the chosen bytes from a plausible caption in a demo?

**Options.** Check the DOM alone, recompute on the server using its own methods, or download results from separate browser sessions and recompute from the corresponding input.

**Decision and reason.** Isolate each dataset in a fresh loopback server, history and browser profile. Only an explicit follow-up shares the first profile. Record each failure separately and refuse to certify an incomplete run. Open each downloaded HTML offline and exercise keyboard selection. Recompute the downloaded JSON from original input files in a module with no engine imports. For the small graph, enumerate shortest paths for betweenness. Community reproducibility uses the same pinned NetworkX implementation on an independently reconstructed graph. Check negative controls by deliberately corrupting the result text and row references in memory.

**Rollback.** Remove the standalone dataset generator, receipts test and independent checker. The application does not depend on their output.

## Review-time files · offline examples

**Question.** How can a reviewer examine the exact checked figures without access to the running server?

**Options.** Export screenshots alone, build a separate static analysis application, or index the HTML downloads and attach their original inputs and numeric evidence.

**Decision and reason.** Use a separate offline index. Point each item at the downloaded figure, retain its row counts and warnings, and verify the three digests against the audit before copying. Keep public examples and synthetic controls distinct. The index contains no computation engine or uploads. It cannot answer new questions.

**Rollback.** Omit the index and share any individual self-contained HTML and the matching record. The upload application reads none of these files.

## Review-time files · running the upload workflow on another computer

**Question.** How does a reviewer open a file without signing in or installing a development environment?

**Options.** Change the remote Worker, publish a second in-browser analysis engine or ship the same loopback application and runtime.

**Decision and reason.** Distribute a Windows x64 package for this review. Keep the existing source setup for other platforms. Run the existing calculations and renderer checks on an unprivileged loopback port. Remove provider variables, use a private temporary history and isolate the interpreter search path. Bundle only selected application files, the sample data, checked libraries, notices and pinned local runtimes. An installed Chrome or Edge handles browser verification. Test the batch entry point and exercise actual uploads in the extracted package with a system-only PATH. This avoids transferring file contents to a hosting service or introducing a second analysis implementation.

**Rollback.** Omit the distribution and launcher and use the original local source setup with the same file API. There are no persistent database migrations and no changes to the hosted Worker.

## Windows loopback error receipt

**Question.** A regression run on Windows reported error 10053 during the invalid-header test. How can a client reliably read the refusal when it sends the payload in a separate write?

**Options.** Retry the client, wait for all unauthorized bytes, or complete the error response before a bounded discard.

**Decision and reason.** Send the original 400, 403 or 429 response, finish the write side of the connection, and allow a single read of up to 64 KiB for at most 200 ms when a small body has one unambiguous length. No refused payload enters an upload or parser. Check each status for repeated requests.

**Rollback.** Revert the early rejection helper and restore immediate connection close. Authorization checks and the request-size ceiling remain in place.

## Local browser verification deadline

**Question.** The first clean run passed both browsers. A later fresh extraction reached the 18-second process limit during the Edge check on a previously verified 34-node graph. The process limit includes Node startup, the browser session and shutdown. No measurement identifies which substep took longer.

**Options.** Reuse a profile, skip checks on timeouts or give the fixed program a separate bounded deadline.

**Decision and reason.** Keep clean profiles and every per-view rendering and interaction check. Give the fixed file renderer a 50-second overall process budget. File contents cannot set this value. Generated programs retain 18 seconds. A timeout rejects the study and offers a retry. The test client waits long enough to receive the actual server result.

**Rollback.** Restore the shared 18-second limit and remove the file-only flag. Numerical checks and all visual thresholds are unchanged.

## Review-time files · conflicting question cues

**Question.** Exploratory checks found that a Chinese monthly sum could select a comparison, the word 各 could outrank a request to count, and the group caption always reported the highest group even for a minimum question.

**Options.** Require manual controls for every query, use a remote interpreter or handle a small, inspectable vocabulary before ranking compatible operations.

**Decision and reason.** Recognize field names first, with the longest spelling taking precedence. Give explicit time grains and record counts priority over generic grouping. Keep the comparison direction in the study settings and compute tied extrema over actual values. For a single named measurement, allow an overall mean, sum or median alongside its distribution. Flag recognizable unsupported prompts and value filters with a visible summary qualification. Row selection remains the supported way of narrowing the scope. A heuristic vocabulary cannot detect every unsupported question. Manual choices stay available.

**Rollback.** Revert the intent options, measurement changes and highlight control together. Removing the additional question checks does not alter stored articles or the file parser.

## Review-time files · reproducible input comparison

**Question.** How can a reader check the effect of a single edit without trusting a screenshot or a rewritten explanation?

**Options.** Show a table of expected numbers, draw a second graphic for the report or embed the two original downloads.

**Decision and reason.** Keep the original figures. Verify each input, record and HTML hash and recalculate monthly sums with decimal arithmetic from the corresponding CSV. Require identical questions and settings, the same header and row count, one changed measure and opposite signed changes before packaging this control. A source table marks the edited cell. Independent figures retain their own scales. Exact totals are printed immediately above the figures.

**Rollback.** Create the index without `--with-pair` and omit `--examples` on the Windows archive. No production analysis depends on these fixtures.

## Checking upload limits

**Question.** The initial boundary probe saw the correct refusal in the UI, then failed because the generic success-only fixture treats every browser console error as unexpected. How can a refusal be verified without obscuring errors?

**Options.** Suppress errors globally, skip invalid inputs or write a dedicated failure-path test.

**Decision and reason.** Isolate the capacity check. Require the successful upload followed by exactly two 400 responses from the file endpoint and the corresponding UI message. Only allow matching Chromium resource messages from that endpoint during the deliberate overflow phase. Reject other failures. Ensure an excessive byte count never leaves the picker and verify the previous study and row mapping on reload.

**Rollback.** Remove the optional check. General success tests retain their existing zero-error assertions.

## Running file tests independently

**Question.** Five HTTP tests depended on earlier test modules preparing the article snapshot used by the common startup response. The isolated run opened an empty SQLite file. One browser screenshot also captured the moment when nested frames were repainting after a layout change.

**Options.** Document an ordering dependency, fake the shared startup data, or explicitly prepare the same snapshot as the application. Capture the comparison by elapsed time or verify what appeared.

**Decision and reason.** Make the HTTP module prepare the snapshot before it starts a server, as the other modules do. Keep the real startup response. Verify both visible comparison lines on the desktop capture after the frame layout has settled. The visible lines supplement the per-mark, source and interaction checks.

**Rollback.** Remove the extra test preparation and screenshot assertions. This only affects the test harness.

## Rollback of the optional full-page pixel assertion

**Question.** The first screenshot of both expanded frames sometimes contained zero line samples. A clean Windows installation passed its dependency checks, 32 file tests, 82 tests in discovery and all six question revisions, then encountered that capture failure. Could a bounded stabilization check make this reliable?

**Options.** Keep the single capture, require two consecutive visible captures in a deadline, or restore the earlier interaction test and disclose the limitation.

**Decision and reason.** Restore the comparison test from 7d98426. An initial consecutive-capture probe encountered a temporarily detached endpoint. A second probe treated that frame as empty. Chrome then passed six expand/collapse cycles and rejected a deliberately hidden figure. Edge passed four cycles. During the fifth expansion it returned alternating complete and empty captures with no two consecutive full pairs in three seconds. This supplemental test failed. The captures alone cannot distinguish a transient browser display issue from screenshot composition. We do not claim every frame is painted. The normal offline test still checks inputs, calculations, actual point interactions, keyboard selection and browser errors. Manual inspection and the per-control stills supplement those checks.

**Rollback.** The single-sample assertion can be inspected in cce731b. Do not reinstate it as a release requirement without isolating browser composition. The standalone server test preparation from that commit remains in place. Application code and distributed example HTML are unchanged.

## Public browser file explorer

**Question.** Reviewers need to open their own tables without installing a server. The existing protected Worker must keep its URL, usage ledger and model configuration.

**Options.** Change the hosted Worker, put a new HTTP service behind a static client, duplicate the measurements in JavaScript, or ship the shared Python readers and analysis routines in a pinned WebAssembly worker with a Pages frontend.

**Decision and reason.** Publish the file-only client from the authorized branch's `/docs` directory. Its first download is about 14 MiB. File processing runs in a dedicated worker. Inputs stay in tab memory, without deployment credentials, database writes or model usage. The local and public clients share calculation, binding, rendering and membership logic. Validate the technique catalog at build time to avoid shipping the article backend. Reject unknown package inputs, verify hashes and include license texts. The command-line script shipped inside the xlrd wheel is excluded from the module archive.

Use a two-stage prepare and publish protocol. The page passes structured data to sandboxed figures with fixed scripts. Hold a candidate until result coverage and a representative interaction at each of three viewports are verified. Newly attached frames can start at zero size, so request layout before navigation and wait for a nonzero viewport before rendering. History uses short source hashes to distinguish same-name uploads. The desktop application retains its own full diagnostic path.

**Rollback.** Unpublish only this repository's Pages site to withdraw the new link. Revert the public entry point and its source on `codex/scholarlens-p0` if needed. The original Worker, main, archived figures, evidence and video need no rollback.

## Reviewer entry and metered runs · December 2026

**Problem.** The browser file workspace used to be the front door. It explains little about the question-driven article workflow. Scripted tests alone cannot establish what a live provider will produce. The protected Worker is an independent deployment.

**Options.** Link only to the local server, retain the file-first home, or make a separately versioned, interactive recording the main entry. A static client cannot privately hold a server credential.

**Choice and reason.** Lead with the recorded article session. Keep the deterministic file workspace at `#files`, with local-only input processing. Only entering that workspace loads the Python worker. Export each accepted figure in a scripts-only sandbox, accompanied by its actual SQL, program, selected rows, final checks, attempt history and a separate numerical audit. Serve no mutable history or key. The application does not retrieve these outputs to answer new questions. The English guide is pinned to each study digest and fills its amounts from that audit. Reuse the local comparison component after checking both table contents and measurement settings. Keep the in-memory file engine mounted across route changes, and deactivate the inactive route’s dialogs to keep the other screen usable. Preserve previous exports byte for byte.

**Rollback.** Restore the prior Pages sources, tests and their matching generated assets together. The earlier entry is available at `c1bea65` on the project branch. The original gallery and Worker need no migration.

## Provider failures, usage and evidence

**Problem.** A catalog entry establishes discoverability. It cannot establish response availability, quality or a monetary charge. The gateway returned HTTP 500 during the study. A subprocess inherited an incomplete Git configuration after secret removal.

**Options.** Retry invisibly, change providers, or keep the selected model, reserve before each send and record failures. A fresh ledger per invocation would lose the study-wide count.

**Choice and reason.** Keep an append-only sequence of numbered reservations in the same study. A request finishes by updating its reservation with a narrow receipt. Streaming is opt-in. Exclude hidden reasoning, raw gateway responses, headers and raw provider request IDs from the archive. Reject incomplete streams and fail when usage is absent. Save the requested and returned identifiers separately. A missing charge is unknown. Obtain the Git revision in an allowlisted environment before creating the attempt. Count no POST for the early initialization failure. Report that gap separately.

**Scope.** Tests run without model access. The original live protocol defaults to 3 attempts per question and 30 requests across the study. After request 19 the owner authorized continuing beyond those defaults. Each further command explicitly permits one bounded attempt, with the original request, time and reported-token checks inside the application. This authorization does not alter public site quotas or allow automatic retries. Reported token counts arrive after each response, so an already-issued request can cross the token threshold. The output then fails acceptance.

**Rollback.** Omit the continuation flag and stream option to return to the default request policy. Retain all receipts, including unsuccessful attempts. To remove the study driver, retain the simulated entry and original article workflow.

## Shared contracts for generation and review

**Problem.** Real runs exposed a reserved-name conflict, unsupported array indexing and a request to duplicate a source uniqueness guarantee. An earlier renderer bound an interval line where the Planner had specified a circle.

**Options.** Relax the verifier, specialize the study, or improve the same constraints for every task and make failures actionable.

**Choice and reason.** Give the Planner the actual source names and one budgeted validation repair. Report multiple invalid index locations to the renderer. Pass the existing dictionary to the Reviewer, including primary keys and join caveats. Keep the AST, marks, coverage and query restrictions. Record the actual source revision and prompt digests per attempt so changes between attempts are visible.

**Rollback.** Restore the earlier general prompts, diagnostic text and review envelope in the corresponding source commits. The accepted studies are static and keep their original SHA-256 digests.

## Browser preflight on Unix

**Problem.** A filtered child environment dropped the directories used to locate a cached browser. Passing the entire process environment would also expose secrets.

**Options.** Forward the entire environment, force a system browser, or pass only the browser search paths.

**Choice and reason.** Add `HOME`, `XDG_CACHE_HOME` and `PLAYWRIGHT_BROWSERS_PATH` to the allowlist and test the environment actually passed to Node. Windows Chrome was exercised locally. Native Unix browser execution remains unverified.

**Rollback.** Revert the preflight environment change in `a1929fd` and configure a system browser explicitly.

## General layout feedback after the v3 study

**Problem.** The first view of a disconnected layout can devote most of the plot to outliers. A long key and hover-only names further impede identification. The v3 Planner also named two specific measurements together.

**Options.** Edit the recording, force a particular technique, or add screen-space evidence to the shared repair loop and issue new versioned prompts.

**Choice and reason.** Keep v3 immutable. Version 4 follows the third accepted v3 result. It derives every need from the question and operator catalog. The previous instruction pairing group membership and bridge scores and its related task example were removed after that recording. Executable provenance checks still enforce consistency for requested measures. For a free spatial layout, measure the dominant set in its rendered SVG. Suppress size penalties when positions are data-constrained or membership is uncertain. Require readable names only for a declared name field with at least two distinct candidates. A wrapped key and redundant category cues make single-colour identification unnecessary. Thresholds are engineering heuristics, with no user study.

**Rollback.** Restore the v3 prompt version, remove the new entries from repairFeedback and keep archived checks versioned. No stored geometry or program needs rewriting.

## Follow-up ledger and independent question

**Problem.** A rerender needs the original first selection and a new second result. The additional question must have no analytical context from the conversation.

**Options.** Re-run the entire session, mix historical and new calls, or authenticate the accepted first selection and open a distinct ledger.

**Choice and reason.** Copy the exact verified first result and its audit as parent context. Only turns 2 and 3 inherit anything. Start the citation-distribution question without a parent, using the same accounting directory. Commit the question and tie policy before sending it. Compare every contributing ID and total with a separate calculation. The same data corpus limits what can be claimed about generalization.

**Rollback.** Omit the offline fork and slot 4. The original three-turn driver and v3 files remain available.

## Repair context during the v4 study

**Problem.** The first two attempts both generated a counter loop rejected by the TypeScript check. Repeating a long previous program consumed the room needed by the last review. Reported totals crossed the application limit. Neither run was accepted.

**Options.** Increase the application limit, relax the parser, or keep the safety and accounting limits and trim redundant repair context.

**Choice and reason.** Clarify bounded array iteration for every task. Preserve a short rejected renderer whole. For a long renderer provide only the five lines around a parser location, each at most 300 characters, or request a rebuild with the same contract and diagnostics. The full table schema, objective and failure remain available. The Reviewer still gets the normal evidence. The two earlier attempts keep their original revision and prompt digests at `4786405`. The updated v4 Visualization prompt is separately identified by its SHA-256.

**Rollback.** Restore the Visualization prompt and repair payload from `4786405`. The older study, ledger and archived results require no edit.

## Read-only SQL feedback

**Problem.** The first independent run received three identical SQLite authorization errors. Its trace retained the error category and prompt hashes, so the rejected statement cannot be identified retrospectively. A local recursive query reproduced the same generic diagnostic.

**Options.** Broaden SQL access, retry without more information, or expose the existing capabilities and name the reason for a refusal.

**Choice and reason.** Give the Analyst the function allowlist and the non-recursive query contract before it writes SQL. Report a fixed reason for a denied recursive step, function, read or operation on repair. Keep the same callback decisions, time, row and memory limits. Do not export rejected statements or change the question.

**Rollback.** Remove the capability field and reattach the original authorizer directly. Accepted records have no dependency on future database settings.

## Expose the renderer contract before generation

**Problem.** One follow-up declared a call that the library proxy could not observe. The independent question needed corrections for a channel, `ownerDocument` and `open`. The latter run reached 46,278 reported tokens with its final response, 278 above the application limit.

**Options.** Keep correcting each violation, relax the limits, or share the existing constraints before generation.

**Choice and reason.** Keep the same parser and budget. Send the Planner the existing tag and channel sets and the shape of observable calls. Give Visualization the same identifier and element creation lists as the TypeScript parser, together with the mark click contract. Keep short parent programs whole on a revision. For longer ones pass the parent mark contract and algorithm description, avoiding a partial program that can omit interaction logic and bias the new layout. A separate control can use `pick`. A registered click already selects a row and stops propagation. The browser reports the measured box and plot dimensions once per failing size and collapses duplicate contract messages to fit the diagnostic limit. No technique or study answer is encoded. Preserve earlier versions by commit and prompt digest.

**Rollback.** Restore the two lists in `scripts/js-policy.mjs` from `0b50309` and restore that revision’s generation payloads. Existing programs and their selection handlers are unchanged.

## Keep the reviewed figure and localize its reader

**Problem.** The old shell opened in English around Chinese labels. The node caption also suggested a click that the host intercepts for selection. Small embedded panels could shrink labels below the visual check.

**Options.** Edit the archived code, replace it with a new client drawing, or give each immutable result a verified guide and allocate more plot space.

**Choice and reason.** Keep every exported program and question unchanged. Start the reader in Chinese with a switch to English, preserving the live frame, selected rows and URL fragment. Bind both sets of notes to the audited result digests. Tell readers which controls actually provide highlighting. Use the full phone width where needed. Compare the original and current figures with a separate, inspectable table of same-size Chrome measurements, including unfavorable changes. This comparison is separate from the in-session Q2 to Q3 comparison.

**Rollback.** Restore the previous Pages entry and browser assets, build inputs and reader tests from `1b71b35`. Preserve both archives and ledgers.

## A separate file service for the public workspace

**Problem.** Visitors need the owner's model without distributing the provider credential, collecting their raw files or changing the previous review deployment. Embedding a key in static assets, granting a general chat proxy, and moving file parsing and storage to a new server were considered.

**Choice and reason.** Keep the supported file readers, calculations, provenance and chart verifier in the tab. Use a separate Cloudflare Worker for the four narrowly defined file roles, with a server-side secret, explicit schema consent and no provider selection. The host authenticates the next step against the previous context with an ephemeral HMAC in D1. The user removed cumulative limits for this new service. Login backoff, expiring sessions, per-step replay prevention and a concurrency ceiling limit accidents. These are not spending limits. The old service is independent.

**Rollback.** Restrict the new service to its owner and remove its model credential. Revert the file workspace and its generated assets to `6fbc889` to remove the online option. The previous recordings and the other service do not need any migration.

## What the file Planner can see

**Problem.** In owner testing one feasible network question and one comparison with an explicit layout were declined. The early method projection omitted the scope of the operator and the compatible presentations.

**Options.** Add examples to a prompt, retry the same model call, or project the supported calculations and presentation choices from the catalog.

**Choice and reason.** Describe the calculation and possible output schemas in each method. Join these to the technique cards by schema. An exact local check of the measured result still determines the final choices. This allows the Planner to handle explicit presentation requests without selecting by filename, question or card ID. A refusal is visible to the visitor and triggers no extra request.

**Rollback.** Restore the prior service catalog, method metadata, policy and client together. Keep public exports read-only.

## Availability of the file service

**Problem.** A GitHub Pages deployment can display the upload workspace while the Worker is restricted to its owner. Inviting a visitor to enter an access code in that state would lead to a failed request.

**Options.** Delay the entire workspace, present an unusable sign-in screen, or separate local previews and verified replays from model service availability.

**Choice and reason.** Ship the workspace, show the real access state, and omit sign-in and model requests while the service remains private. The audience in `pages/file-access.json` controls display. The platform and server retain their own authorization. Loopback tests intercept the service transport. The public reader loads a saved run only at its own URL and verifies hashes before rendering or saving any of its three downloads. It shares no state with the analysis worker.

**Rollback.** The owner can restrict the service separately at any time. Set the release audience back to `owner` and rebuild the Pages assets to return to local preview. No recordings need to change.

## Current Project 1 release · December 2026

[Inventory and acceptance criteria](plan/project1-hardening.md) · [Real attempts](../runs/v5-20261219/) · [Measured results](evaluation.md)

| Problem | Options considered | Decision and reason | Rollback |
|---|---|---|---|
| Traceable role handoffs | Replace the client, continue untyped text, or extend the existing HTTP client | Keep requests. Use Pydantic function schemas and a fixed transcript per role. This preserves streaming support and makes arguments auditable. | Set `SL_TOOL_MODE=json` for an endpoint with JSON object support. |
| New fields depending on measured outputs | Compute in the chart, add a special-case statistic, or permit a second read-only SQL step | Allow optional enrichment over registered results. Verify the original rows, order and values. The [first network attempt](../runs/v5-20261219/q2-attempt-1/) shows why computed fields need an explicit order. | Omit enrichments. The original read-only query and operator path remains valid. |
| Isolating computation | Allow unrestricted Python, introduce a container runtime, or isolate trusted operators | Execute only the registered operators in a separate Python process. Keep existing dependency locks, time bounds, minimal environment and row lineage. Persist large tables by SHA-256. | Omit optional calculations and retain SQL-only runs. Disable affected capabilities if isolation fails. |
| Proving a layout-only change | Compare counts, ask the model to rebuild the rows, or retain the exact ordered tables | The [first revision](../runs/v5-20261219/q3-attempt-1/) confused inherited work with a new computation. Check parent fingerprints and available digests. Separate historical operators from actual executions. | Keep distinct results and decline linked comparison when identity cannot be established. |
| Necessary and optional repairs | Regenerate on every warning, ignore checks, or apply located edits only on real failures | Keep data, execution and safety checks blocking. Return readable results with optional advice. Apply bounded edits to a known source revision, up to three rounds total. | Retain the last accepted version. An invalid or oversized patch cannot overwrite it. |
| Recovery after the six-task comparison | Retry the same invalid plan, load extra libraries automatically, or send a precise correction to the owning role | Check optional planner fields before SQL. Return a size mismatch to the Planner with immutable row scope. Identify actual renderer line numbers and missing aliases after execution fails. Keep the original score and report later fixes separately. | Revert the two post-study corrections together with their tests. Use the historical commits for exact request reconstruction. |
| An endpoint incident during evaluation | Drop failures, replace failed requests, or record two full batches | Preserve the first denominator. Register one [full repeat](plan/paired-repeat.md), pause dispatch on transport failure and never replace a completed response. | Omit the optional experiment from a deployment. The engine never reads its results. |
| One bad metadata field | Retry the full plan, guess a mapping or ask for the named field | For a single malformed optional field, let the Planner replace that field and validate the rest unchanged. Never infer user intent from the error. | Revert `318dfda` and its field regression tests. The earlier whole-plan retry remains bounded. |
| Missing host dependency | Rewrite the drawing, load every library or ask the Planner about one known package | Require a registered, verified package and an unambiguous static alias use at the browser failure line. Only Planner approval adds a package. No downloads. Recheck the original code, preserve data and charge the shared budget. | Revert `5e16900` and use the existing renderer patch path. |
| Unclear data grain | Add an example answer, change the score, or document the import | Preserve the [clarification](../runs/paired-20261219-r3/solo/harness/attempt.json). After collection, describe distinct IDs, list entries and table keys in the shared data dictionary. Validate against actual imports. | Restore the dictionary from `5e16900` for exact historical requests. Keep all ledgers intact. |
| Reader, file tools and privacy | Put credentials in a browser, change the private service, or separate recorded, local and hosted work | Serve verified runs and the no-key file tool from Pages. Send new corpus questions through the local server only. Validate parent selection indices. Share the inspector and pane sizing across both interfaces. Keep the sealed frames mounted when switching languages. | Revert the reader source and matching static bundle as a unit. Original URLs and earlier result bytes remain available. |
| Visual hierarchy and compact controls | Hide every icon, retain duplicate labels, or reserve icons for compact actions | Use text for labeled actions, keep the lens and compact controls, and show source year counts when starting a study. The workbench mounts the isolated frame before attaching a program, so a collapsed pane cannot pass a zero-sized viewport to generated code. | Restore the workbench, Pages components and matching browser bundle together. No result, query, gallery or table migration is required. |
