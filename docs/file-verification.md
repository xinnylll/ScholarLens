# Verification with previously unseen tables

## What was exercised

The local entry point accepts a single table after the browser opens. Three public datasets and six synthetic controls pass through the file picker in nine separate Chrome profiles. All nine files start analysis without a question. A Chinese follow-up changes the question on the first file. This yields ten checked studies. No file request uses a language model, the hosted Worker or a recorded study.

These are functional checks on specified inputs. They do not establish accuracy across arbitrary files, human comprehension, or the appropriateness of a chosen method for an unknown scientific question.

## Reproduce

Start in the repository with the pinned Python environment active and the npm dependencies installed.

```sh
npm run build
python -m unittest discover -s tests
node tests/browser.mjs
npm run test:files
python -m tests.file_visuals
npm run check:uploads
python -m tests.file_audit
```

The [input generator](../tests/file_examples.py) prepares nine files locally. The [browser driver](../tests/file_receipts.mjs) checks a real selection against the source panel, exports the HTML and the analysis record and reopens each HTML in a fresh offline context. Enter selects and deselects the first mark. The [checker](../tests/file_audit.py) rereads the files without importing the application. It recomputes the numerical findings, row memberships, displayed counts, and major statements in the captions. It also verifies that damage to the caption or an input reference is detected. It does not independently verify every timing, color or pixel.

Files appear under `.local/file-review`. The `inputs` folder contains the tables, `screens` the browser captures, `figures` the offline HTML files, and `records` the downloaded JSON. `review.json` summarizes the runs. `audit.json` contains hashes and warnings. An opaque ID, creation time and CSP nonce can change between runs. The checker binds the numerical results to the actual input digest.

The file API tests can run before the general suite on a fresh build. Use `python -m unittest tests.test_file_server` to exercise the shared startup response and file sessions with the local snapshot. No prior article study is required.

## Public data

The [source notes and licenses](../tests/fixtures/files/README.md) identify the two original CSV snapshots and the NetworkX 3.5 graph. The following are observed values from this fixture set.

| Input and operation | Checked answer | Represented observations |
| --- | --- | --- |
| Palmer penguins CSV, automatic pairing | Pearson’s r between bill length and depth is −0.2351 | 342 of 344 rows and 338 unique coordinates |
| Same CSV, follow-up “按 species 比较 body_mass_g 的中位数” | Gentoo median body mass is 5,000 g. The other two groups each have a median of 3,700 g. | 342 complete rows, including 123 Gentoo records |
| NOAA annual CO₂ series converted to XLSX | From 315.98 ppm in 1959 to 427.35 ppm in 2025, a difference of +111.37 ppm | 67 annual means, checked against the original CSV |
| Zachary karate club links serialized as JSON | 34 nodes, 78 links, one connected component and four Louvain groups. P00 has the highest normalized betweenness at 0.4376. | 78 edges and 34 selectable nodes |

The overall penguin correlation mixes species. It does not describe every species separately. CO₂ endpoint change is descriptive. The network uses undirected positive strengths for Louvain with seed 42 and minimum-hop paths for betweenness. The reference test enumerates all shortest paths for each unordered pair. A fresh NetworkX calculation checks the partition with the same library. This is reproducibility of one seeded partition, not a claim of a unique community structure.

## Synthetic controls

| Fixture | Purpose | Checked answer |
| --- | --- | --- |
| 渠道统计.xlsx | Visible-sheet choice, Chinese field names, unequal denominators | 门店 has 30 successes in 120 trials. The pooled rate is 25% with a 95% Wilson interval from 18.1098% to 33.4411%. |
| durations.csv | Identifier protection, large numeric distribution | 12,000 complete records, median 14.45 hours, 15 bins |
| margins.json | Nested objects, negative values, missing data | Six of seven rows used. North has the highest group mean at 22.5. |
| orders.tsv | Contingency counts | Nine observed combinations, 46 records, largest cell 13 |
| readings.xls | Legacy dates, hidden sheet | Five readings. The last is 10 units above the first. |
| decline.csv | Reversed input order and negative endpoint difference | 28 in 2022 and 21 in 2025. The reported difference is −7. |

## Boundaries and risks

* All 30 measured viewport runs passed full binding coverage, declared channel checks and a representative hover, pointer and keyboard interaction. The mobile scatter has some overdraw and the network reports edge occlusion at nodes. Inspect source records or the result table when a mark is hard to reach. Coverage measures data binding, not unoccluded hits.
* Time groups use the finest supported resolution unless the reviewer chooses a coarser period. General questions match names and keywords in English or Chinese. Inspect the actual calculation and adjust ambiguous field roles. A local file cannot answer arbitrary questions about another file.
* Supported structures include a header row plus records, a JSON array of objects, a records array within an object, and equal-length scalar column arrays. Ambiguous dates, embedded arrays inside a row, macros, password protection and uncached formula results require inspection or a clean export.
* Input limits are 8 MiB, 32 MiB expanded XLSX, 50,000 rows, 80 fields and 250,000 cells. Local connection measurement supports 300 nodes and 1,400 unique non-loop pairs. Count summaries and grouped views disclose pooling. This file route does not use the separate article-scale WebGL benchmark.
* Local studies live in memory. A downloaded study can include sensitive labels, field names, prompts, file digest and row addresses. A downloaded figure includes the computed table and caption. Review both before sharing.

## Local review package

Start the built source with `python -m scripts.reviewer`, or on Windows extract the full review ZIP into a writable location and double-click **Start ScholarLens.cmd**. Use the URL printed on that computer. The server only listens on 127.0.0.1. A new process has a new temporary file workspace. Close it with Ctrl+C. This distribution is unsigned. It includes a readable command file, engine and client source, compiled client, local libraries, Python and Node runtimes, public and synthetic input samples, license texts and a SHA-256 manifest. It requires a local Chrome or Edge installation. It includes no API credential or private history.

The Windows build is specific to x64 CPython 3.13.2, Node 24.13.0 and the repository locks. Install the pinned requirements in the virtual environment and run the reproduction commands above first. The packager reads verified tarballs from the local npm SHA-512 cache. An alternate cache root is accepted through `--npm-sha512`. Save the [Node 24.13.0 license](https://github.com/nodejs/node/blob/v24.13.0/LICENSE) with original LF bytes at `.local/distribution/NODE-LICENSE.txt`. Its SHA-256 is `537308465103a306d0e3eecf42632b4ff1b48aaaec044e9fc10a78c81fd00b34`. The builder checks that digest and the pinned runtime, lock, archive integrity, license and installed Python package hashes. Use a new output name for each build.

```sh
python -m scripts.reviewer --check
python -m scripts.package_review .local/ScholarLens-Windows-x64.zip
python -m tests.portable .local/ScholarLens-Windows-x64.zip
```

Only test a ZIP you have just built locally. The test verifies the archive manifest, extracts it under a new path with spaces and Chinese characters, invokes the launcher in self-check mode, then runs the bundled interpreter with a Windows system-only PATH. It checks that inherited test settings do not enable a model. In each browser, a new profile opens the picker and uploads six tables covering all five file extensions. The test checks input hashes, inferred method, numerical caption, marks, interaction and deletion. No application request may leave the loopback server. The local tests use Chrome and Edge on the same Windows host. This does not test a separate physical computer, a managed university machine, macOS or Linux.

## Same name, different results

Run `npm run check:questions`. An independent synthetic table called 月度记录.csv has six observations, a date, a region and two measures. The test uploads two versions with the same name. In version B, one sales value is 0 instead of 120. The question 按月统计销售额总和 is identical. The browser shows 180 to 250 in A and 180 to 130 in B. The previous study keeps the earlier figures. The checker computes each displayed observation from its matching source records and inspects the exported JSON. Two offline figures, six study records, associated screenshots and both copies of the CSV are written to `.local/file-questions`.

The first table also yields the lowest mean sales in 东区 (10 from one record) and the highest in 南区 (90 from two). Counts by region are 3, 2 and 1. A forecast request is explicitly marked as a descriptive summary only. Use point selection to narrow rows. Keyword matching has limited coverage, so inspect the selected fields and scope even when a question appears to match.

### View the controlled comparison offline

With all three browser commands complete (`npm run test:files`, `npm run check:uploads`, `npm run check:questions`), use new target names for the example files and Windows package.

```sh
python -m scripts.file_gallery .local/review-examples --with-pair --zip .local/review-examples.zip
node tests/file_gallery.mjs .local/review-examples --with-pair
python -m scripts.package_review .local/review-bundle.zip --examples
python -m tests.portable .local/review-bundle.zip
```

Open the extracted `index.html` or the Windows package's `Examples/index.html`. Select **One-cell test** to inspect the source row and both monthly sums. Each plot preserves its own axis from the download. Compare numbers above each figure. The example page uses no server or network. For a new calculation, open **Start ScholarLens.cmd**, then drop a table into the upload dialog.

The same provider-free launcher is available from source through `sh run.sh review` on macOS/Linux and `.\run.cmd review` on Windows. Both support a second argument `--check`. These source commands need a supported Python, Node, npm and a local Chrome installation. Initial dependency setup uses PyPI and npm.

The offline check exercises both figures and their data points. A screenshot captured while the source table opens or closes can miss the lines in the nested frames. An optional repeated full-page capture check failed on the fifth Edge expansion after four successful cycles. It was rolled back. This leaves transient painting during layout changes unverified. Open each figure separately using its **Open figure** link to inspect it outside the comparison layout.

## Input boundaries

`node tests/file_capacity.mjs` generates an additional synthetic file in memory with 50,000 entries, five fields and 250,000 cells. The browser checks 12 monthly sums and all 50,000 contributor indexes. The first total is 454,203 and the last is 537,711, a change of +83,508. The first source identifier is displayed as 0000000. The first group can be selected and opened in the source viewer.

Separate probes submit 50,001 rows with one field and 41,667 rows with six fields (250,002 cells). Both receive a 400 response and guidance to use a smaller table. A file one byte over 8 MiB is refused before the upload request. The valid study remains accessible, including its original source memberships after a refresh. These tests verify admission limits for the selected CSVs. They do not guarantee that every file within those limits can be rendered.
