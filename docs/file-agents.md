# File questions on GitHub Pages

**[Open a file](https://xinnylll.github.io/ScholarLens/#files)** to analyze a CSV, TSV, Excel workbook or JSON table on your device. The [file agent page](https://xinnylll.github.io/ScholarLens/#live) also lets you preview the fields an AI request would share. The model service is currently private. A visitor can inspect the three real runs below without signing in, downloading an app or spending credits.

## Three real runs

Open a figure, select a mark and inspect the positions in the source file. **Agent activity** shows the original question, stage decisions and usage. The source file, standalone HTML and full JSON record are downloadable. The reader checks the SHA-256 of each download against the release before saving.

| Input and question | Recomputed result | Reported tokens |
| --- | --- | ---: |
| [CSV · Which penguin species has the highest median body mass?](https://xinnylll.github.io/ScholarLens/#file-run/csv) | Of 344 observations, 342 have a usable mass and species. Gentoo has the largest median at 5,000 g from 123 records. | 4,769 |
| [XLSX · How did annual mean atmospheric CO₂ change?](https://xinnylll.github.io/ScholarLens/#file-run/xlsx) | The 67 annual means run from 315.98 ppm in 1959 to 427.35 ppm in 2025. The endpoint difference is 111.37 ppm. | 4,318 |
| [JSON · Which club member has the highest betweenness?](https://xinnylll.github.io/ScholarLens/#file-run/json) | 78 ties among 34 members form one component and four strength-weighted Louvain communities with seed 42. P00 has the largest normalized unweighted betweenness at 0.4376. | 4,067 |

These records were produced in an owner-authorized Chrome session with the private service and public [source files](../tests/fixtures/files/README.md). The shared deployment revision and file hashes are in the [manifest](file-runs/sol-v1/manifest.json). Recorded HTML and JSON are the original downloads. The interactive reader applies the current trusted renderer to the saved tables and visual specification. It cannot answer a question, modify the saved run or insert a recording into the file workspace.

## What a live turn does

1. **Review the disclosure.** The browser parses the file, resolves the active rows, and shows the question and field profile. The preview lists field names, types, units and valid, distinct, invalid and missing counts. You can replace column names with F1, F2, … and use those aliases in your question. The text of your question is shared verbatim after trimming. Avoid sensitive details in questions and headers. Counts can reveal information about small groups.
2. **Authorize this question.** When reviewer access is enabled, a random code opens a two-hour session held in memory. The code is sent to the dedicated service, never to the model. Approve each question separately. The service calls `gpt-6.2-sol` through 168hours with its own protected credential. A full turn makes four model requests. The new service has no cumulative usage cap. Closing the dialog stops subsequent steps. An already submitted step can still cost credits.
3. **Plan and calculate.** Planner receives the feasible operations and compatible visual forms. Analyst binds the chosen measure, grouping and calculation by column index. Checked, deterministic browser operators compute all displayed values. Only the original question, approved profile, method options and decisions, result counts, eligible design descriptions and interaction reports go to the agents. A follow-up can include prior role bindings. File bytes, sheet names, row values, filenames, row IDs, digests and numerical results remain in the tab unless you type them into the question or include them in headers. Infrastructure and provider retention policies apply to information you choose to send.
4. **Make and verify the figure.** Visualization chooses a compatible specification and a selection action over a measured field. A sandbox renders it. Browser checks at 900 × 560, 390 × 844 and 1440 × 900 compare mark coverage with table sizes and exercise hover, click and keyboard selection. Reviewer checks the question against the plan, field assignments and interaction report. It cannot see or independently validate numerical answers. A failed review, refusal or timeout stops the turn. You can revise the question or explicitly choose on-device analysis.
5. **Follow up.** Select marks or brush a region, then ask about the selected records. The tab resolves their source membership before the next disclosure. Downloaded records and standalone HTML may contain private values. Refreshing the page clears the workspace.

## Scope and evidence

The file workflow supports eight families of calculations listed in the [method catalog](../engine/files/methods.yaml). Its model composes a bounded visual specification with registered bindings. The [article workflow](../README.md#how-it-works) separately generates JavaScript. Requests requiring unsupported joins, forecasts, causal explanations or unimplemented row filters can be declined. Check [limits](pages.md#scope-and-limits) before interpreting results. A successful example does not establish general accuracy or reliable coverage for every table.

During an additional live check with a synthetic sales table, the selected store had three values, 95, 87 and 89. A follow-up using aliases and only those three records returned 90.3333, matching 271 / 3 to the displayed precision.

### Development call accounting

| Owner-authorized check | Responses with usage | Reported tokens |
| --- | ---: | ---: |
| Planner connectivity check | 1 | 476 |
| Initial synthetic turn, CSV, Excel and a declined network question | 13 | 10,824 |
| Network rerun after adding operator descriptions | 4 | 3,783 |
| Selected-row and alias run, a declined comparison, Excel and network | 17 | 15,300 |
| Three archived runs above | 12 | 13,154 |
| Total | 47 | 43,537 |

Two earlier transport failures returned no usage and are excluded from these totals. The service initially used an unsupported redirect mode. It now disables redirect following and accepts only a successful provider response. The Planner declined two feasible tasks during development. Publishing operator capabilities and compatible presentation metadata in the catalog allowed the original questions to pass in the archived runs. These targeted reruns do not estimate a success rate. The gateway supplied no monetary cost in the captured usage. Unknown cost is recorded as null.

## Reproduce the checks

Run the following with the repository environment active. Automated checks use the saved public examples, a local SQLite database and a simulated provider.

```sh
python -m unittest tests.test_sol_examples tests.test_assisted_files
npm run test:agents
npm run test:replays
```

The [deployment guide](../service/README.md) describes the separate service, authorization and revocation. The older protected article review site retains its original audience and limits.
