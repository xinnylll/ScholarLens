# Evaluation and reproducibility

The saved outputs are a small, deliberately inspected case study. These are functional checks and independent reference calculations. They do not measure general model accuracy or human task speed.

## Deterministic analysis checks

Run `python -m unittest discover -s tests` and `node tests/browser.mjs` after building. The [operator tests](../tests/test_compute.py) check the Wilson and Newcombe endpoints, trend score and undefined outcomes. They enumerate simple paths on a small graph and check the 42-author fixture against independently computed all-pairs path counts. Group labels use sorted identifiers, NetworkX 3.5 and seed 42. Outcomes describe this graph only. Community assignments are algorithmic estimates.

[Orchestration tests](../tests/test_workflow.py) inject provider replies, reject missing measurements, replay selection queries and check parent fingerprints. [Browser fixtures](../tests/design_probe.py) exercise real rendering with synthetic code. These are functional tests. They do not establish that a model autonomously chose the right technique. Earlier evidence below remains historical.

## What was exercised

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

Run `.\run.cmd test` in Windows PowerShell. See [the execution log](../evidence/browser-log.txt), [reference computation](../tests/audit.py) and [test code](../tests/test_engine.py). Seven Python tests cover SQL boundaries, empty outputs, selection validation, cancellation, timeout, denied JavaScript and two injected repair scenarios. The timeout and cancellation checks set the internal clock or flag in a unit test. They do not exercise an actual six-minute wait or prove upstream cancellation of a billable API call. Browser tests use an isolated local history database.

`node tests/offline.mjs` checks the standalone files. `npm run live` issues fresh requests and can incur charges. It requires a configured model and a built app. First activate the project virtual environment. The included browser captures show the saved run, including waits shortened for the [video](ScholarLens-Demo.mp4). The recorded model outputs are stochastic.

The historical evaluation used a curated D3 and Plot library environment and one documented public snapshot. A new dataset adapter, arbitrary library installation, cross-session collaboration, and deployment hardening remain outside this implementation. Aggregates without attached work IDs require a follow-up to expose the underlying rows. Date selections here are discrete clicks. The graph grouping and publication-level institution count are distinct measures.

## Local AST and parity checks

`node tests/ast.mjs` passes 30 synthetic rejection cases and parses all seven stored renderers. It separately exercises malformed syntax and invalid entry points. The rejected strings are never executed. Offline preflight, frame isolation and timeouts are still required. A passing corpus is limited evidence about the policy.

`node tests/worker-parity.mjs` replays one four-role script against six mock articles. The three annual rows, their order and visible mark counts match in Python and the local copy of the review client. The browser worker really runs sql.js 1.13.0 (MIT, npm SHA-512 pinned in the lockfile). The test fixture preserves the adapter and query logic, normalizes whitespace and replaces the two inline bundles with build-time placeholders. The mock API serves no credential. This covers one common contract, not the deployed Worker backend. Both tests run in the browser suite.

## Technique retrieval and vendoring

The 33 cards are data. Configure the optional libraries in the README, then run `python -m tests.test_retrieval`. With all six libraries present, 10/10 [intent probes](../tests/retrieval_cases.json) returned an eligible candidate. Query 3 and query 9 had one candidate each. The other eight had five. The first-ranked methods in order were point and interval, force-directed placement, GPU point and link overview, alluvial, parallel coordinates, circle packing, choropleth, histogram, projection view and layered directed layout. This is a **retrieval coverage** check. It says nothing about a real model's success rate or the availability of projections or geographic boundaries in a particular dataset.

`python -m unittest tests.test_retrieval` checks ID independence, profile and size inference, schema, replayability and library rejection. `node tests/libraries.mjs --required` loads all four new bundles in sandboxed, offline frames and checks a weighted layout, an asynchronous layered layout, an undirected graph and a working WebGL context. A temporary data-only card is retrieved, chosen by a scripted Planner, passed to a scripted Visualization role and checked on six real annual rows. The fixture is never copied into the catalog. Standard browser tests can run with only the base build, and explicitly report absent optional libraries.
