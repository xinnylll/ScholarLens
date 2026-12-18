# ScholarLens

**Ask a research question, select evidence in the figure, then revise the view without changing the data.** ScholarLens is a multi-agent visualization workbench for WHALES Lab Project 1.

**[Open the interactive agent session](https://xinnylll.github.io/ScholarLens/)** · [English guide](https://xinnylll.github.io/ScholarLens/?lang=en#turn-2) · [Study and audit](docs/revised-study.md) · [System diagram](docs/figures/scholarlens-option-a.pdf) · [Original demo video](docs/ScholarLens-Demo.mp4)

## Follow one conversation

1. [Ask](https://xinnylll.github.io/ScholarLens/#turn-1) whether cross-institution collaboration changed beyond sampling uncertainty. Inspect the annual counts and the interval for the difference.
2. [Follow up](https://xinnylll.github.io/ScholarLens/#turn-2) on the three selected years. Choose an author in the dropdown to trace links across communities. Click a node to inspect its row.
3. [Revise](https://xinnylll.github.io/ScholarLens/#turn-3) the layout. Inspect the measured trade-offs on the same authors, ties and weights.

**[Try a different question](https://xinnylll.github.io/ScholarLens/#turn-4)** · How concentrated are citations to papers published in 2022? Open any bar to check its ranked paper IDs. This independent run starts with no earlier result or selection.

The public page replays real `gpt-6.2-sol` results. It starts in Chinese to match the original figures. Choose **English** for English navigation and reading notes. Select a mark to inspect its source row. **Data & SQL**, **Code** and **Activity** expose the computation, generated program and repair history. For new questions about the article corpus, run the local app. Replaying a study makes no model calls.

**[Use your own CSV, Excel or JSON file](https://xinnylll.github.io/ScholarLens/#files)** · Analyze locally in the tab. The [file agents](https://xinnylll.github.io/ScholarLens/#live) currently offer a field-summary preview and three real interactive runs. The separate model service is private. [What runs where](docs/file-agents.md)

[Penguin body mass](https://xinnylll.github.io/ScholarLens/#file-run/csv) · [Atmospheric CO₂](https://xinnylll.github.io/ScholarLens/#file-run/xlsx) · [Social network](https://xinnylll.github.io/ScholarLens/#file-run/json)

## How it works

| Stage | What to inspect |
| --- | --- |
| [Planner](engine/prompts/planner.v4.md) | The data profile narrows the [technique cards](engine/vis/techniques/). The Planner compares alternatives and declares the encodings, measures and interactions. |
| [Analyst](engine/prompts/analyst.v4.md) | Read-only SQL selects the data. The host runs [statistical and graph operators](engine/compute/) with row-level provenance. |
| [Visualization](engine/prompts/visualization.v4.md) | The model generates JavaScript for the selected design. The agent and [syntax checker](scripts/js-policy.mjs) share the [renderer restrictions](engine/renderer-policy.json). |
| [Verifier](scripts/preflight.mjs) and [Reviewer](engine/prompts/reviewer.v4.md) | Chrome checks marks, encodings, interactions and layout at three sizes. An undersized dominant component can trigger a new rendering. The Reviewer can request a repair. |
| [Follow-up](engine/agents.py) | Selected row indices constrain new queries. A layout-only change reuses the prior tables. |

The [file analysis service](service/worker.mjs) is a separate four-role workflow for explicitly authorized file questions. It uses typed calculations and constrained visual specifications with browser-side row inspection. The [public records](docs/file-runs/sol-v1/manifest.json) include all four roles. The [service plan](docs/plan/sol-files.md) describes disclosure and verification.

The [follow-up study](docs/revised-study.md) inherits Q1 unchanged from the [v3 study](docs/live-study.md). Q2, Q3 and the independent question use v4, recorded across several revisions. At 900 × 560, the main component in Q2 went from 6.1% to 58.9% of the SVG plot by [bounding-box area](docs/results/v4-geometry.json). Q3 shows nine names at this size. Its ring layout has fewer node–edge overlaps and more crossings.

The article workflow keeps replay separate from fresh questions. The [pinned OpenAlex snapshot](data/snapshot.json) contains 2,601 TVCG articles from 2019–2024. [Evaluation](docs/evaluation.md) covers measurements, failed attempts and limits.

## Run it locally

Use Python 3.11+, Node 22.12+, npm and Chrome. From the repository root run `.\run.cmd` on Windows or `./run.sh` on macOS and Linux. Open [the local app](http://127.0.0.1:8765). The original local gallery works without a key. For fresh questions, [configure the provider on the server](docs/development.md#enable-fresh-questions).

With the project environment active, independently check the new recording without a provider.

```sh
python -m tests.audit --live-archive docs/agent-runs/v4-20261218 --geometry
```

## Other ways to use ScholarLens

- [Explore a CSV, Excel or JSON file](https://xinnylll.github.io/ScholarLens/#files) with the separate rule-based browser tool. Files stay in the tab. [File limits and privacy](docs/pages.md)
- The protected review service is a separate **Worker implementation** with its own model access and quotas. [Architecture and local mock comparison](docs/development.md#local-and-hosted-editions)
- [Developer guide](docs/development.md) · [Chinese walkthrough](docs/interview-zh.md) · [Research and attribution](docs/development.md#research-and-attribution) · [Third-party notices](docs/third-party.md)
