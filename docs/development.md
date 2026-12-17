# Developer guide

[Project overview](../README.md) · [Current recording](revised-study.md) · [Original v3 study](live-study.md) · [Public file explorer](pages.md) · [Evaluation](evaluation.md)

Run commands from the repository root. The local article workspace opens the original gallery, which has its own prompts, denominator and analysis scope. The public reader presents the inherited first result, the two new layouts and an independent question. Its [English guide](https://xinnylll.github.io/ScholarLens/?lang=en#turn-2) and Chinese guide share the same recordings.

## Analyze a file

For the **public browser version**, open [ScholarLens on GitHub Pages](https://xinnylll.github.io/ScholarLens/#files). The first visit loads about 14 MiB of software. Up to 8 MiB per file, 50,000 data rows, 80 columns and 250,000 cells, subject to device limits. Use **History** to reopen earlier results or delete a table. Refreshing clears the session. Save a standalone figure or an analysis record with **Export**. The original protected review service and the local article workspace are independent of this link.

### Local review and development

For the **Windows x64 reviewer package**, extract the whole archive in a writable folder and double-click **Start ScholarLens.cmd**. Keep the console open. A browser opens directly on the upload dialog. Chrome or Edge must be installed. The app uses the included Python, Node and libraries. No API key is needed. Open an example from `samples` or supply another table. Press Ctrl+C in the console to stop.

From source, `sh run.sh review` on macOS/Linux or `.\run.cmd review` on Windows prepares the project and opens the same upload dialog. Append `--check` to verify dependencies without opening a browser. After a source build, `python -m scripts.reviewer` opens the same provider-free entry point. Use `--no-open` to print the local address or `--edge` to select Edge. The [Windows packaging notes](file-verification.md#local-review-package) explain how to rebuild and test the archive.

Start the local app below. Open [Upload data](http://127.0.0.1:8765/?upload=1) or click **Upload data** in the header. Choose one CSV, TSV, Excel (.xlsx or .xls) or JSON file. Choose a sheet or records array when asked. With no question, analysis starts automatically. An optional question can match English or Chinese field names and method keywords. Use **Edit analysis** for explicit controls. For example, try `monthly sum of revenue`, `按月统计销售额总和` or `哪个地区平均销售额最低` when these fields are present. Select **Highlight** to switch between the lowest and highest group result. A value mentioned in a question does not filter rows. Select marks to change scope. Prediction, general filtering and causal inference are outside this local mode.

* **Edit analysis** shows the method, measures, calculation, time period when relevant and rows to include. Expand **Field types and missing values** to review or change the assumptions.
* **Source rows** shows original records. Select a mark, a legend group or drag from blank space. Use **Inspect** to see the contributing rows, or choose **Edit analysis** to recompute on that selection. Click an excluded count to inspect missing values directly.
* **Compare** and **History** keep earlier versions in the browser session. **Export** offers a self-contained figure and an analysis record. **Upload data** lists temporary files and allows removal.

After building, `python -m unittest tests.test_file_server` runs the file API checks independently in a clean checkout. The tests prepare the shared snapshot before opening their own temporary sessions.

Use `npm run check:uploads` to rerun the [cross-dataset checks](file-verification.md) with the local Chrome installation. The generated input files, browser screenshots, interactive HTML, downloaded study records and numeric audit are in `.local/file-review/`. Run `node tests/file_capacity.mjs` to exercise the row, cell and byte limits with a separate generated CSV. They are test outputs and never enter application retrieval. After `npm run test:files` and `npm run check:uploads`, create an offline index in a new folder with `python -m scripts.file_gallery .local/examples --zip .local/examples.zip`. Extract the whole archive and open `index.html` to switch between the verified figures. To add a controlled before-and-after check, run `npm run check:questions` and pass `--with-pair` when creating a new index. Click **One-cell test** to compare two same-name inputs. Uploads of additional files require the local application.

## Run on Windows

Install Python 3.11 or newer with venv, Node 22.12+ with npm, and Chrome. Tested with Python 3.13.2 and Node 24.13.0. In PowerShell, change into the repository root and run

```powershell
.\run.cmd
```

Visit [http://127.0.0.1:8765](http://127.0.0.1:8765). Keep the terminal open. Stop with Ctrl+C. First launch installs dependencies into `.venv` and `node_modules` and builds the web client. To use installed Edge instead, set `$env:SL_BROWSER='msedge'` before launching. The application binds only to loopback.

No key is needed for file analysis, the three recorded studies, History, downloads, or linked recomputation. **Recorded study** means an interactive rendering of a saved result from an actual model call. **Live analysis** means a new provider run. **Linked update** reuses the generated computation with new rows. The model dot indicates key presence. It cannot establish provider health.

For a quick look without installing anything, download the project and open any [standalone HTML](interactive/) in a browser. Start with [annual shares](interactive/years.html), [coauthors](interactive/network.html), [bundled links](interactive/bundle.html) or the [matrix](interactive/matrix.html). The library code and result rows travel with each file. Language requests, the evidence drawer, cross-view links and history require the server.

## macOS and Linux

Use `./run.sh` or `./run.sh test` with Python 3.11+, Node 22.12+, npm and an installed Chrome. Select an already installed Playwright Chromium using `SL_BROWSER=chromium ./run.sh`. The launcher creates a virtual environment, installs the pinned requirements and builds the app. Shell syntax has been checked on Windows. Native macOS and Linux execution still needs validation.

## Local and hosted editions

This repository runs a Python server with SQLite and sandboxed Playwright preflight. GitHub Pages displays the [v3 recordings](live-study.md) and a separate file workspace. The protected review site is a **separate Worker implementation**, with server-side model access and D1 usage counters. Its client runs SQLite through sql.js in a browser worker and checks figures in its own iframe. Local changes do not update the hosted site.

Run `node tests/worker-parity.mjs` after building. A local snapshot of that browser client and the Python engine receive the same question, mock responses and synthetic database. The test compares SQL, rows, call count and bound mark counts. It does not contact the site or exercise its authentication, quota storage, deployed model or new local features.

## Optional offline libraries

After the base build, install each approved package from the project root. These commands are separate from runtime generation and require npm access or the matching local npm cache.

```sh
npm run vendor:add d3-sankey
npm run vendor:add elkjs
npm run vendor:add graphology
npm run vendor:add sigma
node tests/libraries.mjs --required
```

The [registry](../engine/vis/libraries/registry.yaml) pins package versions, SRI, licenses, dependencies, byte caps and compiled SHA-256 digests. An isolated, script-disabled npm install checks the [separate lockfile](../engine/vis/libraries/package-lock.json). The installer verifies each source archive, license metadata and license text before emitting a self-contained browser bundle. Source archive links and licenses travel in the optional bundles. A rejected or missing bundle stays unavailable. The [environment notes](../AGENTS.md#运行环境codex) cover allowed sources, offline reconstruction and dependency review. Sigma also installs Graphology. No model response can run the installer. Rebuild the base libraries with `npm run build`.

## Full-population benchmark

With the environment active and the optional libraries installed, run `npm run study:scale`. It creates standalone interactive mock studies in `.local/scale/shared_works.html` and `.local/scale/internal_references.html`. These use the real snapshot. The provider responses, including the external [renderer fixture](../tests/renderers/population.js), are scripted test inputs. The app never retrieves them for new questions.

Two [audited relational projections](../engine/compute/relations.yaml) retain isolates and original work IDs. They have separate, bounded output limits and cannot accept extra SQL, row selections or scope filters. Geometry for a Canvas or WebGL element can be registered through [surface](../engine/surface.js) and the same `mark` / `pick` interface. A screen-space index supports keyboard traversal, hit testing and shared selection across camera changes. [Measured results](results/scale-benchmark.json) include the local browser, GPU and raw frame intervals.

## Rehearse the three follow-ups

Run `npm run study:intent` after the build. Each run writes three interactive HTML files, screenshots, event traces and a machine-readable [audit](results/intent-audit.json) under a fresh `.local/intent/mock-…` directory. The latest successful directory is in `.local/intent/latest-mock.json`. Rerun `python -m tests.audit --intent` and `python -m tests.intent_mutations` to check it. The [metered protocol](intent-live.md) documents a separate, explicitly enabled live run. Passing `--live` alone only prints the checklist.

Run `npm run preview:intent` to examine the last audited mock at [127.0.0.1:18771](http://127.0.0.1:18771). Its temporary history is separate from the workspace. Fresh model calls are disabled in the preview. Open the last study, select **Compare**, then **Metrics** to inspect changes. The size menu chooses the saved test viewport. It does not resize the current drawing.

## Enable fresh questions

The [v3 study](live-study.md) used a custom Chat Completions endpoint. For that configuration use `SL_PROVIDER=openai`, `SL_MODEL=gpt-6.2-sol`, a trusted `SL_ENDPOINT` ending in `/v1`, `SL_CHAT_TRANSPORT=stream` and a privately supplied `OPENAI_API_KEY`. The metered three-question runner is documented in the [study protocol](intent-live.md). The public recording needs none of these settings.

Set credentials in the server process environment before startup. Use a private terminal. The following PowerShell example prompts for a DashScope key without putting its value in the command history.

```powershell
$env:SL_PROVIDER='dashscope'
$env:SL_MODEL='qwen3.8-flash'
$env:DASHSCOPE_API_KEY=[System.Net.NetworkCredential]::new('',(Read-Host 'API key' -AsSecureString)).Password
.\run.cmd
```

In the original gallery the trend used `qwen3.6-plus`. The remaining gallery runs used `qwen3.8-flash`. Provider access and model availability depend on the account. `SL_PROVIDER=openai` with `OPENAI_API_KEY` and `SL_MODEL=gpt-4.1` selects a different model, which was not tested in this evaluation. See [.env.example](../.env.example) for options. There is no automatic dotenv loader. A custom `SL_ENDPOINT` must be a trusted Chat Completions base URL and receives the selected key.

Questions, sampled public rows, selected values, generated code and diagnostics may reach the configured provider. Calls can incur charges. The browser does not receive the provider key. Keep private information out of prompts. Run locally with public data only.

## Try the original local recordings

1. Select the annual study. Hover over 2020 to see 277 of 386 papers. Click years and use Shift+click to add or remove points. Each result exposes **Data**, **Code** and **Activity**.
2. Open the coauthor study, then **Compare**. All six years were selected for this analysis. Click 2024 to remove it. The saved query recomputes the ranking and ties for 2019–2023, taking the edge count from 104 to 101. Close Compare and reopen the original study to return to the full sample.
3. Hover over an author to emphasize neighbors. Select a line and open **View evidence** for the underlying OpenAlex works. For dense lines, go to **Data → Coauthor links** and click row 3. This selects Huamin Qu and Yong Wang's 16-paper link.
4. Open the bundled view. Move the strength slider, then compare with the force layout. Select the same entity in either pane. Both use the exact same rows and ordering. **Reset view** redraws the figure. **History** opens earlier branches, the additional matrix, the topic analysis and the link follow-up.
5. Try a fresh request from **New**, such as “Which primary topics had the highest mean citations in 2022 among topics with at least ten papers? Show counts and means.” Ask for another arrangement, or select marks and refer to them by saying “these.” Click **Export** for the complete record, data, JavaScript or a standalone interactive page.

## How it works

Opening the file workspace of the [public browser client](../pages/main.tsx) loads the pinned, self-hosted Python runtime in a dedicated worker. The browser and local server share the [analysis pipeline](../engine/files/analysis.py), [binding selection](../engine/files/encoding.py), methods, calculation code, renderer and row inspector. The static site validates technique cards at build time. Before saving a revision in memory, it checks mark coverage and sample interactions in three sandboxed frames. This covers a subset of the full local Playwright diagnostics. See [build and audit instructions](pages.md#build-and-review). There is no model credential or file API in the public client.

The article diagram below covers the research workflow. The local [file reader](../engine/files/reader.py) accepts CSV, TSV, JSON, XLSX and XLS independently of the article snapshot. It keeps the input digest, visible sheet, original row positions and scalar values separate from the [inferred field types](../engine/files/profile.py). Spreadsheet formulas are never executed. Recalculate and save in Excel first for updated formula results. The [file planner](../engine/files/planner.py) ranks compatible [methods](../engine/files/methods.yaml) by field type, cardinality and optional keywords. All [calculations](../engine/files/measures.py) retain membership in the source rows. This local path never calls a language model. Cards can declare a local binding with compatible result fields and graphic primitives. [One shared renderer](../engine/files/render.js) interprets these declarations and the existing host verifies measured marks in three browser sizes. The [temporary file store](../engine/files/store.py) belongs to a browser session on the loopback server. It is separate from SQLite history. Removing a file removes its studies. Restarting the server clears all file studies. Network marks use four-decimal betweenness for size. Data tables retain the original scores. An explicitly downloaded interactive HTML includes computed values, field labels and a caption, so review it before sharing. The local reviewer launcher strips provider settings, chooses a loopback port and uses temporary history. Recognized column names are masked before matching statistical keywords so a name such as `total_cost` does not mandate addition. The chosen calculation, group direction and time period travel with the record.

![Five stages of selection, computation, verification and follow-up](figures/scholarlens-option-a.svg)

[Caption and source map](figures/scholarlens-option-a.md) · [Vector PDF](figures/scholarlens-option-a.pdf) · [300 dpi PNG](figures/scholarlens-option-a.png) · [Original diagram](architecture.svg)

The Python harness keeps four model roles and uses a deterministic verifier. It checks local bundle sizes and hashes before exposing available libraries to the Planner. The [versioned prompts](../engine/prompts/) describe interfaces. Saved studies never enter candidate retrieval or become fallback answers.

| Role | Responsibility |
| --- | --- |
| Planner | Inspect the deterministic data profile and up to five scale-compatible [technique cards](../engine/vis/techniques/). Set scope, choose query or reuse, compare two or three options, explain the decision and declare observable marks, channels and required computations. |
| Analyst | Write bounded read-only SQL and declare operations from the [registry](../engine/compute/). The harness computes Wilson intervals, Newcombe contrasts, Cochran–Armitage tests, connected components, seeded Louvain groups and normalized betweenness. |
| Visualization | Implement the chosen contract. A new arrangement can use a previous computed partition as a hierarchy without changing the rows. |
| Reviewer | Read the SQL, measured results, code and browser evidence. Accept or request a repair within the original budget. |

**Activity** groups design decisions, computation, verification and repair, and retains the chronological event log. **Compare** shows previous and current values and checks whether a difference is meaningful. Missing values read “未记录” (unrecorded). **Evidence** traces computed fields to source rows. **Code** shows operator declarations. In the [three-turn rehearsal](evaluation.md#three-turn-rehearsal), the browser selects actual year marks and the next query reads those rows. A final reuse turn reads the same ordered tables and the computed grouping. All agent responses in that test are scripted. Seed 42 applies to Louvain. Betweenness uses unweighted shortest paths. See [decisions](decisions.md) for interpretation and limits. Old recordings predate these fields.

A [typed design record](../engine/vis/ir.py) stores the chosen technique, alternatives, row counts, channels, provenance, dependencies and quality objectives. [Search](../engine/vis/retrieval.py) uses deterministic task and data matches plus sparse term similarity. A justified proposal stays local to that run. A new reviewed card needs only a YAML file in the JSON-compatible subset. See [the schema](../engine/vis/schema.json). Subsequent agents implement and inspect the selected design within the existing budget.

[engine/data.py](../engine/data.py) performs deterministic ingestion. The model chooses subsequent joins, filters, aggregations and data transformations. SQLite runs read-only with an authorizer, function allowlist, a five-second query budget, and output limits. No LLM-generated Python or shell commands execute.

[The TypeScript AST policy](../scripts/js-policy.mjs) parses each renderer before execution. It restricts entry points, ambient capabilities, computed access and loop forms. Static checks cannot prove termination or isolate hostile code. [engine/frame.py](../engine/frame.py) creates a document with inline local libraries. The renderer receives `{container,tables,width,height,mark,pick,hierarchy}` plus its declared library aliases. Legacy replays retain D3 and Plot. It attaches a DOM element to a table and original row number with `mark`. A multi-row interaction can call `pick`. [scripts/preflight.mjs](../scripts/preflight.mjs) exercises the figure in offline Chrome. [src/Figure.tsx](../src/Figure.tsx) displays it inside a scripts-only sandboxed iframe. Messages must come from that frame with its per-render token. The server validates the selected indices against the parent version. Selection is an explicit set of discrete rows. It is never inferred from pixels.

`prev_` tables hold the prior result. `picked_` tables hold selected rows. Identical content fingerprints enable shared highlighting. When a generated query references the selected table, changing the parent selection re-executes that SQL and checks the figure again. Other views cannot assume a valid mapping. New results are append-only in a local snapshot-specific SQLite history. The UI streams action summaries, keeps the last successful version on error and supports cancellation. Already-issued network calls can finish after cancellation.

The [verifier](../engine/verify/metrics/) reads browser marks, geometry and interaction at three viewports. It records critical faults and advisory diagnostics in the run. Use `npm run metrics` to reproduce the paired fault checks and archived path comparison. See [definitions and limitations](evaluation.md#screen-space-verification).

The browser isolation, SQL checks and timeouts reduce risk. This research prototype has no user authentication or OS-level isolation for arbitrary hostile code. Do not expose the server on a network. Automated checks do not establish scientific accuracy.

## Data and limits

The [OpenAlex](https://openalex.org/) CC0 snapshot includes 2,601 articles with DOI prefix `10.1109/tvcg.`, publication years 2019–2024 and 6,493 identified authors. [Snapshot metadata](../data/snapshot.json) includes query parameters, UTC retrieval time, count and SHA-256. [scripts/fetch.py](../scripts/fetch.py) shows acquisition and reduction. The gzip is included to avoid relying on future API availability. To acquire fresh data, run `python scripts/fetch.py` in a separate clean copy. It uses a local page cache and replaces the snapshot. Changed snapshots invalidate the included replay studies.

The original local gallery uses all sampled papers each year. The [v3 study](live-study.md) reports the number of unclassifiable articles and excludes them from the rate denominator. A paper with at least two distinct reported institution IDs is counted as multi-institution. Missing affiliations can suppress the measured share. The original gallery graph assigns one home per author using the most frequent institution across the entire snapshot, breaking ties by ID. A pair's weight counts distinct joint papers. Home grouping is a layout convention. It does not describe the affiliation at every publication date. Citation counts reflect the retrieval date. Missing author IDs, identity errors and this single-venue sampling limit generalization.

## Tests and evidence

```powershell
.\run.cmd test
node tests/offline.mjs
```

Run the first command to install dependencies, build, independently recompute values, and test the UI with Chrome. The second checks all seven original exported figures offline. Run `python -m tests.audit --live-archive docs/agent-runs/v4-20261218 --geometry` for the current recorded session, then `npm run test:pages` to check the public reader and its file workspace on loopback. To run the optional paid browser study with a configured key, activate the virtual environment in a prepared project and run `npm run live`. Fresh traces go to `.local/live-<timestamp>`. Responses vary. No live test runs at startup.

Manual build on other systems with Chrome and an active Python environment uses `python -m pip install -r requirements.txt`, `npm ci --include=dev --ignore-scripts`, `npm run build` and `npm start`. The Windows setup was exercised. Tests of the Unix environment allowlist simulate the subprocess boundary. Native macOS and Linux runs are still outstanding. The [evaluation report](evaluation.md) describes failed attempts, independent checks, the scope of generalization and the precise distinction between saved and live results.

## Research and attribution

[SciSciGPT](https://github.com/Northwestern-CSSI/SciSciGPT) informed the agent handoffs. [Nexus](https://arxiv.org/abs/2604.08491v3) informed mark-to-row interaction and saved figure state. [Data Formulator](https://github.com/microsoft/data-formulator) and [InterChat](https://arxiv.org/abs/2503.04110) informed the interaction design. [Holten's hierarchical edge bundling](https://pubmed.ncbi.nlm.nih.gov/17080795/) informed the external algorithm audit. These are conceptual references. The harness and UI were developed for this project with AI coding assistance. The saved SQL and renderers came from the recorded model runs. See [third-party notices](third-party.md) for dependencies and redistribution terms.
