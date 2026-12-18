# Role handoffs and one post-fix repeat

The six [questions](../../tests/paired.json), [direct instruction](../../tests/direct.v1.md) and [score](paired.md) are frozen. This study is a regression check after inspecting failures, on a familiar dataset. Results cannot establish out-of-sample superiority. The [first](../../runs/paired-20261219/) and [complete second](../../runs/paired-20261219-r2/) ledgers stay immutable.

## Diagnosis and development boundary

On the second batch, re-executing the three failed legs’ original SQL against the checked snapshot gave the independent counts. The direct response used a composite JavaScript loop bound outside the accepted static subset. Keep that restriction in both arms. In the harness, wrong Planner metadata passed through to a late compilation error, and a different renderer used a host dependency absent from the plan. Earlier commits `52a896e` and `91cac79` added early types and source locations after scoring. Keep both. Exercise these paths with offline fixtures only.

## Incremental interfaces

- A typed correction can replace the individual invalid optional metadata field at the Planner boundary. The harness validates the full plan before asking the Analyst. Other plan errors retain the bounded retry. No invented interaction or automatic data transformation.
- After a runtime error located at an AST reference to a missing host library, offer the Planner only the verified, installed package candidates implicated at that line. It can approve the matching dependency or decline. No implicit injection, change of method, row, mark, query or JavaScript. Rebuild the IR and rerun the original browser checks after approval. A declined or ineligible repair stays with the renderer. No decision depends on the question, table, card, package name or chart type.
- Retain three repairs, nine requests and the existing per-run budgets. Limit dependency review to once per run. Log changes and function hashes. Test malicious or irrelevant choices, nonmatching lines, cancellation, stale state, changed scope, empty declarations and exact replay of the previous renderer. Never import evidence in the production pipeline.
- Keep the archived plan, SQL and JavaScript unchanged in diagnostics. Demonstrating a repair offline does not grant a pass in either batch. Run Python and browser regression tests, artifact verification and current-turn replay before collection.

## Frozen third batch

Use `paired-20261219-r3` for **one** new set of all twelve legs in the original order, serially alternating which arm goes first. Same 168hours endpoint, `gpt-6.2-sol` model ID, public snapshot, temperature 0.15, no seed, streaming, direct one-shot and ordinary application harness. Keep the original scoring code, browser settings, request caps and [interruption rule](paired-repeat.md). Stop before the next trial if a request fails at the provider. Keep each attempted leg, resume only from an unstarted leg, and freeze the release commit across the batch. No replacing a failure, selecting a best run, feeding the answers to a model or changing the code or rules after collection starts. The direct condition shares the same read-only SQL, host and policy, with no access to recovery tools.

Record the code revision, requested and returned model, all attempts and receipts. Compare final delivery and independent SQL correctness separately. Show pass status, repairs, latency, token use, missing usage and the direction of every discordant pair. Inspect each new failure. The starting point is the second full batch, where all requests succeeded at the transport layer. A new batch samples different completions. Keep the two original scores and any outage separate. Use `python -m scripts.paired --post-fix` to print the queue without a provider and `python -m tests.paired_score --post-fix --browser` for offline reproduction. Only the explicitly authorized operator uses `--execute`.
