# Run evidence

## Historical live baseline

[baseline.json](baseline.json) indexes the original [v3](../docs/agent-runs/v3-20261218/) and [v4](../docs/agent-runs/v4-20261218/) records. The ledger includes both successful and failed attempts, local repair requests, HTTP statuses, elapsed times, token counts and digests. Q1 is inherited once. Q4 is independent. Missing usage and cost remain unknown. The compressed public corpus is pinned by its SHA-256.

| Study | Original analysis and code | Independent calculation | Interactive download |
| --- | --- | --- | --- |
| Yearly estimates and intervals | [Q1](../docs/agent-runs/v4-20261218/q1.json) | [Audit](../docs/agent-runs/v4-20261218/q1.audit.json) | [HTML](../docs/agent-runs/v4-20261218/q1.html) |
| Collaboration layout | [Q2](../docs/agent-runs/v4-20261218/q2.json) | [Audit](../docs/agent-runs/v4-20261218/q2.audit.json) | [HTML](../docs/agent-runs/v4-20261218/q2.html) |
| Same people and ties, revised layout | [Q3](../docs/agent-runs/v4-20261218/q3.json) | [Audit](../docs/agent-runs/v4-20261218/q3.audit.json) | [HTML](../docs/agent-runs/v4-20261218/q3.html) |
| Independent citation question | [Q4](../docs/agent-runs/v4-20261218/q4.json) | [Audit](../docs/agent-runs/v4-20261218/q4.audit.json) | [HTML](../docs/agent-runs/v4-20261218/q4.html) |

Run `python -m scripts.index_runs` for the integrity check. With Chrome installed, run `python -m tests.audit --live-archive docs/agent-runs/v4-20261218 --geometry`. In a full Git checkout, `python -m tests.recorded_sources docs/agent-runs/v4-20261218` verifies the source revisions and prompt digests. Replaying any result makes zero model requests. Old records describe the code used at recording time.
