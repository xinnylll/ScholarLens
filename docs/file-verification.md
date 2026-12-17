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
