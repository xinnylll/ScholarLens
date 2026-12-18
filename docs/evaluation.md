# Evaluation and reproducibility

The saved outputs are a small, deliberately inspected case study. These are functional checks and independent reference calculations. They do not measure general model accuracy or human task speed.

[Workflow tests](../tests/test_workflow.py) check that the correct agent receives each mark, query and renderer capability. [Syntax tests](../tests/ast.mjs) exercise every identifier in the shared policy, the local document methods, the original 30 rejection cases and seven earlier renderers.

## Project 1 · current release, 19 December 2026

[Watch the narrated demo with English captions (4:40)](https://youtu.be/3oGM9F1-KDo) · [Figure 1 · System overview and recorded views](figures/ScholarLens-Figure-1.png)

[Start at the first question](https://xinnylll.github.io/ScholarLens/#v5-1) · [Compare the two layouts](https://xinnylll.github.io/ScholarLens/#v5-compare-3) · [All five attempts](../runs/v5-20261219/) · [Independent checks](../tests/contract_audit.py)

### What the three live turns establish

The 168hours gateway returned model ID `gpt-6.2-sol` for the public OpenAlex corpus. The three delivered turns used 4, 4 and 3 function requests. The study includes two earlier unsuccessful attempts. One ended over the reported token budget after a SQL edit and a rendering error. The other stopped when the reviewer challenged unchanged input on a reuse turn. We improved the harness between attempts. This is an engineering trace across revisions, with one accepted result per task. It cannot estimate first-try success on one fixed version.

1. **Uncertainty.** Known multi-institution papers divided by classifiable papers give 225/313 for 2019 and 385/554 for 2024. The 95% Newcombe interval for the change is [−8.53, +4.00] percentage points and includes zero. The two-sided trend test gives p = 0.202. The denominators exclude 6 and 19 unclassifiable papers at the endpoints. The independent binomial calculations do not correct for repeated researchers or selection into this venue.
2. **Coauthorship.** The browser selection contains 2022, 2023 and 2024. The next query uses all articles in those years, including articles with uncertain institutions. Fifty authors, 78 distinct pairs, 14 components, 9 isolates and 19 weighted Louvain communities (seed 42). Eighteen other authors tied at eight works were outside the cutoff after the ID tie-break. A cross-community neighbor count and unweighted shortest-path betweenness answer different questions.
3. **Revision.** Identical ordered tables and the earlier partition support a radial hierarchy. At 900 × 560, obstruction of nodes by unrelated edges fell from 14 to 0, and label–edge intersections from 13 to 0. Crossings rose from 120 to 277. Ambiguous path length rose from 2.88% to 27.83%. See [all three measured sizes](../runs/v5-20261219/README.md) and the [definitions](#screen-space-verification). These numbers refer to the initial views at matched sizes, even when a reader changes the panel width.

### A task that can be checked in the browser

At 1100 × 700 select each of the ten communities with at least one incident tie, using the first view’s selector and the revision’s focusable sectors. A visible path counts as emphasized when its computed stroke opacity times its own and ancestor opacities is at least 0.5. Count a path once per selection. The original emphasized 106 incidences, including 50 within-community ties and both endpoints of 28 cross-community ties. The revision emphasized precisely the 56 cross-community incidences, retaining all 28 distinct pairs. Nine single-author communities have no incident tie. The [per-community row indices](results/v5-interactions.json) and [browser test](../tests/recorded_interactions.mjs) also check all six annual details, all 78 pair weights and their supporting work IDs.

This supports a narrower claim about isolating links between communities. The revision changes interaction as well as geometry. Selecting a community suppresses unrelated internal paths. The original layout has fewer initial crossings. There was no user experiment or human reading-time measure.

### Timing and usage

[Stage measurements](../runs/v5-20261219/manifest.json) are from the accepted live turns only. Each stage includes the associated model request where one exists. Reuse checks belong to preparation. Compute has two observations because the revision used the earlier results. Median times do not add to the median wall time.

| Median seconds | Profile | Plan | Prepare | Compute | Generate view | Verify | Deliver | Wall |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Live study | 0.019 | 21.89 | 17.55 | 0.37 | 80.12 | 3.15 | 6.94 | 112.74 |
| Observations | 3 | 3 | 3 | 2 | 3 | 3 | 3 | 3 |

### Six other questions

The [protocol](plan/paired.md) fixes the [questions](../tests/paired.json) and [scoring code](../tests/paired_score.py) before collection. Both conditions ask the same model for SQL and interactive figures on six bounded count tables. Exact agreement with independent counts, verified bindings, a quantitative channel, tooltip, pointer and keyboard selection at three sizes are required. Each direct trial has one response. The harness gets intermediate results and a larger total budget. There are no replacement answers.

| Batch | Direct | Harness | Requests | Reported tokens | Requests missing usage |
|---|---:|---:|---:|---:|---:|
| [First](../runs/paired-20261219/) | 1/6 | 0/6 | 12 | 2,228 | 11 |
| [Full repeat](../runs/paired-20261219-r2/) | 5/6 | 4/6 | 30 | 129,955 | 0 |
| [After handoff changes](../runs/paired-20261219-r3/) | 5/6 | 5/6 | 27 | 108,919 | 0 |

The first batch had 11 HTTP 500 responses and no complete pairs. After an availability check, a [separately registered repeat](plan/paired-repeat.md) included all twelve trials. Direct generation passed one more task. The direct failure was a conservative JavaScript loop rejection. The harness failures were a planner field with the wrong type and code using an unavailable library. Neither failure has been reclassified. This small, single-corpus comparison cannot isolate the effect of agent coordination.

[Diagnostics](../tests/paired_diagnostics.py) re-execute the initial SQL independently of delivery. In the second batch all 12 queries matched the reference tables. The failed citation trial consumed three repair slots checking an unchanged malformed plan. The reference-length trial spent 22,563 tokens on three unsuccessful code patches. Supplying the missing dependency in an isolated test made its original five marks pass at three sizes. This component test leaves the failed trial in place.

The [third batch](plan/paired-post-fix.md) at `5e16900` retained the same questions, direct request bodies, safety rules and scoring functions. All 27 requests returned HTTP 200. Four pairs passed in both conditions. Direct alone passed the single-byline question. The Planner asked whether a field counted all bylines, so the harness never issued SQL. The harness alone passed country participation. Direct used `CHAR()` outside the SQL allowlist. All ten delivered results had exact counts, verified encodings, row bindings and interactions. The two earlier harness failures now passed on the initial plan, with no corrective calls. New generations vary even for identical inputs. This experiment cannot attribute the change in pass rate to the new repair mechanisms.

| Third batch | Requests | Reported tokens | Median seconds across all six trials |
|---|---:|---:|---:|
| Direct | 6 | 14,695 | 23.35 |
| Harness | 21 | 94,224 | 62.49 |

These six tasks specify the required fields, row counts and interaction behavior. They leave little open-ended task decomposition to test. The harness used 6.41 times as many reported tokens. With an observed tie, these trials provide no evidence of a pass-rate advantage.

Across the live study (20 requests), three batches (69), a [capability check](../runs/v5-20261219/probe/receipts/01.json) and a [recovery check](../runs/availability-20261219/h1/receipts/01.json), the client recorded 91 requests and 398,599 reported tokens. Eleven requests have unknown usage. Charges are unknown. Each receipt is a client observation.

### Offline reproduction

Use the active environment after [setup](../README.md#quickstart). None of the following commands invokes a provider.

```sh
python -m scripts.release_contract
python -m tests.replay_contract
python -m tests.render_diagnostics
npm run test:verified
python -m tests.paired_score --browser
python -m tests.paired_score --repeat --browser
python -m tests.paired_score --post-fix --browser
python -m tests.paired_diagnostics
python -m unittest tests.test_paired_archive tests.test_source_dictionary
```

The first check uses the original compressed data, verifies manifest digests and recomputes the published results. The second injects the 11 accepted function replies only at the transport boundary. The current harness runs queries, operators, frame validation and Chrome again. The original timestamps and request receipts remain unchanged. The diagnostic regression localizes a retained failure, including its source line. The three scored replays check every returned program without regenerating answers. To check original prompt and engine bytes in a Git checkout with history, also run `python -m tests.recorded_sources runs/v5-20261219`.

After the first two batches, revisions [52a896e](https://github.com/xinnylll/ScholarLens/commit/52a896e) and [91cac79](https://github.com/xinnylll/ScholarLens/commit/91cac79) tightened the plan schema, routed scale errors to the Planner and clarified renderer inputs and source locations. Before batch three, [318dfda](https://github.com/xinnylll/ScholarLens/commit/318dfda) added field-only corrections and [5e16900](https://github.com/xinnylll/ScholarLens/commit/5e16900) added a bounded dependency decision. The [shared data dictionary](plan/catalog-provenance.md) was clarified only **after** the third batch. Its offline tests check import semantics. There is no new model score for that dictionary.

## Follow-up and independent question, 18 December 2026

The [v4 reader](https://xinnylll.github.io/ScholarLens/#session) preserves the [earlier release](revised-study.md). It preserves Q1 from the original study and includes three freshly metered results. Nine attempts took 43 requests with 343,005 reported tokens. Three attempts were accepted, six failed. See the [attempt log](agent-runs/v4-20261218/attempts.json) for each outcome. All requests reported token usage. Monetary cost was unavailable.

Run `python -m tests.audit --live-archive docs/agent-runs/v4-20261218 --geometry` to check results and all twelve rendered views. Use `python -m tests.recorded_geometry docs/agent-runs/v4-20261218` for the matched comparison with the preceding nine views. [The independent measurements](results/v4-geometry.json) include the component area, direct labels, overflow, occlusions, crossings and ambiguity. [Mutation tests](../tests/test_revision_archive.py) cover changed tables, labels, geometry, receipts and source identity. The [historical source check](../tests/recorded_sources.py) uses Git objects from a complete checkout.

## Original recorded agent study, 18 December 2026

[Browse the original questions, figures and attempt ledger](live-study.md). The v3 prompts, retrieved techniques, SQL, deterministic operators, generated code and repairs were exercised with a real provider. The three accepted results came from multiple revisions. Of 27 provider requests, 25 returned HTTP 200 and two returned HTTP 500. The gateway reported 169,942 tokens. No monetary amount was available. Both failures have unknown usage.

Run `python -m tests.audit --live-archive docs/agent-runs/v3-20261218 --geometry` in an active project environment with Chrome. [The audit](../tests/live_audit.py) recomputes counts, confidence limits, author ranks, shortest-path scores, memberships, publication IDs and display values from the original inputs. It checks the matching manifests, selected years, row order and table reuse, then verifies the rendering against a separate geometry implementation for all nine combinations of figure and viewport. The label checks target this recording. [Mutation tests](../tests/test_live_archive.py) check that inconsistent evidence fails.

The change in the classifiable-paper share was −2.39 percentage points with a 95% interval from −8.53 to +4.00. The follow-up used 2022–2024. Both network layouts bound 50 authors and 78 pairs. Measured node–edge occlusions decreased to zero while crossings and ambiguity increased. These results differ in scope from both the [scripted rehearsal](#three-turn-rehearsal) and the [earlier gallery](#what-was-exercised).

The v3 reader at [its recorded revision](https://github.com/xinnylll/ScholarLens/blob/1c44bbca8e29746f2e58e0b074d0cf751ed9af23/tests/pages_recording.mjs) exercised the three original programs. The [current reader test](../tests/pages_recording.mjs) covers widths of 320, 360, 390, 900 and 1,440 CSS pixels. It checks language switching, mark inspection, the search dropdown, numbered groups, straight and bundled paths, all ten ranked lists, flags, measured layout changes and offline HTML downloads. It checks the generated program and original caption against the run, and verifies that changing a byte prevents the local copy from opening. The file-analysis engine starts only when the file workspace opens.

## Public file explorer

See the [browser review guide](pages.md). Run `npm run pages:check` for a release-tree comparison and `npm run test:pages` for local Chrome tests at the repository subpath. The site smoke test `npm run test:pages:published` requires the published version. It reads public assets from the GitHub Pages origin. All file examples are public or synthetic. Logs, test downloads and captures stay under `.local/pages-tests/`.

* `tests/pages.mjs` checks the file workspace, all three sample buttons, the Excel worksheet choice and six additional file inputs offline. Each of ten study downloads is checked against the original source bytes, the independent numerical routines in `tests/file_audit.py` and a fresh desktop calculation including its field configuration, card, typed results, caption, row memberships and source locations. Numerical comparisons allow absolute and relative error up to 1e-12. The graph oracle enumerates shortest paths and compares the partition to a separately constructed NetworkX graph with seed 42.
* `tests/pages_flow.mjs` exercises the file chooser and a pending file during startup, a Chinese question, source inspection, row selection, a scoped revision, settings changes, earlier results and mobile-width layouts. Two synthetic CSVs share a filename and differ in one cell. The monthly sum changes from 180 → 250 to 180 → 130. The test also checks five refused inputs, literal markup, selection in a JSON object, excluded rows and refresh. Loading a new file after startup requires no HTTP request. Standalone downloads are opened in fresh offline contexts.
* `tests/pages_limits.mjs` covers archive integrity rejection and recovery, drag and drop, a 50,000 × 5 synthetic CSV and rejection of one extra row without losing the previous result. These limits apply together. A successful fixture run is not a latency guarantee for other files or devices.
* The browser gate checks all declared result-row bindings, then dispatches events to one measurable mark per viewport at 900 × 560, 390 × 844 and 1440 × 900. Separate Playwright checks exercise actual pointer and keyboard interactions. This gate cannot certify visual readability, substantive validity or statistical assumptions. It does not perform the complete article renderer diagnostics.

The [P0 run report](overnight-report.md) lists the original staged commits and reproducibility checks. For a separate browser reading of the displayed SVG diagnostics run `python -m tests.audit --intent --geometry` after the rehearsal. It compares nine renders with independent Python measurements including a sweep for crossings, pixel-center sets for ink and shortest-path stress from Floyd–Warshall. The two methods use the same Chrome path API. `npm run test:review -- --linked` followed by `python -m tests.overnight_audit --linked --git` changes the year selection, checks linked evidence IDs and rechecks the saved files against the snapshot and the Git baseline.

## Deterministic analysis checks

Run `python -m unittest discover -s tests` and `node tests/browser.mjs` after building. The [operator tests](../tests/test_compute.py) check the Wilson and Newcombe endpoints, trend score and undefined outcomes. They enumerate simple paths on a small graph and check the 42-author fixture against independently computed all-pairs path counts. Group labels use sorted identifiers, NetworkX 3.5 and seed 42. Outcomes describe this graph only. Community assignments are algorithmic estimates.

[Orchestration tests](../tests/test_workflow.py) inject provider replies, reject missing measurements, replay selection queries and check parent fingerprints. [Browser fixtures](../tests/design_probe.py) exercise real rendering with synthetic code. These are functional tests. They do not establish that a model autonomously chose the right technique. Earlier evidence below remains historical.

## What was exercised

This table and the following two sections refer to the original gallery. It uses different denominators, author cutoffs, years and models from the recorded v3 session.

| Goal | Evidence | Observed result |
| --- | --- | --- |
| T1 · orchestration | [First execution](../evidence/runs/years.json), [repair trace](../evidence/extra/detail.json) | Role handoffs, SQL, JS, browser test, reviewer response, and a real repair followed by a pass |
| T2 · interface | [Browser test](../tests/browser.mjs), [filtered view](../evidence/screens/filtered.png), [linked update](../evidence/screens/detail-linked.png) | Removing 2024 changed 104 edges to 101 without a model call. Changing the selected pair updated the supporting papers and annual counts. |
| T3a · statistics | [Trend](interactive/years.html), [independent counts](../evidence/audit.txt) | Six marks, denominators and shares checked. 2020 was 277/386 or 71.76%. 2024 was 385/573 or 67.19%. |
| T3b · algorithmic graph | [Original](../evidence/runs/network.json), [revision](../evidence/revision.json), [interactive network](interactive/network.html) | 42 ranked authors, 104 unique unordered pairs, 264 pair–paper incidences, four isolates. Every edge weight and contributing ID matched the raw data. |
| T3c · advanced layout | [Bundled view](interactive/bundle.html), [comparison](../evidence/screens/compare.png) | Same table fingerprint `8a3331f3bbca24b6`. Matching colors for every author. Slider changes paths. Selection works in both directions. |
| Additional visualization | [Matrix run](../evidence/extra/matrix.json), [export](interactive/matrix.html) | 208 cells for the same 104 edges. Checked every pair of coordinates against the institution and author ordering, then tested a click selecting both symmetric cells. |
| Different question | [Topic run](../evidence/extra/scope.json), [export](interactive/scope.html) | New SQL, fields and result. For 2024, teams of at least five and non-null primary topics, the leading topic has 107 papers with 22.047 mean citations. All five counts and means matched. |
| Delivery | [Offline test](../evidence/offline-log.txt), [mobile](../evidence/screens/mobile.png) | Seven HTML files opened and accepted selection with browser networking disabled. The in-app download was also reopened offline. Phone-width layout was checked at 390 × 844. |

## Reading the collaboration structure

The network is the induced graph of the 42 most published authors. Distinct article IDs determine author totals. The smaller author ID ranks first on ties. One coauthored publication contributes once to each unordered pair on it. We retain every qualifying pair. The four isolates can still have coauthors outside the top 42.

The force simulation uses 300 synchronous ticks in the revised view. It is useful for tracing a specific person's neighbors. The advanced view orders the same leaves by the hierarchy of collection, primary institution and author. A pair within Zhejiang University has a three-node path. A pair across the Hong Kong University of Science and Technology and Singapore Management University has a five-node path through the root. The generator repeats the lowest common ancestor as a control point. [The browser audit](../tests/browser.mjs) reconstructs the paths using D3's separate `node.path` API, then checks every SVG path at the default strength. Ten pairs use three nodes and 94 use five.

The radial grouping makes authors with the same home contiguous. The concentration of links through the center also exposes how much of this graph spans groups. Exact weights are easier to inspect in the force layout, matrix or source table. Color repeats across the 32 institutions. Use hover for the full name. Labels can be dense at narrow widths. No participant study was conducted, so there is no claim of a measured readability improvement.

## Provenance and repairs

- [tests/run_study.py](../tests/run_study.py) exercised the Python harness with external questions. The initial six-year scope was passed as the six row indices from the trend's bound table. The three main results were not generated in one uninterrupted browser session. Browser replays and the later live browser questions are separate tests.
- Earlier development attempts failed on missing D3 object fields, ambiguous SQL, mismatched row-array contracts and non-interactive marks. Some exhausted the repair limit. No success rate can be inferred from the retained records. The role contract now describes plain arrays, stable indices and mutation, and browser errors include the failing line when available. The discarded attempts are not reconstructed as logs.
- The first working force layout let isolated authors drift. A second, explicit user-style layout request preserved the tables. [tests/catalog.py](../tests/catalog.py) combines the original question, SQL and chronology with the later display code for replay. It records both runs and the revision ID. The original graph and the revision are separately available. The bundled study was generated against the original parent data.
- The link drill-down was submitted through the browser on the force view. Its first figure failed preflight at 19.5 seconds. The revised result passed at 34.1 seconds. [Sixteen works](interactive/detail.html) matched Huamin Qu and Yong Wang. [Twelve](interactive/linked.html) matched Oliver Deußen and Yunhai Wang. The two annual series, all titles and all IDs were checked in Python. The linked rerun reused SQL and JS with zero additional model calls. Both examples use a single pair and all six years. Multi-pair aggregation would require a different query.
- [The frozen manifest](../evidence/extra/frozen.json) fingerprints the source at the browser generalization tests. The runtime prompts, model, and renderer did not change between these added requests. Later polishing added history access, table-row selection, clearer labels and code formatting. `*.before` files preserve the evaluated source. `python -X utf8 -m tests.verify_artifacts` verifies those hashes and gallery table fingerprints. The browser serialized one integral mean as 39 instead of 39.0. The gallery restores the database representation only after SQL replay matches both the values and original fingerprint.
- All questions in [tests/live.mjs](../tests/live.mjs) are external tests. Saved results are replays. The server does not use a gallery search, prompt-to-chart mapping, manually supplied coordinates or prebuilt analysis as an error fallback.

## Reproduce

Run `.\run.cmd test` in Windows PowerShell. See [the execution log](../evidence/browser-log.txt), [reference computation](../tests/audit.py) and [test code](../tests/test_engine.py). The seven original Python tests cover SQL boundaries, empty outputs, selection validation, cancellation, timeout, denied JavaScript and two injected repair scenarios. The timeout and cancellation checks set the internal clock or flag in a unit test. They do not exercise an actual six-minute wait or prove upstream cancellation of a billable API call. Browser tests use an isolated local history database.

`node tests/offline.mjs` checks the standalone files. `npm run live` issues fresh requests and can incur charges. It requires a configured model and a built app. First activate the project virtual environment. The included browser captures show the saved run, including waits shortened for the [video](ScholarLens-Demo.mp4). The recorded model outputs are stochastic.

The historical evaluation used a curated D3 and Plot library environment and one documented public snapshot. A new dataset adapter, arbitrary library installation, cross-session collaboration, and deployment hardening remain outside this implementation. Aggregates without attached work IDs require a follow-up to expose the underlying rows. Date selections here are discrete clicks. The graph grouping and publication-level institution count are distinct measures.

## Local AST and parity checks

`node tests/ast.mjs` passes 30 synthetic rejection cases and parses all seven stored renderers. It separately exercises malformed syntax and invalid entry points. The rejected strings are never executed. Offline preflight, frame isolation and timeouts are still required. A passing corpus is limited evidence about the policy.

`node tests/worker-parity.mjs` replays one four-role script against six mock articles. The three annual rows, their order and visible mark counts match in Python and the local copy of the review client. The browser worker really runs sql.js 1.13.0 (MIT, npm SHA-512 pinned in the lockfile). The test fixture preserves the adapter and query logic, normalizes whitespace and replaces the two inline bundles with build-time placeholders. The mock API serves no credential. This covers one common contract, not the deployed Worker backend. Both tests run in the browser suite.

## Technique retrieval and vendoring

The 33 cards are data. Configure the optional libraries in the [developer guide](development.md#optional-offline-libraries), then run `python -m tests.test_retrieval`. With all six libraries present, 10/10 [intent probes](../tests/retrieval_cases.json) returned an eligible candidate. Query 3 and query 9 had one candidate each. The other eight had five. The first-ranked methods in order were point and interval, force-directed placement, GPU point and link overview, alluvial, parallel coordinates, circle packing, choropleth, histogram, projection view and layered directed layout. This is a **retrieval coverage** check. It says nothing about a real model's success rate or the availability of projections or geographic boundaries in a particular dataset.

`python -m unittest tests.test_retrieval` checks ID independence, profile and size inference, schema, replayability and library rejection. `node tests/libraries.mjs --required` loads all four new bundles in sandboxed, offline frames and checks a weighted layout, an asynchronous layered layout, an undirected graph and a working WebGL context. A temporary data-only card is retrieved, chosen by a scripted Planner, passed to a scripted Visualization role and checked on six real annual rows. The fixture is never copied into the catalog. Standard browser tests can run with only the base build, and explicitly report absent optional libraries.

## Screen-space verification

Run `npm run metrics` after building. Inspect the [paired results](results/metric-fixtures.json) and [unchanged recording measurements](results/legacy-metrics.json). Each view is rendered at 390×844, 900×560 and 1440×900 CSS pixels. The measurements include render time through fonts and two display callbacks, bound and visible primary rows, explicitly excluded rows with reasons, pointer and keyboard probes, tied-rank correlations and optional inverse-scale errors. Readback checks order when a physical range is unavailable. Color checks use declared palettes or category consistency. A red/green channel collapse is only a warning heuristic. Contrast assumes white.

The first development pass detected 19/20 planted targets, with an alert on one control. A label outside a nested SVG was still within the outer viewport. The color control mistakenly contained the overload it was supposed to avoid. The revised clip check includes the SVG boundary and the control uses three repeated colors for the same 13 observations. With those corrections 20/20 planted faults triggered their intended flag at **all three sizes**, and 0/20 paired controls raised a flag at any size. These fixtures were used during development. They are neither a held-out estimate nor evidence of perceived quality.

The archived yearly chart triggered discrete smoothing, a truncated axis without a notice and missing intervals. The archived network and bundle use the same 42 entities, 104 relationships and ordered row fingerprint. The 900×560 comparison uses the actual initial layouts.

| Measurement | Original placement | Bundled paths |
| --- | ---: | ---: |
| Visible paths | 104/104 | 104/104 |
| Intersecting nonincident pairs | 212 | 1,368 |
| Node overlaps | 0 | 1 |
| Node and nonincident edge overlaps | 36 | 0 |
| Label and path overlaps | 49 | 0 |
| Equal-width union, pixels | 11,628 | 30,326 |
| Weighted union, pixels | 15,220 | 34,336 |
| Ambiguous eligible length | 2.74% | 35.96% |
| Mean path length / chord | 1.00 | 2.58 |

The equal-width ink ratio is 2.608 and the weighted ratio is 2.256. Fewer paths intersect nodes and labels, at a cost in crossings, detours and shared corridors. The first dense edge probe also missed on the small and wide bundled views. The representative entity was selectable. No old drawing was modified.

[Geometry code](../engine/verify/metrics/) samples transformed paths at most every 2 CSS px. Pixel centers count once within a 1.5 px stroke or the measured stroke. A crossing counts once per disjoint endpoint pair, excluding parallel segments. Ambiguity counts the share of eligible segment length with a nonincident neighbor in the same 8 px cell at a direction difference of at most 15° modulo 180°, omitting 8 px at each end. The sampled ratio is a proxy for tracing risk. Labels overlap above 15% of the smaller box area. Shortest-path stress ignores unreachable pairs and treats links as undirected. Node/edge occlusion checks use glyph radii and stroke widths. CSS, fonts, fitting and browser versions can affect these numbers.

## Full-population check

`python -m unittest tests.test_population` independently enumerates work sets, pair weights, directed internal references and external-reference counts from the gzip. All 6,493 authors appear, including 12 isolates. The 23,080 distinct unordered author pairs account for 27,669 pair–paper incidences. Every one of the 2,601 papers appears in the second input, including 435 without internal ties. Of 143,054 distinct citing–cited pairs, 6,800 stay within the snapshot and 136,254 point outward. External references are counted per citing paper.

`npm run study:scale` uses scripted model responses, real SQL, real library injection and a headless browser. It initially shows every entity and edge. Population size filters the cards before the scripted choice. The external fixture packs groups, adds links in three batches, reveals labels as the camera zooms, emphasizes neighbors on hover and offers selectable group aggregates. Author groups come from seeded Louvain. Citation groups are publication years, and arrows point toward referenced papers. At 390×844, 900×560 and 1440×900 the host registered 29,573 and 9,401 original rows respectively. Registration is distinct from visual separability. The harness also samples actual GPU pixels, checks hover, keyboard, group selection, and clicks an independently reconstructed node coordinate after zoom.

[One measured run](results/scale-benchmark.json) at 1,200×800, Chrome 159 headless on Windows x64 with ANGLE and an NVIDIA RTX 4070 Laptop GPU. First frame covers insertion of the figure, loading and drawing, and two browser frame callbacks after readiness. It excludes SQL, provider simulation, launching the browser and acquiring the outer page. Interaction FPS is the count of changed animation-frame intervals divided by elapsed time between the first and last observed changes during scripted pan and zoom.

| Population | First frame | Changed frames | Elapsed | FPS | p95 interval |
| --- | ---: | ---: | ---: | ---: | ---: |
| Authors | 559.92 ms | 111 | 894.8 ms | 122.93 | 8.3 ms |
| Papers | 248.21 ms | 111 | 889.7 ms | 123.64 | 8.2 ms |

A [separate software WebGL check](results/overnight-checks.json) used the same frame and scripted camera movements with SwiftShader. It recorded 2.84–3.00 FPS for the authors and 5.29–5.56 FPS for the citations. A fixed delay before the subsequent picking test had timed out on the first software trial. Sampling the camera until it was stable verified the intended node after zoom. The picking check happens after the FPS window. Run `node tests/benchmark-scale.mjs --software` after the default benchmark to produce a separate local file. This diagnostic requires an available SwiftShader backend.

This short hardware-specific trace does not predict performance on another browser or GPU. Dense positions overlap. Raster coverage uses registered shapes and sample hits. SVG-only path metrics and pixel-by-pixel encoding audits remain unavailable for these surfaces. The selected population has a fixed snapshot scope. Ordinary generated SQL still tops out at 3,000 rows per table. Full directed analytics and full-population betweenness are outside this benchmark.

## Three-turn rehearsal

`npm run study:intent` uses [three unchanged Chinese questions](../tests/intent-questions.json), 11 scripted responses (4 + 4 + 3), the original gzip, the real analysis runtime and a browser. The [v4 mock audit](results/intent-audit-v4.json) demonstrates integration. Its scripted test renderer fits the largest set separately. The [prior mock audit](results/intent-audit.json) keeps the original measurements. Model requests, tokens and provider cost were zero. This run cannot estimate how often a model will choose a suitable design or produce working code.

1. At least two known institutions appear on 225 of 319 works in 2019 and 385 of 573 in 2024. The change is −3.34 percentage points with a Newcombe 95% interval of [−9.51, +3.07]. A two-sided Cochran–Armitage trend test gives z = −1.7364, p = 0.08249. The interval includes zero. These are conditional on an independent Bernoulli model. Missing affiliations, repeated authors and selection of the snapshot remain sources of uncertainty.
2. Playwright selects all six annual marks. The second query counts distinct work IDs and keeps everyone tied at rank 40 (15 works). This yields 48 people, 128 different pairs, 329 pair–work incidences, 4 isolates and 6 connected components. The fixed partition contains 12 groups with 56 cross-group ties. The three highest normalized betweenness scores among the displayed connectors are 0.1380 (Wei Chen), 0.1177 (Yingcai Wu) and 0.1148 (Huamin Qu). They describe positions in this induced graph only.
3. The two layouts share identical ordered tables (`c62cebfcc9cd9cbd`). The last turn derives its hierarchy from the previous community assignments. In the initial 900×560 view, node–edge occlusions fell from 23 to 0 while crossings rose from 356 to 1,172. Equal-width ink was 1.411× the first layout and weighted ink was 1.381×. Ambiguous length rose from 2.96% to 27.84%. These results give no basis for claiming faster or more accurate reading.

[Independent checks](../tests/intent_audit.py) rebuild annual and graph data directly from the snapshot. They invert the binomial score test numerically, use rational centered trend scores, reconstruct collaboration pairs and shortest paths, and recalculate modularity. Louvain is rerun on a separately constructed graph with the same pinned NetworkX implementation and seed. Its partition has no independent optimality guarantee. The browser captures 93 labels and 358 bound tooltips, marker geometry, group-pair selections and a reversible bundling slider. The audit checks ink and ambiguity arithmetic from the browser measurements. The paired geometry fixtures exercise the measurement algorithms separately.

`python -m tests.audit --intent` reruns the audit on the last successful directory. A path after `--intent` checks a particular run. `python -m tests.intent_mutations` checks 12 in-memory counterexamples against the same audit, including changed paper IDs, weights, confidence limits, interval positions, group assignments, selections and text. Failed attempts retain their own local directory.

## Activity and comparison

`npm run test:review` runs the [Playwright checks](../tests/review-ui.mjs) against a loopback server with an isolated SQLite history. It uses the latest audited mock or creates one if missing. The browser opens all three turns and an older example, expands alternatives, inspects the recorded seed and hierarchy, changes the measurement size, and checks both positive and negative deltas. The test covers 1440×900, 390×844 and 1280×800 app windows. Those are independent of the three saved figure test sizes.

The comparison uses matching snapshot IDs, ordered tables, fingerprints, viewport dimensions, metric versions and graph settings. It withholds deltas for different populations. The suite also intercepts four local responses to vary metric version, row order, geometry parameters and reference ID separately. It checks a synthetic repair event, the original chronological log, and “未记录” for missing data. Old recordings retain their original stored values. A preflight comparison describes the initial rendered states. Camera, slider and selection changes in the running app are outside that measurement.

## Figure 1 and earlier exports

The submitted [Figure 1](figures/ScholarLens-Figure-1.png) is a Figma export. Panel (b) uses the [annual selection](../runs/v5-20261219/figures/q1-selection.png), [coauthorship network](../runs/v5-20261219/figures/q2.png) and [revision](../runs/v5-20261219/figures/q3.png) from the recorded study. Both network layouts use the same 50 authors, 78 ties and 19 communities. The export checks below apply to the earlier generated diagram.

### Earlier generated diagram

[Option A](figures/scholarlens-option-a.md) describes the local implementation. The linked replay is separate from a new agent turn. The drawing omits hosted infrastructure, future components and model performance claims.

`npm run test:figure` renders the self-contained SVG offline, checks label bounds, font size, path clearances, node intersections and route crossings, then produces a local proof. The checked drawing has 83 text elements and 19 routes. `python -m unittest tests.test_architecture` checks the committed files without installing font tools. The final PDF was also opened with independent Poppler and Python readers. Its page measures 504 × 312 points and contains three embedded TrueType subsets, selectable text with a minimum measured size of 7.395 pt and no raster images. The 2,100 × 1,300 PNG records 11,811 pixels per metre on both axes (approximately 300 dpi). No hard copy was printed.

## Environment checks

The [operating instructions](../AGENTS.md#运行环境codex) separate installation from execution. With the project environment active, run `python -m pip check`, `npm run build`, the four [vendor commands](development.md#optional-offline-libraries) and `node tests/libraries.mjs --required`. An ordinary browser test can skip an optional library that was never installed. The explicit required check must exercise all four. The library loader rejects an unknown name, a missing bundle or a size or hash mismatch. The full graph studies require the optional packages and WebGL support. The figure proof additionally requires the pinned export-only Python packages.

During the environment check, a local parity run requested two extra simulated renders. Its original repair reason was unavailable. The previous Playwright service-worker blocking option caused a separate reproducible sandbox access error. Four instrumented pages with the injected stub raised this error and 40 fresh offline pages without it were clean. No extra render was observed in those 44 diagnostic pages. The test now denies service-worker script requests and checks service-worker creation, page errors, repairs and the exact request sequence. It continues to serve only in-memory loopback responses with networking disabled.

## New data and the rehearsal caption

The scripted review reads the executed contrast, the actual number of entities and relationships, and the initial matched viewport of the two layouts. The reference audit rejects disagreement in sign, interval endpoints, counts and comparison values. A zero-variance trend is reported as undefined. A nonzero p-value below the display threshold is shown as a bound. Regenerate the local rehearsal with `npm run study:intent` before running the updated `--intent` audit. Older local rehearsals have unverified text and are left intact.

## Review-time files

Run `python -m unittest tests.test_file_input` to exercise CSV / TSV decoding and quoted records, nested and column-oriented JSON, visible sheets, types, missing data, formulas, row positions and rejection cases. The tiny `tests/fixtures/files/readings.xls` workbook is synthetic. It was written once using xlwt 1.3.0 to test the legacy reader without introducing a runtime writer dependency. Its five readings are 18, 21, 17, 24 and 28 on January 1–5, 2024, with a separate hidden sheet. The tests generate the modern workbook in memory.
`python -m unittest tests.test_file_measures` checks all eight local calculations, time grouping, stable choice when the filename changes, rising, falling and flat outcomes, type controls, subsetting, pooling and row membership. It independently checks a Wilson interval, a graph in which moving one edge changes the highest-betweenness node, and a repeated measurement that must count twice in a correlation.

Run `python -m tests.file_visuals` for the [fixture suite](../tests/fixtures/files/). It requires the same Chrome installation as preflight. Twelve cases, including two identifier orders for the same public graph and two unchanged public tables, exercise the contracts at 900 × 560, 390 × 844 and 1440 × 900. Tests check every marked row, channel order, clipping, label overlap and representative hover, click and keyboard activation. This is an engineering check. It does not establish that every dense mark is easy to select or that a visual choice is perceptually optimal.

Run `python -m unittest tests.test_file_server` for loopback HTTP checks with two separate cookie jars. Browser geometry is mocked in this suite only. Assertions cover wrong host and request token, malformed uploads, multiple sheets, pagination, type correction, row membership, expired parents, cross-session reads, capacity, removal, no article-store writes and no model construction. Tests use an isolated temporary SQLite file.

Run `npm run test:files` after building. Playwright chooses actual CSV files, follows a legend selection to 151 input rows, pages and searches columns, selects a mark from a source record, changes types and methods, compares versions, reloads, downloads HTML and JSON, recomputes a 123-row subset and removes both uploads. The test also checks excluded rows, direct upload entry and mobile layouts. It uses loopback port 18773 and an isolated history. Screenshots are kept under `.local/file-browser`.

### Cross-dataset verification

Run `npm run check:uploads` after building. The command uses ports 18840–18848, separate server processes and fresh Chrome profiles. It writes to `.local/file-review` and invokes `python -m tests.file_audit`. The [verification note](file-verification.md) identifies public versus synthetic examples and the limits of numerical and browser checks. To diagnose one fixture, use `npm run check:uploads -- club`. A partial run is not a complete audit. Regenerate the full set before packaging.

`python -m scripts.file_gallery .local/examples` checks the ten pairs of downloads and their input hashes and copies only listed fixtures, captures, notices and reports to a fresh folder. Run `node tests/file_gallery.mjs .local/examples` to test the file URL with network access disabled. It checks all ten source links and mark counts, all twenty desktop and mobile selections, the file download and the absence of application errors and external requests.

`python -m scripts.reviewer --check` exercises the installed parser and local renderer checks. `python -m tests.portable .local/ScholarLens-Windows-x64.zip` checks the complete Windows archive, its local dependencies and its launcher without installing anything. The [packaging procedure](file-verification.md#local-review-package) documents the two browser runs, extraction environment and limits.

The Windows upload guard suite sends 40 refused requests, checking exact 400 or 403 status and zero parser entries. Local file rendering has a 50-second process limit including browser startup and teardown. Generated renderers retain 18 seconds. Timeouts always reject the result.

`python -m unittest tests.test_file_questions` checks question interpretation, role collisions, active column choices, aggregate directions, unsupported prompts and equivalence over three formats and both row orders. `npm run check:questions` uses a new Chrome session on port 18856. It uploads two same-name files, checks six results against the original rows, reopens the original study after a data change, and downloads the two interactive before-and-after figures. See the [question examples](file-verification.md#same-name-different-results).

The [paired control](file-verification.md#view-the-controlled-comparison-offline) checks an edited source value and the two original charts. Browser checks cover visible keyboard and pointer selections, original digests, one highlighted source cell, navigation and the independent HTML export at 1440 × 900 and 390 × 844. The Windows package test repeats these checks from its extracted examples. `run.cmd review --check` was exercised on Windows. The shell launcher received a syntax check only on this host.

`node tests/file_capacity.mjs` generates a 50,000-row, five-column CSV at the 250,000-cell limit. On loopback port 18857, Chrome exercises the actual picker, compares all 12 totals and all 50,000 source positions to an independent accumulator, verifies zero-padded identifiers in the source viewer, then tries three separate over-limit files. The HTTP 400 responses to oversized tables are expected. The over-byte-limit file must stay in the browser. Reload must restore the previous study and every source index. Evidence is in `.local/file-browser/capacity.json` and the three `capacity*.png` screenshots.

Run `python -m unittest tests.test_file_server` after the build to test file sessions in isolation. The shared startup response uses the article snapshot. The module prepares that snapshot before the first read. `node tests/file_gallery.mjs .local/examples --with-pair` checks data bindings and selection in both viewports. The optional repeated screenshot test was rolled back. See the [capture limitation](file-verification.md#view-the-controlled-comparison-offline).

## Dominant component and direct labels

Added **after** the v3 study. Run `node tests/component-area.mjs`. The test uses an unrelated transport network and the untouched archived second figure at three sizes. For complete visible SVG registrations, traverse endpoint IDs without direction. Intersect each member glyph rectangle with its root SVG and the viewport. Divide the enclosing rectangle area of the largest set by the visible SVG area. A disconnected outlier in a different set cannot enlarge the numerator. This extent is sensitive to extremes within the set. It says nothing about internal crowding, ink, usability or semantic quality.

The historical repair threshold, now an advisory signal for new v5 turns, is strictly below 30% when the component has at least eight members, more than half the vertices, at least half the links and neither position mapped to a data channel. Missing or ambiguous IDs, ties for first, partial marks, split plots, raster images and exceeded geometry budgets do not receive a size penalty. For eligible plots with a declared name field and at least two distinct names, fewer than two distinct full SVG labels triggers feedback. The readback requires normalized text equality, visibility, no clipping, and at least 11 CSS px. It cannot prove that a label is attached to the correct glyph. Other checks count collisions. For relational views an internal horizontal scroller exceeding 3 CSS px also returns feedback. Measurements precede interaction. Older runs lack these fields. Reading them now leaves their original assessments intact.

## File agent service

`node --experimental-sqlite tests/sol_service.mjs` runs the production request handler with the migration in an in-memory SQLite database and a fake streaming provider. It checks origin restrictions, malformed requests, wrong codes, expiry, logout, out-of-order and replay attempts, altered prior decisions, denial of arbitrary model or URL inputs, refusals and upstream failures. Three concurrent submissions of one start produce one provider request. Four separate sessions can run concurrently. A subsequent sequence of 52 starts checks that no cumulative quota was inherited. These tests exercise service behavior without spending model credits. They do not measure the reliability of a live endpoint.

### Data protection, interaction and independent checks

* `npm run test:agents` also checks the in-tab Python contract and the production Pages build connected to a simulated provider. Cases include explicit consent, field aliases, source-row selection, scoped follow-ups, cancellation, a rejected review, service errors and mobile interactions. The production handler and D1 schema run locally. No real provider is involved.
* `python -m unittest tests.test_sol_examples` hashes the three inputs, JSON records and standalone HTML files. It checks stage receipts, scope, spotlight ties, presentation IDs and three viewport reports. The independent routines in `tests/file_audit.py` recompute grouped medians, annual measurements, connectivity, weighted communities and unweighted centrality from the inputs.
* `npm run test:replays` serves the build from loopback under its production hostname. It checks desktop and mobile layouts, all nine downloaded hashes, linked source positions, a damaged record, and an explicit switch to on-device analysis with no external requests. The published smoke test performs the read-only checks against GitHub Pages and skips damage injection. The article route waits for the nested figure to settle after language and viewport changes before checking visible names or sending keyboard input.
* [Three live file runs and the development ledger](file-agents.md) report owner-authorized measurements. The release contains three examples and twelve calls. Tests cannot establish that an arbitrary new request will be interpreted correctly, or that a privately routed service is reachable by an anonymous visitor.
