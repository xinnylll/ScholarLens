# Metered study protocol

`npm run study:intent` uses scripted responses. `npm run study:intent -- --live` only prints this checklist. Neither route passes credentials to the simulated provider. Tests never select the paid route.

## Reproduce the accepted runs without a provider

Activate the environment described in the [setup guide](../README.md#quickstart). The current archived [three-turn study](../runs/v5-20261219/) uses `gpt-6.2-sol`, streaming responses and checked function calls. The following checks read the archived outputs. The second command feeds their exact function arguments back through the current selection, SQL, operator, browser and verification layers with HTTP disabled.

```sh
python -m scripts.release_contract
python -m tests.replay_contract
python -m tests.recorded_sources runs/v5-20261219
```

The last command requires the historical Git commits. A downloaded ZIP can run the first two without Git history. Each receipt is tied to the original commit and prompt digest. The current planner schema and renderer diagnostics were revised later. These checks do not request or predict another response from the provider.

## Explicit execution

With a separately authorized provider, an operator can supply `SL_PROVIDER=openai`, `SL_TOOL_MODE=functions`, `SL_ENDPOINT` (an HTTPS OpenAI-compatible base ending in /v1), `SL_MODEL` and `OPENAI_API_KEY` privately in the parent environment. Verify the intended provider and model before enabling it. Keep the same study identifier across all three turns and retries. A new identifier starts a new budget and requires separate authorization. The example below incurs actual usage if credentials are present.

```sh
npm run study:intent -- --live --execute --study live-example --turn 1
```

Use the [fixed questions](../tests/intent-questions.json). Each invocation runs one full attempt through the same production agents, SQL engine, operators, retrieval, renderer and reviewer. Each attempt retains the application's internal repair loop, 9-request limit, 46,000-token stop and 360-second deadline. By default there are at most 3 full attempts per question and 30 provider requests for the study, including failed requests. Each new request reserves one file in the shared ledger before sending. Do not delete reservations. An interrupted reservation counts against the budget.

If the account owner explicitly renews authorization beyond those defaults, adding `--authorized-continuation` permits one additional invocation under the same application limits. It has no effect on future commands. Retain the original study label and all request receipts. Every continuation is identified in the attempt and request metadata. The option never starts a retry loop.

Setting `SL_CHAT_TRANSPORT=stream` requests server-sent events with final usage. It preserves the prompts, model and budgets. No automatic retry occurs. A truncated stream or missing usage interrupts the run. HTTP failures retain only a fixed error category when available.

Record the returned model identifier separately from the requested model. No raw HTTP headers, credentials, hidden reasoning or provider diagnostics are exported. A missing charge stays unknown. Token counts alone are not an invoice.

Results go to a fresh directory under `.local/intent/`. A rendered attempt must pass an independent audit before the next question can use it. The follow-up uses a real selection, and a layout revision must preserve all ordered data. Do not replace a missing step with a replay. Keep old recordings separate.

## Audit a fresh v5 candidate

In a separate process without provider settings, inspect the original model reply and the display. This example targets the first attempt of the first turn.

```sh
python -m tests.contract_audit .local/intent/live-example 1 1 --capture --accept
```

The last two arguments before the flags are the turn and attempt numbers. The audit is specific to the published schema, tool receipts, supported marks and names. A new valid program can have different fields or semantics. Write and review an independent check for that output before using it as a parent. Keep failed attempts. Never revise a model answer by hand. `scripts.release_contract` verifies a fixed edition by default. Its write option is a release operation bound to the original input directories.

## Historical v3 checks

The [published session](live-study.md) can be checked without sending a prompt. From the repository root, with the project environment active, run

```sh
python -m tests.audit --live-archive docs/agent-runs/v3-20261218 --geometry
```

The original v3 source tree used the command below for a fresh v3 study. The capture and audit read local files and require Chrome. Run this step in a process without provider settings.

```sh
python -m tests.live_audit --study live-example --turn 1 --attempt 1 --capture --accept
```

The audit compares source IDs, numeric results, the saved model receipts and the displayed marks. It accepts a result only when all checks pass. Its display checks target the published study's schema and labels. If a fresh provider produces a different valid analysis or program, review the new evidence and its independent checks before accepting it. Never change a recorded output to make a check pass. The next turn reads the previously accepted version. Repeat for the next question, preserving all attempts.

The [packager](../scripts/release_intent.py) writes a fresh version under `docs/agent-runs/`. It checks the receipts and original render output before export. Packaging does not change the public entry or push files. A different public session also needs a matching guide, reader checks and a new build. Keep all older versions intact.

## Historical v4 follow-up from an accepted selection

The opt-in follow-up protocol can start from a verified first turn. Run `python -m scripts.fork_intent --from-release v3-20261218 --study live-example-followup` offline. It validates the entire original archive, copies only the first study and audit byte-for-byte, and records the manifest and selection fingerprints in a fresh directory. This step does not create provider receipts. It refuses an existing study directory. Historical charges stay in the original ledger.

For the new study use the same authorized invocation with the new label and turn 2. Independently verify the result before turn 3. Slot 4 contains [a separate question](../tests/intent-extra.json) about citation concentration. It can run alone, shares the new ledger and never receives a parent, earlier tables or a selection. The ordinary three-question mock study remains unchanged. All questions are fixed before execution. No reference answer is supplied to the agents.

### Accept and publish a verified follow-up

Use the matching audit for the [published follow-up](revised-study.md). The example commands below are offline. Substitute the study directory and observed attempt number only after inspecting the browser result. `--capture` opens the generated frame in an isolated browser. To preserve artifacts, accept a result once. If another model returns different columns, mappings or wording, develop an independent audit for that evidence before acceptance.

```sh
python -m tests.revision_audit --study live-example-followup --turn 2 --attempt 3 --capture
python -m tests.revision_audit --study live-example-followup --turn 2 --attempt 3 --accept
```

Accept the verified second result before the dependent third turn. Apply the same checks to the standalone question. Keep the previous release in the same parent directory. In a clone with the referenced commits, `python -m scripts.release_revision --study live-example-followup --release v6-20270101` packages an unused release name after checking the source, parent, receipts, final programs, display records and summaries. It refuses an existing destination. The sample name does not identify a published release.
