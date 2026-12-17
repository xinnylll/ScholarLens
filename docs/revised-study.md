# ScholarLens · recorded follow-up, 18 December 2026

[Open the collaboration map](https://xinnylll.github.io/ScholarLens/#turn-2) · [Compare the revision](https://xinnylll.github.io/ScholarLens/#turn-3) · [Explore the independent question](https://xinnylll.github.io/ScholarLens/#turn-4) · [English navigation](https://xinnylll.github.io/ScholarLens/?lang=en#turn-2)

These pages replay generated JavaScript in isolated frames. The recorded questions, observations and programs stay in their original language. The Chinese and English guides draw their numbers from independently checked summaries. Each guide is bound to the exact study file. Switching language preserves the current frame and selection. A separate [file explorer](https://xinnylll.github.io/ScholarLens/#files) uses local rules. [Run the application locally](../README.md#run-it-locally) to ask new questions using a model.

## What changed after the first recording

The [original study](live-study.md) predates this experiment. Its [v3 Planner](../engine/prompts/planner.v3.md) named “group membership and bridge scores” in the instructions. The [v4 contract](../engine/prompts/planner.v4.md) now asks for the measurements justified by the task and supported by the operator catalog. The [Visualization agent](../engine/prompts/visualization.v4.md) receives general guidance on viewport fitting, entity names, secondary components, isolated items, compact keys and redundant category cues. The changes were made after recording v3. They cannot account for any original answer.

The [browser check](../engine/verify/metrics/footprint.mjs) identifies connected sets from the declared vertex and endpoint keys. It divides the area of the rectangle enclosing the largest set of visible glyphs by the visible SVG plot area. The rectangle includes internal empty space. For a free layout with complete, unique registrations on a common plot, it requests a repair below 30% if the largest set has at least eight vertices, more than half of all vertices and at least half of the edges. It avoids imposing this rule on fixed data axes, tied sets, partial coverage or raster surfaces. A declared label field enables a separate check for visible entity names. An overflowing key can also trigger repair. These are engineering checks, without a human readability threshold.

## Scope and provenance

* [Q1](https://xinnylll.github.io/ScholarLens/agent-runs/v4-20261218/q1.html) reuses the accepted v3 result and its selection byte for byte. The original data, audit, screenshots and HTML are unaltered. Three selected rows correspond to 2022, 2023 and 2024. There is no new request or charge recorded for Q1.
* [Q2](https://xinnylll.github.io/ScholarLens/agent-runs/v4-20261218/q2.html) runs the new prompts on that selection. The [independent audit](agent-runs/v4-20261218/q2.audit.json) ranks authors by distinct selected papers, breaking ties by author ID. Fifty authors are retained. The cutoff is eight papers. Another 18 authors had eight papers and fell outside the selected list. The network is induced on these 50 authors. Nine have no coauthor in the list, which says nothing about coauthors outside it.
* [Q3](https://xinnylll.github.io/ScholarLens/agent-runs/v4-20261218/q3.html) uses the accepted Q2 as its only parent. No new SQL ran. Both complete ordered tables, all computed fields, operator settings and row-level sources match exactly. [Inspect the audit](agent-runs/v4-20261218/q3.audit.json).
* [The separate question](https://xinnylll.github.io/ScholarLens/agent-runs/v4-20261218/q4.html) was [fixed in advance](../tests/intent-extra.json). It starts with the same open article snapshot, with no previous answer or selected rows. The agent received the question, schema and ordinary analysis context. Reference values were kept out of the request.

## Collaboration layout

[Original figure](https://xinnylll.github.io/ScholarLens/agent-runs/v3-20261218/q2.html) · [New figure](https://xinnylll.github.io/ScholarLens/agent-runs/v4-20261218/q2.html) · [Measurements](results/v4-geometry.json)

| Original capture | New capture |
| --- | --- |
| ![Original coauthorship map](agent-runs/v3-20261218/q2.png) | ![Revised coauthorship map](agent-runs/v4-20261218/q2.png) |

The screenshots use a 1,100 × 700 viewport. The following table uses separate initial frames in Chrome. Both versions were checked with the same independent measurement code. Values read from left to right, v3 → v4.

| Viewport | Component area | Author names | Horizontal overflow | Crossing pairs | Node–edge overlaps | Label–edge overlaps | Ambiguous length |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 900 × 560 | 6.1% → 58.9% | 0 → 3 | 33 px → 0 px | 129 → 102 | 25 → 15 | 0 → 2 | 7.90% → 8.20% |
| 390 × 844 | 5.4% → 66.3% | 0 → 2 | 0 px → 0 px | 129 → 94 | 26 → 12 | 0 → 3 | 15.61% → 4.37% |
| 1440 × 900 | 5.4% → 73.9% | 0 → 5 | 25 px → 0 px | 129 → 102 | 23 → 9 | 0 → 11 | 7.40% → 3.58% |

Both runs agree by author and pair ID on names, paper sets, communities, betweenness and weights. The largest component contains 32 authors and 73 of the 78 pairs. The other components and all isolates are preserved. The reread uses the checked dominant set, including the glyph radii. Label counts refer to distinct author names in the initial SVG, excluding controls and tooltips. Layout measurements depend on dimensions and fonts.

Node radius represents paper count. Outline width represents normalized unweighted betweenness. Edge width represents shared papers. Community detection uses paper counts as weights and a fixed Louvain seed of 42. The 19 numbered filters independently identify communities. Some colors are similar. Color alone is insufficient for identifying every group.

Search for **Zhutian Chen** and choose the author in the dropdown. The five highlighted cross-group ties reach four other groups. Ranking uses the number of directly reached groups followed by betweenness and author ID. This is a descriptive ranking within this network. Clicking a node directly selects its data row. The original caption overstates the click behavior because the host consumes mark clicks for selection. The tested dropdown performs the extra highlighting. Long IDs can be abbreviated by the host in tooltips. Full lists are available in the table and JSON.

The new initial view has no overlapping nodes or clipped labels at the three standard sizes. Its trade-offs include label–edge contacts and a higher ambiguous-length fraction at 900 × 560 (7.90% → 8.20%). Secondary components can still be small. At a separate 314 × 642 stress size one pair of nodes overlapped. At 314 × 691 the same recording showed zero overlapping pairs. The web reader reserves more height for narrow screens. No all-screen guarantee is implied.

## Same data, revised layout

[Inspect the ring](https://xinnylll.github.io/ScholarLens/agent-runs/v4-20261218/q3.html) · [Read the run and repair trace](agent-runs/v4-20261218/q3.json)

The Planner chose radial bundling on the measured hierarchy. In the accepted attempt the first 390 × 844 drawing occupied 28.95% of the plot by the bounding-box measure. The browser returned a repair request containing the observed dimensions. The model generated a new program that reached 65.39%. The archive includes both verification events and the intervening repair. The retained program matches the last Visualization response.

| Viewport | Names in original → new Q3 | Crossings in Q2 → Q3 | Node–edge overlaps in Q2 → Q3 | Ambiguity in Q2 → Q3 | Q3 ink / Q2 ink |
| --- | ---: | ---: | ---: | ---: | ---: |
| 900 × 560 | 0 → 9 | 102 → 277 | 15 → 0 | 8.20% → 12.56% | 2.848× |
| 390 × 844 | 0 → 4 | 94 → 277 | 12 → 0 | 4.37% → 29.51% | 3.439× |
| 1,440 × 900 | 0 → 9 | 102 → 277 | 9 → 0 | 3.58% → 8.82% | 2.950× |

The first comparison column is across releases. The remaining columns compare the two new layouts. The ring separates nodes from unrelated paths but adds crossings and shared path length. It also uses more rasterized ink. The mobile ambiguity is particularly high. These diagnostics do not establish that the ring is more readable. Use the group numbers to isolate the 28 cross-group pairs. For an individual tie, use **直线** (straight) and switch back with **捆绑** (bundled). All 78 path identities survive that round trip. Both endpoint communities were checked for every cross-group tie. There are no participants or task-time measurements in this study.

## Independent question

[Open the interactive result](https://xinnylll.github.io/ScholarLens/agent-runs/v4-20261218/q4.html) · [Inspect all ten groups](agent-runs/v4-20261218/q4.audit.json)

How concentrated are citations to papers published in 2022? Rank all 437 papers by their citation count at the snapshot date, breaking ties by ascending paper ID. End group *k* at rank ⌈437 *k* / 10⌉. Include papers with zero citations. The first 44 papers (10.07%) account for 5,329 of 13,554 citations (39.32%). These are cumulative counts for papers published in 2022. The citing papers may be from other years.

The model selected aligned bars with a common zero baseline. The independent calculation checks every ordered paper ID, group size, sum, share, cumulative percentage, visible caption and tooltip, and inverts the bar heights from the rendered axis. The ID list for each bar can be opened by click or keyboard. The smallest bar is shorter than one CSS pixel at some sizes. Tab and Enter provide a precise alternative. On narrow screens the numerical rows are dense.

This is one example outside the original sequence. The question specifies a ranking and grouping rule. It demonstrates a fresh computation and a different visual encoding within the same paper corpus. It provides no estimate of success on unseen datasets or vague instructions.

## Requests and failed attempts

The new study contains **43 requests** to the authorized 168hours gateway for `gpt-6.2-sol` across 9 attempts. Of these requests, 43 returned HTTP 200. The gateway reported **343,005 tokens**, with 0 requests missing usage. The three accepted attempts account for 12 requests and 89,011 reported tokens. All unsuccessful attempts remain in the totals. The gateway did not provide a monetary cost. The [original study](live-study.md) has its own ledger of 27 requests and 169,942 reported tokens.

The user authorized continuation beyond the default study limits. Each invocation retained the nine-call cap, the 46,000-token stop and the 360-second application clock. The service reports prompt and completion usage after responding. Any response that pushed the total over the limit was counted and the run was rejected. The separate protected review service was untouched.

| Question | Attempt | Code revision | Requests | Reported tokens | Seconds | Outcome |
| --- | ---: | --- | ---: | ---: | ---: | --- |
| Q2 | 1 | [4786405](https://github.com/xinnylll/ScholarLens/commit/4786405470943a16ea00ff144b669d20af015e20) | 5 | 48,447 | 287.6 | Counter loop rejected, repaired, over budget on review. |
| Q2 | 2 | [4786405](https://github.com/xinnylll/ScholarLens/commit/4786405470943a16ea00ff144b669d20af015e20) | 5 | 48,167 | 284.8 | Counter loop rejected, repaired, over budget on review. |
| Q2 | 3 | [db11119](https://github.com/xinnylll/ScholarLens/commit/db1111967cac16aa30463eb8aaf45647809754a6) | 4 | 30,895 | 143.0 | Accepted |
| Q3 | 1 | [db11119](https://github.com/xinnylll/ScholarLens/commit/db1111967cac16aa30463eb8aaf45647809754a6) | 6 | 53,723 | 332.5 | Library-call and area corrections, then a label-order mismatch. Over budget during repair. |
| Q3 | 2 | [0b50309](https://github.com/xinnylll/ScholarLens/commit/0b50309ade53b14037d92504e6675624cd3957ea) | 4 | 39,612 | 327.1 | Mobile area 26.5% at the last check, below 30%. |
| Q3 | 3 | [bd83fad](https://github.com/xinnylll/ScholarLens/commit/bd83fad2e2847375eae0d0b502afbd8021567da8) | 4 | 34,206 | 215.0 | Accepted |
| Q4 | 1 | [db11119](https://github.com/xinnylll/ScholarLens/commit/db1111967cac16aa30463eb8aaf45647809754a6) | 4 | 17,767 | 94.8 | Three read-only SQL authorizer refusals. The rejected statements were not retained. |
| Q4 | 2 | [0b50309](https://github.com/xinnylll/ScholarLens/commit/0b50309ade53b14037d92504e6675624cd3957ea) | 7 | 46,278 | 317.4 | Channel correction and two disallowed browser identifiers. Over budget on review. |
| Q4 | 3 | [bd83fad](https://github.com/xinnylll/ScholarLens/commit/bd83fad2e2847375eae0d0b502afbd8021567da8) | 4 | 23,910 | 131.4 | Accepted |

## Reproduce the checks

In a checkout with the locked dependencies, Python environment and Chrome available, run from the root. These checks make no provider requests.

```sh
python -m tests.audit --live-archive docs/agent-runs/v4-20261218 --geometry
python -m tests.recorded_sources docs/agent-runs/v4-20261218
python -m tests.recorded_geometry docs/agent-runs/v4-20261218
python -m unittest tests.test_revision_archive
npm run pages:check
npm run test:pages
```

[Source verification](../tests/recorded_sources.py) needs the referenced commits and reads Git objects without executing historical code. [Independent numerical checks](../tests/revision_audit.py) reconstruct the specific recorded tables and wording from the [frozen corpus](../data/snapshot.json). A new answer with different columns, wording or visual encodings needs a separate audit. The checks relate files, traces and request metadata. They do not authenticate the gateway’s underlying weights or constitute an independently signed provider receipt.

[Original v3 manifest](agent-runs/v3-20261218/manifest.json) · [New v4 manifest](agent-runs/v4-20261218/manifest.json) · [Request receipts](agent-runs/v4-20261218/receipts.json) · [Attempt history](agent-runs/v4-20261218/attempts.json) · [Protocol](intent-live.md) · [Engineering decisions](decisions.md)
