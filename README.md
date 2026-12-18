# ScholarLens

**Ask a research question, inspect the rows behind a mark, then revise the figure on the same data.** A multi-agent web workbench for WHALES Lab Project 1.

**[Watch the demo · 4:40](https://youtu.be/3oGM9F1-KDo)** · **[Explore the three runs](https://xinnylll.github.io/ScholarLens/?lang=en#v5-1)** · [Compare layouts](https://xinnylll.github.io/ScholarLens/?lang=en#v5-compare-3) · [Figure 1](docs/figures/ScholarLens-Figure-1.png) · [Run locally](#quickstart) · [中文演示](docs/interview-zh.md)

[![Four agents plan, compute, render and verify an analysis. Selecting 2022–2024 leads to a coauthorship network and an edge-bundled view of the same ties.](docs/figures/ScholarLens-Figure-1.png)](docs/figures/ScholarLens-Figure-1.png)

**Figure 1.** The user selects 2022–2024 in the annual collaboration chart and asks for a coauthorship network. A follow-up changes the layout while keeping all 50 authors and 78 ties. [Inspect the recorded runs and audits](runs/v5-20261219/).

## How it works

The local app runs the agents. GitHub Pages replays their interactive results without model calls. The separate [CSV, Excel and JSON explorer](https://xinnylll.github.io/ScholarLens/#files) is a rule-based **无 key 离线演示**. Files stay in the tab.

| Layer | What happens |
|---|---|
| [Agent loop](engine/agents.py) | The Planner interprets the profile and compares designs. The Analyst selects and prepares data. Visualization writes JavaScript. The Reviewer checks claims. The harness coordinates tools, artifacts and repairs. |
| [Execution](engine/compute/) | Read-only SQLite executes generated queries. An isolated Python process runs statistics and graph algorithms with row provenance. Chrome checks three viewport sizes. |
| [Figure host](engine/frame.py) | A sandboxed iframe receives rows, dimensions and verified libraries. Each mark binds to a table and row index. Picking it updates the table and linked views. |

## Follow the evidence

The [OpenAlex CC0 snapshot](data/snapshot.json) covers 2,601 IEEE TVCG articles from 2019–2024 and 6,493 authors. [Data notes](docs/development.md#data-and-limits) explain selection, preprocessing and missing affiliations.

1. **[Estimate a change](https://xinnylll.github.io/ScholarLens/#v5-1).** Hover over annual collaboration shares and Wilson intervals. The 2024 minus 2019 change is −2.39 percentage points. Its 95% Newcombe interval includes zero.
2. **[Follow the selection](https://xinnylll.github.io/ScholarLens/#v5-2).** The three highlighted years, 2022–2024, define a force-directed network of 50 authors and 78 ties. Select a community or inspect a link’s papers.
3. **[Revise the layout](https://xinnylll.github.io/ScholarLens/#v5-compare-3).** Drag the divider, pick an author in either pane and focus a community in the radial bundle. Both views use identical rows, weights and communities.

At 900 × 560, node obstructions fell from 14 to zero, while crossings rose from 120 to 277. Across ten community selections, [highlighted link occurrences](docs/results/v5-interactions.json) fell from 106 to 56, retaining all 28 distinct cross-community ties. The revision isolates these ties through both layout and interaction. Human reading speed was not measured.

## Quickstart

Install Python 3.11+, Node.js 22.12+, npm and Chrome. Clone the study branch explicitly.

```sh
git clone --branch codex/scholarlens-p0 https://github.com/xinnylll/ScholarLens.git
cd ScholarLens
```

Run `.\run.cmd` on Windows or `./run.sh` on macOS and Linux. The launcher installs [Python](requirements.txt) and [Node](package-lock.json) dependencies and builds the client. Open [127.0.0.1:8765](http://127.0.0.1:8765). Recordings need no key.

For **new questions**, [configure a provider on the server](docs/development.md#enable-fresh-questions) before launch. Choose **New** and ask “Which topics had the most papers in 2021?” Filter or select a row, then ask “Show the ten most cited papers for this topic.” SSE streams stages, sample rows and checks. The inspector holds SQL, code and repair history.

### Revising a figure

With a provider configured, open a result and type a change below it. For example, “Keep the rows and intervals. Highlight one category and put its measured value beside it.” Specify the category in the question. Local v6 lets the Planner choose a bounded edit of the prior source, a new renderer on the same rows, or a fresh calculation. Small edits keep the original tables, bindings and expected counts. Explicit highlighting tests the requested color against the exact target set. Ordinary category colors still have to distinguish all groups. If three automatic repairs fail, the previous figure and the draft remain available. The user can submit another question.

The three published studies used v5. They remain archived under their original prompts and source hashes. [Edit contract and tests](docs/plan/follow-up-edits.md)

## How a result is checked

- The Planner can clarify, query or reuse. Profiling retrieves candidates from [33 technique cards](engine/vis/techniques/). The model chooses the method and libraries or proposes another design. Recordings and audit answers stay out of prompts.
- Each role calls a named function with JSON Schema through the existing [Chat Completions client](engine/chat.py). Results follow stable instructions. Large tables stay on disk. Context gets identifiers, headers and samples. Follow-ups can query `prev_` and `picked_` tables.
- The [gate](engine/gates.py) compares fields, visible marks and channels with runtime errors, coverage, nulls and browser measurements. It returns `pass`, `soft_optimize` or `must_fix`. Readability advice is optional. Safety, execution and data failures block delivery. A single metadata error can return to the Planner for a field correction. A missing verified library may be added only with Planner approval. Up to three repairs share run limits of nine requests, 360 seconds and 46,000 tokens checked after replies.

## Evidence and limits

The [v5 ledger](runs/v5-20261219/) records three deliveries and two failures across three revisions using 168hours’ `gpt-6.2-sol`. The 20 requests reported 157,201 tokens. The [first six-question batch](docs/evaluation.md#six-other-questions) had 11 gateway errors and no complete pairs. The [second batch](runs/paired-20261219-r2/) scored **5/6 direct, 4/6 harness**. After changes to Planner corrections and library selection, [both passed 5/6](runs/paired-20261219-r3/). The harness used 6.41 times the tokens. The two recovered tasks needed no retries. The later data dictionary clarification has only been tested offline.

| Median seconds per delivered turn | Profile | Plan | Prepare | Compute | Generate view | Verify | Deliver | Wall |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [Measured timings](runs/v5-20261219/manifest.json) | 0.019 | 21.89 | 17.55 | 0.37 | 80.12 | 3.15 | 6.94 | 112.74 |

Three observations per stage, two for compute because the revision reused its inputs. Stage medians do not sum to the median total.

After setup, run `.\run.cmd test` or `./run.sh test`. With `.venv` active, use `python -m scripts.release_contract` for hashes, `python -m tests.replay_contract` for the current harness with recorded function replies and `npm run test:verified` for interactions. [Full reproduction guide](docs/evaluation.md#offline-reproduction)

**Limits**

Python tools and local libraries require registration. DashScope and compatible endpoints are configurable. This study used one gateway on Windows with Chrome. Native Linux and macOS runs remain unverified. The review site uses a [separate Worker implementation](docs/development.md#local-and-hosted-editions). The [file-agent service](docs/file-agents.md) remains private.

[Module inventory](docs/plan/project1-hardening.md) · [Decisions and rollback](docs/decisions.md) · [Developer guide](docs/development.md) · [Previous study](docs/revised-study.md) · [Independent question](https://xinnylll.github.io/ScholarLens/#turn-4) · [Third-party notices](docs/third-party.md)
