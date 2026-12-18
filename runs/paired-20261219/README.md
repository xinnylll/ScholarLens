# Six questions · first execution

[Predeclared protocol](../../docs/plan/paired.md) · [Questions](../../tests/paired.json) · [Counts, references and timings](report.json) · [File hashes](manifest.json)

The first batch at `dd4d17d` contains all 12 allocated tasks. One returned a program. The next 11 requests, across both arms, returned HTTP 500 with an upstream error classification. No affected trial was retried or replaced. This is evidence of availability during the run. **There were zero complete pairs from which to judge relative answer quality.**

| Condition | End-to-end pass | HTTP 500 | Requests | Reported tokens | Missing usage |
|---|---:|---:|---:|---:|---:|
| Single response | 1/6 | 5 | 6 | 2,228 | 5 |
| Harness | 0/6 | 6 | 6 | unavailable | 6 |

The [one returned result](solo/direct/result.json) matched raw single-byline counts in all six years and passed the three browser probes again. All six harness trials failed before a Planner response was available. The zeros in aggregate token fields sum the **known** values only. The server did not report all usage or charges. Time medians in the JSON include very short error responses, so they cannot be used for a speed comparison.

The run directories use the public task names and contain a per-call receipt and a terminal status even on failure. HTTP response bodies and authentication data are excluded. Run `python -m tests.paired_score --browser` for the offline recount, repeat SQL and browser checks.
