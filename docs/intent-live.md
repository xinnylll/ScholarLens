# Metered study protocol

`npm run study:intent` uses scripted responses. `npm run study:intent -- --live` only prints this checklist. Neither route passes credentials to the simulated provider. Tests never select the paid route.

## Explicit execution

With a separately authorized provider, an operator can supply `SL_ENDPOINT` (an HTTPS OpenAI-compatible base ending in /v1), `SL_MODEL` and `OPENAI_API_KEY` privately in the parent environment. Verify the intended provider and model before enabling it. Keep the same study identifier across all three turns and retries. A new identifier starts a new budget and requires separate authorization. The example below incurs actual usage if credentials are present.

```sh
npm run study:intent -- --live --execute --study live-example --turn 1
```

Use the [fixed questions](../tests/intent-questions.json). Each invocation runs one full attempt through the same production agents, SQL engine, operators, retrieval, renderer and reviewer. Each attempt retains the application's internal repair loop, 9-request limit, 46,000-token stop and 360-second deadline. By default there are at most 3 full attempts per question and 30 provider requests for the study, including failed requests. Each new request reserves one file in the shared ledger before sending. Do not delete reservations. An interrupted reservation counts against the budget.

If the account owner explicitly renews authorization beyond those defaults, adding `--authorized-continuation` permits one additional invocation under the same application limits. It has no effect on future commands. Retain the original study label and all request receipts. Every continuation is identified in the attempt and request metadata. The option never starts a retry loop.

Setting `SL_CHAT_TRANSPORT=stream` requests server-sent events with final usage. It preserves the prompts, model and budgets. No automatic retry occurs. A truncated stream or missing usage interrupts the run. HTTP failures retain only a fixed error category when available.

Record the returned model identifier separately from the requested model. No raw HTTP headers, credentials, hidden reasoning or provider diagnostics are exported. A missing charge stays unknown. Token counts alone are not an invoice.

Results go to a fresh directory under `.local/intent/`. A rendered attempt must pass an independent audit before the next question can use it. The follow-up uses a real selection, and a layout revision must preserve all ordered data. Do not replace a missing step with a replay. Keep old recordings separate.
