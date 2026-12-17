# ScholarLens

**Ask a research question, select evidence in the figure, then revise the view without changing the data.** ScholarLens is a multi-agent visualization workbench for WHALES Lab Project 1.

**[Open the interactive agent session](https://xinnylll.github.io/ScholarLens/)** · [Study and audit](docs/live-study.md) · [System diagram](docs/figures/scholarlens-option-a.pdf) · [Original demo video](docs/ScholarLens-Demo.mp4)

## Follow one conversation

1. [Ask](https://xinnylll.github.io/ScholarLens/#turn-1) whether cross-institution collaboration changed beyond sampling uncertainty. Inspect the annual counts and the interval for the difference.
2. [Follow up](https://xinnylll.github.io/ScholarLens/#turn-2) on the three selected years. Trace author groups and bridge scores to the underlying publications.
3. [Revise](https://xinnylll.github.io/ScholarLens/#turn-3) the layout. Inspect the measured trade-offs on the same authors, ties and weights.

The public page replays a recorded `gpt-6.2-sol` session. Select a mark to inspect its source row. **Data & SQL**, **Code** and **Activity** expose the computation, generated program and repair history. New questions run in the local app. The static page makes no model calls.

## How it works

| Stage | What to inspect |
| --- | --- |
| [Planner](engine/prompts/planner.v4.md) | The data profile narrows the [technique cards](engine/vis/techniques/). The Planner compares alternatives and declares the encodings, measures and interactions. |
| [Analyst](engine/prompts/analyst.v4.md) | Read-only SQL selects the data. The host runs [statistical and graph operators](engine/compute/) with row-level provenance. |
| [Visualization](engine/prompts/visualization.v4.md) | The model generates JavaScript for the selected design. The agent and [syntax checker](scripts/js-policy.mjs) share the [renderer restrictions](engine/renderer-policy.json). |
| [Verifier](scripts/preflight.mjs) and [Reviewer](engine/prompts/reviewer.v4.md) | Chrome checks marks, encodings, interactions and layout at three sizes. An undersized dominant component can trigger a new rendering. The Reviewer can request a repair. |
| [Follow-up](engine/agents.py) | Selected row indices constrain new queries. A layout-only change reuses the prior tables. |

The v4 prompts were written after the [v3 study](docs/live-study.md). The [follow-up study](docs/revised-study.md) reran the two dependent layouts and an independent question. They generalize the measurement instructions and request legible names, viewport fitting and compact keys. The article workflow keeps replay separate from fresh questions. The [pinned OpenAlex snapshot](data/snapshot.json) contains 2,601 TVCG articles from 2019–2024. [Evaluation](docs/evaluation.md) covers measurements, failed attempts and limits.

## Run it locally

Use Python 3.11+, Node 22.12+, npm and Chrome. From the repository root run `.\run.cmd` on Windows or `./run.sh` on macOS and Linux. Open [the local app](http://127.0.0.1:8765). The original local gallery works without a key. For fresh questions, [configure the provider on the server](docs/development.md#enable-fresh-questions).

With the project environment active, independently check the new recording without a provider.

```sh
python -m tests.audit --live-archive docs/agent-runs/v3-20261218
```

## Other ways to use ScholarLens

- [Explore a CSV, Excel or JSON file](https://xinnylll.github.io/ScholarLens/#files) with the separate rule-based browser tool. Files stay in the tab. [File limits and privacy](docs/pages.md)
- The protected review service is a separate **Worker implementation** with its own model access and quotas. [Architecture and local mock comparison](docs/development.md#local-and-hosted-editions)
- [Developer guide](docs/development.md) · [Chinese walkthrough](docs/interview-zh.md) · [Research and attribution](docs/development.md#research-and-attribution) · [Third-party notices](docs/third-party.md)
