# Deferred live study checklist

The current authorization is mock only. Both alternatives appeared in the request. The CLI's `--live` option prints this checklist and exits before any provider lookup. No provider request, live recording or new gallery is authorized by this command.

Run the offline rehearsal and its independent audit from the repository root with the project environment active.

```sh
npm run build
npm run study:intent
python -X utf8 -m tests.audit --intent
npm run study:intent -- --live
```

For a future separately authorized paid run, the acceptance command is reserved as `npm run study:intent -- --live`. Before enabling execution, authorize the provider endpoint, enforce a single global counter across questions and retries (at most 30 provider requests, at most three attempts per question), and preserve the original per-run budget and cancellation rules. Never print credentials, HTTP headers or raw provider diagnostics.

Use the unchanged questions from [the study inputs](../tests/intent-questions.json). Capture browser-bound selection events and every attempt. Keep the gallery isolated from the working set. Validate all displayed claims against the gzip and the renderer, then produce a separately versioned gallery only for audited live results. Do not relabel the mock files as a real agent evaluation.
