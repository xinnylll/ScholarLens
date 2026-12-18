# Six questions · one complete repeat

[First execution](../paired-20261219/) · [Registered repeat](../../docs/plan/paired-repeat.md) · [Questions](../../tests/paired.json) · [Full report](report.json) · [File hashes](manifest.json)

After a separate [catalog check](../availability-20261219/h1/receipts/01.json), we ran all 12 legs once on revision `9c4a785` using the same `gpt-6.2-sol` endpoint and frozen scoring rules. Every request returned HTTP 200. A pass requires an accepted artifact, exact independent counts and the specified visual and interaction checks at all three sizes. This batch includes all outcomes before subsequent engineering fixes. No failed answer has been replaced or scored again with new code.

| Question | Single response | Harness |
|---|---|---|
| Single-byline papers | [Pass](solo/direct/result.json) | [Pass](solo/harness/result.json) |
| Top primary topics | [Loop rejected](topics/direct/attempt.json) | [Pass](topics/harness/result.json) |
| Participating countries | [Pass](countries/direct/result.json) | [Pass](countries/harness/result.json) |
| Within-collection citations | [Pass](internal/direct/result.json) | [Plan type error](internal/harness/trace.json) |
| Reference list lengths | [Pass](bibliography/direct/result.json) | [Missing library](bibliography/harness/trace.json) |
| Distinct publication years | [Pass](careers/direct/result.json) | [Pass](careers/harness/result.json) |

| Condition | Passed | Requests | Reported tokens | Median wall time, six trials |
|---|---:|---:|---:|---:|
| Single response | 5/6 | 6 | 14,923 | 26.36 s |
| Harness | 4/6 | 24 | 115,032 | 63.51 s |

The harness passed one fewer task. Its interaction contract reached compilation as an object where the renderer expected a list. Three repair slots were consumed by identical validation attempts without asking the model to change the plan. On the reference-length question the design requested no libraries but the program called D3. Three model patch attempts did not yield a usable program. The direct topic answer failed the conservative static loop policy on line 5. That failure does not establish an incorrect count.

This small comparison concerns six constrained count tables from one corpus. It does not establish a general advantage for either approach or isolate the effects of any one component. Costs were unavailable. The two batches are reported separately because the first had no complete pairs. The nine accepted artifacts have been run again through SQL and Chrome using `python -m tests.paired_score --repeat --browser`, without model calls.
