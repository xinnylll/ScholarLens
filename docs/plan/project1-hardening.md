# Project 1 incremental delivery

The budget is ten hours from 2026-12-18 15:34 UTC. Baseline is `6e57a82` on `codex/scholarlens-p0`. Video, diagram, original evidence, public archives and the independent review service are out of scope. The deliverable is the research application. File analysis is a separate mode.

## Inventory before editing

The verified OpenAlex CC0 snapshot has 2,601 articles matching DOI prefix 10.1109/tvcg. in 2019–2024, 6,493 authors, 11,913 authorship rows, 14,410 affiliation rows and 143,054 reference rows. The last count includes references outside the subset. See `data/snapshot.json` and `engine/data.py`. Its compressed SHA-256 is 82afdee63308041cdf5919004b4da8ef63f073fae42002e83d3461fd55710092.

| Module | Decision | Reason and boundary |
| --- | --- | --- |
| Snapshot, `data.prepare`, SQL authorizer, `engine/compute` | Keep | Reuse source sanitization, read-only execution, NetworkX, statistical operators and lineage. Do not run model Python in the host. |
| `engine/vis`, registry, vendor scripts | Keep | Retrieval offers alternatives. The model can propose a design absent from the cards. No new chart selection branches. |
| `engine/agents.py` and prompts | Extend | Retain orchestration, role calls, reuse mode and budgets. Separate profiling, preparation, execution and publication interfaces. Use small, located edits on a repair. |
| `engine/chat.py` and requests | Extend | The project uses Chat Completions HTTP with requests, without an official vendor SDK. Add checked function calls and streaming deltas on that transport. |
| `engine/frame.py`, `surface.js`, TS parser | Keep and extend | Preserve sandbox, CSP and row binding. Use host controls that work for any registered marks. |
| `scripts/preflight.mjs`, `inspect-frame.mjs`, `engine/verify` | Extend | Measure existing signals, add schema to observation checks. Only safety, executability and data fidelity block publication. |
| `engine/server.py` and SQLite | Extend | Retain POST SSE, history and cancellation. Stream real artifacts and bound model context. |
| `src/main.tsx`, `Figure`, `Inspect`, `Review`, `pages/Recorded` | Extend | Keep the research canvas, selection bridge and existing views. Surface matched comparisons, filters and a compact inspection drawer. |
| `scripts/intent_live.py`, `tests/*audit*`, `docs/agent-runs` | Keep and extend | Preserve metering and byte-identical previous releases. Make failures and repairs auditable under `runs/`. |
| `engine/files`, `service` and old Worker | Keep separate | Label rule-based analysis as an offline demo. Never retrieve saved answers for a new request. |

## Order and acceptance

1. Index and audit the actual recorded runs, including failed requests and inherited results. Verify source hashes, browser measurements and matched inputs before changing rendering.
2. Enable a simultaneous, interactive comparison on the same tables. Compare measurable trade-offs for equivalent viewports. Exercise selection, hover, filtering and layout changes in Chrome. Keep the immutable programs untouched.
3. Define checked contracts for steps using the existing Pydantic dependency. Compare actual browser signals to declared fields, marks and channels. Distinguish advisory findings from failures. Report locations and repair only affected code or SQL up to three rounds.
4. Expose role tools via the existing transport. Shape context as a fixed prefix and appended artifacts. Keep large data out of calls. Stream evidence from actual steps to the local workbench. Avoid any product path keyed to a study question.
5. Exercise the updated system on the public corpus with the authorized provider. Keep attempts, failures, usage, model names, unknown costs and verification evidence. Never send private upload rows. Automated suites use recordings or test doubles.
6. After required capabilities pass, report time medians and attempt a small matched direct-model comparison if the time budget allows. Finish with the README and precise limitations.

For each commit run Python discovery and the core browser suite, plus tests of the changed boundary. Browser plugin not available. Use the repository Playwright scripts. The flow under test is the research entry → a question or saved run → select, filter and change layout → inspect matching rows and compare the revision. Include desktop and mobile checks. Revert a feature independently with its commit and corresponding generated assets. A failed or cancelled result never becomes a new answer.
