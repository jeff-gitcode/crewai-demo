# Agent trace schema

One JSON file per agent session. The goal is deterministic replay: a reader must
be able to reconstruct the same browser journey without the agent.

## Top level

| Field | Required | Meaning |
| --- | --- | --- |
| `traceId` | yes | Stable id, also the results directory name. |
| `startTime` | yes | ISO-8601 timestamp of the first step. |
| `baseUrl` | no | Origin the steps assume. The runner falls back to `--base-url`. |
| `steps` | yes | Ordered tool calls, at least one. |
| `agent` | no | `{model, promptVersion, toolsVersion}` — what produced the trace. |
| `expectedOutcome` | no | One sentence stating what a correct run looks like. |
| `expected` | no | Runtime budgets: max console errors, failed requests, HTTP errors. |

`agent` and `expectedOutcome` are what let a replay report say *what changed*
when it starts failing. Without them the best you can report is "it broke".

## A step

```json
{
  "tool": "search_product",
  "args": {"keyword": "iphone"},
  "status": "ok",
  "expected": {"visibleText": "Results for iphone"},
  "screenshot": "step-1-search_product.png"
}
```

| Field | Required | Meaning |
| --- | --- | --- |
| `tool` | yes | Exact name the agent emitted. Drives registry lookup. |
| `args` | yes | Object, possibly empty. Everything needed to replay. |
| `status` | no | `ok` or `error` as captured. Default `ok`. |
| `error` | no | Message when `status` is `error`. |
| `expected` | no | Assertion hints for the replay, see below. |
| `screenshot` | no | Written by the runner, not by capture. |

Capture `status` honestly. A trace that drops failed steps replays a journey the
agent never completed, and it hides the branch you most need coverage on.

## The captured / expected split

Keep what happened separate from what should happen. Mixing them is how a
generated test ends up asserting the bug.

- `steps[].status`, `steps[].error`, `steps[].screenshot` are **captured**.
- `expectedOutcome`, `steps[].expected` are **declared** by a human or a spec.

When a replay fails, the captured fields tell you where it broke; the declared
fields tell you whether breaking there matters.

## `expected` shape

Keep it small and observable. Anything a screenshot can show, a locator can
assert:

```json
{
  "visibleText": "Order #1042 created",
  "urlContains": "/orders/1042",
  "locator": {"role": "cell", "name": "Total", "hasText": "$59.00"},
  "count": {"testid": "result-row", "min": 1}
}
```

Prefer `visibleText`, `urlContains`, and `count` — they survive refactors that
rename CSS classes. A trace pinned to `#div-3 > span:nth-child(2)` stops
replaying the first time someone changes the markup, and teaches the team to
distrust the suite.

The runner executes these; it does not merely document them. Supported keys are
`visibleText`, `urlContains`, `locator` (`{role, name, hasText}`), and `count`
(`{testid|role, min}`). A step that declares any other key is rejected with exit
2, because an assertion the runner quietly ignores is worse than no assertion:
it reads as verification in the report.

## Runtime budgets

Top-level `expected` caps what the browser is allowed to complain about while the
replay runs. It is separate from a step's `expected`, which asserts visible
output.

```json
{
  "traceId": "trace-001",
  "expected": {"consoleErrors": 0, "pageErrors": 0, "failedRequests": 0, "httpErrors": 0},
  "steps": [{"tool": "login", "args": {"user": "demo"}}]
}
```

Supported keys: `consoleErrors`, `pageErrors`, `failedRequests`, `httpErrors`.
Each is a non-negative integer; anything else is exit 2.

Counters are always recorded in `report.runtime` whether or not budgets exist.
Budget only decide whether exceeding them fails the run:

- no budget declared — faults are reported, the run can still pass;
- budget declared — exceeding it adds a failure with tool `runtime`, exit 1.

Leave budgets out when the app legitimately logs noise (a vendor 404, a noisy
dev warning) and say so; declare them when "the page is clean" is part of
working. Silence is not the same as health, and the report should say which one
you got.

## What the report records

| Block | Contents |
| --- | --- |
| `stepsDeclared` / `stepsExecuted` | never trust `status` before comparing these |
| `failures` | step exceptions, failed `expected` checks, budget breaches |
| `assertions` | `checked`, `failed`, and a per-check result list |
| `runtime` | the four counters, the declared budgets, and sample messages |
| `stepFaults` | faults keyed by step (`"1:search_product"`) or `navigation` |
| `integrity` | runner version, sha256 of trace and registry, screenshot sizes, `blankScreenshots` |
| `agent` / `expectedOutcome` | copied from the trace so a failing report explains what it was testing |

A report without a `runtime` block was produced by an older runner; regenerate it
rather than reading the green status.

## The agent tool manifest

The coverage gate needs to know what the agent can call today, which the trace
cannot tell it. Keep a small manifest next to the trace:

```json
{"tools": ["login", "search_product", "refund_order"]}
```

Either this object or a bare JSON list works. Regenerate it from the agent's tool
definitions when they change — a stale manifest reintroduces exactly the blind
spot the gate exists to catch.

## What must never be in a trace

- Passwords, API keys, session tokens, cookies.
- Real names, emails, addresses, or payment data. Use fixture accounts.
- Large binary payloads. Reference a file path instead.

If a captured argument contains a secret, replace it with a placeholder and
resolve the real value at replay time from the environment:

```json
{"tool": "login", "args": {"user": "demo", "password": "$DEMO_PASSWORD"}}
```

## Minimal valid trace

```json
{
  "traceId": "trace-001",
  "startTime": "2026-11-29T10:00:00Z",
  "baseUrl": "http://127.0.0.1:8000",
  "steps": [{"tool": "login", "args": {"user": "demo"}}]
}
```

## Invalid traces and why

| Trace | Problem |
| --- | --- |
| `{"traceId": "x", "steps": []}` | no steps; a replay of nothing always passes |
| `{"steps": [{"tool": "search"}]}` | missing `args`; replay has to guess the input |
| tool names with spaces or spaces preserved | registry key mismatch, silent skip |
| `{"steps": [{"tool": "e2e_test", "args": {}}]}` | one God-tool proves nothing and maps to nothing |
