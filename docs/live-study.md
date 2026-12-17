# Original v3 study with a live model

[Current study](revised-study.md) · [Original first figure](agent-runs/v3-20261218/q1.html) · [Original network](agent-runs/v3-20261218/q2.html) · [Original revision](agent-runs/v3-20261218/q3.html) · [Original questions](../tests/intent-questions.json) · [Run manifest](agent-runs/v3-20261218/manifest.json) · [Verification code](../tests/live_audit.py)

On 18 December 2026 in China, the article workflow used the 168hours gateway with `gpt-6.2-sol` and v3 prompts on a [fixed set of 2,601 OpenAlex TVCG articles](../data/snapshot.json). The questions describe tasks without naming algorithms. The model selected techniques, wrote queries and generated the interactive figures. The host executed the declared operators, checked the marks in Chrome and returned errors for repair.

The [public reader](https://xinnylll.github.io/ScholarLens/) now replays the original Q1 with the v4 follow-up, revision and an independent question. This document describes the three earlier results linked above. Select marks and open **View rows** to inspect the records. **Data & SQL**, **Code** and **Activity** show the actual tables, queries, program, alternatives, warnings and repairs. Both languages use numbers from the matching audit. The original questions, captions and figures remain available in Chinese. Changing the selection here only inspects a result. To ask a new question or recompute a follow-up, [run the local application](../README.md#run-it-locally).

## 1. Did cross-institution collaboration change?

[Run](agent-runs/v3-20261218/q1.json) · [Audit](agent-runs/v3-20261218/q1.audit.json) · [Standalone HTML](https://xinnylll.github.io/ScholarLens/agent-runs/v3-20261218/q1.html)

**The 2024 estimate was 2.39 percentage points lower than in 2019.** The independent-groups Newcombe 95% interval for 2024 minus 2019 spans **−8.53 to +4.00 percentage points**. It includes zero, so the endpoint contrast leaves the direction unresolved. This comparison does not test a monotonic trend.

| Year | All papers | Unclassified | Cross-institution / classifiable | Share | Wilson 95% interval |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2019 | 319 | 6 | 225 / 313 | 71.88% | 66.66–76.58% |
| 2020 | 386 | 5 | 277 / 381 | 72.70% | 68.02–76.93% |
| 2021 | 388 | 5 | 274 / 383 | 71.54% | 66.83–75.83% |
| 2022 | 437 | 14 | 297 / 423 | 70.21% | 65.69–74.37% |
| 2023 | 498 | 12 | 337 / 486 | 69.34% | 65.10–73.28% |
| 2024 | 573 | 19 | 385 / 554 | 69.49% | 65.54–73.18% |

Two distinct known institution IDs establish cross-institution collaboration. With fewer IDs, unresolved affiliations leave the paper unclassified. The rates use the 2,540 classifiable papers. The 61 uncertain papers remain in the provenance. The [earlier gallery](interactive/years.html) used all papers in each denominator, which explains the different percentages. The intervals assume independent observations and do not account for affiliation bias, repeated teams or changes in this venue's paper mix.

The Planner chose a point-and-interval design. Chrome found that the first implementation bound an interval line where the plan required a circle, at all three sizes. The Visualization agent corrected the mismatch. The accepted figure has six annual marks and one contrast mark. [Three points selected in Chrome](agent-runs/v3-20261218/selection.png) supplied the row indexes for the next question.

## 2. Which authors connect groups in the selected years?

[Run](agent-runs/v3-20261218/q2.json) · [Audit](agent-runs/v3-20261218/q2.audit.json) · [Standalone HTML](https://xinnylll.github.io/ScholarLens/agent-runs/v3-20261218/q2.html)

The recorded selection, rows 3, 4 and 5 of `annual`, means **2022–2024**. This query includes papers with unresolved affiliations. It ranks authors by distinct paper count, breaking ties by author ID. The top 50 include authors with no ties to the others. The cutoff was eight papers and excluded 18 others with the same count. Each of the 78 undirected links counts distinct shared papers.

- The audit found **14 connected components**. Weighted Louvain produced **19 communities** with NetworkX 3.5, seed 42 and modularity 0.571306. The audit rebuilds the graph independently and uses the same pinned Louvain implementation. Other resolutions, author cutoffs or seeds can yield different groups.
- **28 coauthor pairs** cross communities. The **21 authors** with an outside collaborator are direct bridge candidates. The ranking sorts by distinct other communities reached, then normalized betweenness, then ID. Betweenness uses unweighted shortest paths. Equal paths share credit.
- **Zhutian Chen** reaches four other communities through five collaborators and has betweenness 0.07663. This leads the direct-reach ranking. The original Reviewer cites Yingcai Wu and Huamin Qu as an example and gives a lower bound of one joint paper. The audited pair has **four**. The original caption is preserved.

The force layout can be dense around the center and several community colors are similar. Search by name, select a result and use **+** to zoom. The points encode betweenness by size. Screen proximity does not enter the ranking.

## 3. Can the same ties be regrouped?

[Run](agent-runs/v3-20261218/q3.json) · [Audit](agent-runs/v3-20261218/q3.audit.json) · [Standalone HTML](https://xinnylll.github.io/ScholarLens/agent-runs/v3-20261218/q3.html)

The Planner selected the second of five retrieved cards, hierarchical edge bundling. It used the previous Louvain groups as a hierarchy. This revision ran no SQL. The audit compared the ordered tables cell by cell, including IDs, weights and supporting paper lists. Both fingerprints are `00d31b4afe1c9ef7`.

Hover over a band or focus it and press Enter. For example, the first band selects nine members and highlights 16 external links. The **直连对照** control draws straight paths between the same radial endpoints. **恢复束线** restores all 78 original paths. The **Metrics** comparison below the figure instead compares the saved initial layouts of turns 2 and 3 at the same test size.

| Saved viewport | Crossing edge pairs | Node–edge occlusions | Ambiguous length | Equal-width ink ratio |
| --- | ---: | ---: | ---: | ---: |
| 900 × 560 | 129 → 294 | 25 → 0 | 7.90% → 29.87% | 7.258× |
| 390 × 844 | 129 → 292 | 26 → 0 | 15.61% → 39.37% | 6.426× |
| 1440 × 900 | 129 → 298 | 23 → 0 | 7.40% → 21.52% | 8.100× |

**The radial version removed measured node–edge occlusions at all three sizes, while crossings and ambiguity increased.** At 900 × 560 the paths covered 17,615 pixels against 2,427 at a common width of 1.5 px. Layout scale and path length both affect this ratio. The ambiguity proxy measures eligible length shared in direction by unrelated paths, with 2 px samples, 8 px cells, a 15° threshold and an 8 px endpoint exclusion. [Measurement definitions](evaluation.md#screen-space-verification) explain these proxies. Color, overdraw and phone-width ambiguity warnings remain. No user study was conducted.

## Requests and unsuccessful attempts

[Attempt ledger](agent-runs/v3-20261218/attempts.json) · [Redacted receipts](agent-runs/v3-20261218/receipts.json) · [Execution protocol](intent-live.md)

The gateway returned the requested model label on all **25 HTTP 200** responses. Two other requests returned HTTP 500. The 27 requests break down into eight Planner, five Analyst, nine Visualization and five Reviewer calls. The gateway reported 130,075 input and 39,867 output tokens, **169,942 in total**. The failures gave no usage. Charges are unknown. The returned label is gateway metadata and cannot independently identify the underlying weights.

| Turn / attempt | Code revision | Requests | Reported tokens | Result |
| --- | --- | ---: | ---: | --- |
| 1 / 2 | `9c9bac3` | 1 | Unknown | HTTP 500 |
| 1 / 3 | `3b84ae2` | 5 | 26,515 | Accepted after one rendering repair |
| 2 / 1 | `3b84ae2` | 5 | 37,245 | Rejected by the row-index policy |
| 2 / 2 | `ad8e434` | 1 | Unknown | HTTP 500 |
| 2 / 3 | `ad8e434` | 7 | 47,954 | Rejected when the final response crossed the 46,000-token limit |
| 2 / 4 | `e848e1e` | 1 | 5,547 | Planner reused a reserved source name |
| 2 / 5 | `d5d7f57` | 4 | 28,928 | Accepted |
| 3 / 1 | `d5d7f57` | 3 | 23,753 | Accepted with exact table reuse |

An initial Git setup error occupied turn 1 slot 1 before any model request. The ledger starts at slot 2. The first 19 requests exhausted the default three attempts for turn 2. The owner then authorized further attempts in the same ledger. Per-attempt checks remained in force. The three accepted attempts accounted for 12 requests and 79,196 tokens. The prompts and validation feedback evolved between attempts. The ledger records the revision and prompt hashes so readers can distinguish them. This single, iteratively debugged session cannot estimate first-try reliability.

## Verify without a model

Use a [prepared checkout](development.md) with the Python environment active. The numerical check reads the snapshot, saved programs, browser readings and receipts. The geometry check additionally opens the figures in Chrome. The final command exercises the local copy of GitHub Pages, including the separate [file workspace](pages.md).

```sh
python -m tests.audit --live-archive docs/agent-runs/v3-20261218
python -m tests.audit --live-archive docs/agent-runs/v3-20261218 --geometry
python -m unittest tests.test_live_archive tests.test_live_meter tests.test_pages
npm run test:pages
```

The numerical audit is specific to these saved questions, tables and label formats. The geometry reference uses separate Python calculations with the same browser path sampler. Browser tests also check the selected source rows, the generated program, matching viewport metrics and independent offline downloads. These checks cannot certify arbitrary future model output. The [original gallery](interactive/), [scripted rehearsal](evaluation.md#three-turn-rehearsal) and [protected Worker](development.md#local-and-hosted-editions) are separate.
