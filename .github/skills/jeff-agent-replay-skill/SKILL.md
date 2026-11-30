---
name: jeff-agent-replay-skill
description: Use when an AI agent's tool calls must be replayed and verified in a real browser, when a recorded agent session should become a Playwright test, or when an agent needs deterministic regression coverage across model, prompt, or code changes. Covers capturing a tool-call trace, mapping each tool to a Playwright action, running the replay with per-step evidence, and deciding whether the result actually proves anything. Also use when a replay suite passes but you suspect it proves nothing, when the agent gained a tool that no trace covers, when a new agent tool silently skips its replay step, when screenshots exist but nothing validates them, or when someone asks to "turn this agent run into a test", "replay the trace", "verify the agent still works", or "make agent sessions testable".
---

# Jeff Agent Replay Skill

Turn an agent's recorded tool calls into a deterministic browser check that fails
when the claim is false.

The deliverable is not "a replay that passed". It is a replay whose failure mode
is obvious, whose coverage is stated, and which tells you exactly which tool call
it could not reproduce.

## When to use

- An agent session must be re-proved after a model, prompt, or tool change.
- A trace exists but nothing replays it.
- A replay suite is green and you need to know whether that means anything.
- A recorded session should become a permanent Playwright regression test.
- A new agent tool was added and nobody updated its replay mapping.
- A CI suite is green and you need to know whether it covers the tools the agent
  exposes today, or whether the page was throwing errors the whole time.

Do not use it for behavior a unit or API test can prove. Replaying a tool call
that only touches a database is a slow way to write a query. Reach for the
browser only for what the browser alone can observe: rendered output, navigation,
downloads, storage, console and network faults, visual layout.

## The four artifacts

Know which one you are producing, because they have different trust levels.

| Artifact | Proves | Does not prove |
| --- | --- | --- |
| Trace | what the agent actually did, once | that it was correct |
| Replay | the recorded calls still reach the same screens | that the screens were right |
| Generated spec | the journey is repeatable without the agent | that new bugs are caught |
| Assertions | the journey is correct | anything the assertions do not name |

A replay without assertions is a smoke test. Say so instead of calling it
verification.

## Step 1 · Capture a trace

Record tool name, arguments, and outcome. Arguments are what make replay
deterministic; a trace of bare tool names can only be re-run by guessing.

```json
{
  "traceId": "trace-001",
  "startTime": "2026-11-29T10:00:00Z",
  "baseUrl": "http://127.0.0.1:8000",
  "steps": [
    {"tool": "login", "args": {"user": "demo"}},
    {"tool": "search_product", "args": {"keyword": "iphone"}},
    {"tool": "create_order", "args": {"sku": "IP15", "qty": 1}}
  ]
}
```

Capture failures too. A trace that only records successes hides the branch you
most need to replay, and it hides flakiness behind a clean average.

Full schema, including expected outcomes and per-step state: see
`references/trace-schema.md`.

Never record credentials, tokens, or real personal data in a trace. Traces get
committed, shared, and pasted into issues far more casually than the app does.
Record the credential *label* and resolve the secret at replay time.

## Step 2 · Map every tool to one action

One registry entry per tool, keyed by the exact tool name the agent emitted:

```python
SKILLS = {
    "login": login,
    "search_product": search_product,
    "create_order": create_order,
}
```

Two rules that decide whether the replay is trustworthy:

- **An unmapped tool is a failure, not a skip.** The most common broken replay
  is one that silently ignores a tool it does not know, then reports success on
  the calls it did understand. The bundled runner refuses to start when the
  trace names a tool the registry does not implement.
- **Map the tool's intent, not its implementation.** A tool named
  `search_product` should drive the search UI, not call the same internal
  function the agent called. If the replay reaches behind the UI, it cannot
  observe the bug you built it to find.

## Step 3 · Run the replay

```bash
python scripts/replay_trace.py \
  --trace traces/trace-001.json \
  --registry replay/registry.py \
  --out results/trace-001
```

The runner validates the trace, refuses unknown tools, executes each step,
checks any declared `expected` assertions, screenshots after each one, and writes
`report.json`:

```json
{
  "traceId": "trace-001",
  "status": "passed",
  "stepsDeclared": 3,
  "stepsExecuted": 3,
  "screenshots": ["step-0-login.png", "step-1-search_product.png"],
  "failures": [],
  "assertions": {"checked": 3, "failed": 0, "results": []},
  "runtime": {
    "consoleErrors": 1,
    "pageErrors": 0,
    "failedRequests": 0,
    "httpErrors": 0,
    "budgets": {"consoleErrors": 0},
    "samples": {"consoleErrors": ["TypeError: x is undefined"]}
  },
  "stepFaults": {"navigation": {"consoleErrors": 1}},
  "integrity": {
    "runner": "replay_trace.py/2",
    "traceSha256": "…",
    "registrySha256": "…",
    "screenshotBytes": {"step-0-login.png": 8293},
    "blankScreenshots": []
  }
}
```

Read `stepsExecuted` against `stepsDeclared` before believing `status`. A run that
executed nothing is not a passing run; treat `stepsExecuted == 0` as a failure
even when the status says otherwise, and say so in your report.

Then read `runtime`. A journey can reach the right screen while the page is
throwing, and a screenshot taken after a swallowed exception is indistinguishable
from success. The four counters — console errors, uncaught page errors, failed
requests, HTTP >= 400 responses — are always recorded and attributed to the step
that caused them. They only fail the run when the trace asks for it, by declaring
budgets under top-level `expected`:

```json
{
  "traceId": "trace-001",
  "expected": {"consoleErrors": 0, "failedRequests": 0},
  "steps": [{"tool": "login", "args": {"user": "demo"}}]
}
```

Declare budgets whenever a clean console is part of "working". Leaving them out
is a choice to tolerate faults silently, so say which choice you made.

Validate before running when you only want to know whether the trace is still
replayable:

```bash
python scripts/replay_trace.py --trace traces/trace-001.json \
  --registry replay/registry.py --dry-run
```

## Step 4 · Decide what the replay actually asserts

Replay plus screenshots is evidence, not a test. Turn a journey into a real test
by asserting the outcome the user cares about, not the clicks that led there:

```python
assert page.get_by_role("heading", name="Results for iphone").is_visible()
assert page.locator("[data-testid=result]").count() > 0
```

Prefer assertions the agent's trace cannot satisfy by accident: visible empty
states, zero counts, and unchanged totals all look like success to a replayer
that only checks that no click threw.

When you generate a spec from a trace, mark it as generated, name the trace it
came from, and expand at least one assertion into the user-visible outcome. A
spec generated from a trace that never asserted anything inherits that blindness.

## What a replay cannot prove

Four layers answer four different questions. Know which one you have and say so.

| Layer | Question it answers | Blind spot |
| --- | --- | --- |
| Replay | do the recorded calls still reach the same screens? | tools and branches the trace never names |
| Stub-LLM invocation | does the agent still pick the right tool with the right arguments? | what the real model does |
| Trajectory eval | did the agent take a sensible path on inputs it has not seen? | cost, latency, flakiness |
| Contract test | does the tool's own API still behave? | everything the tool does downstream |

Replay is the bottom rung. It is the cheapest, and it is the only layer that
notices a rendered-output regression, which is why it earns its place. But the
same trace replayed forever describes the same session forever: it cannot tell
you that the agent now has a tool the trace does not mention. A green replay means
the *recorded* journey survives, not that the agent survives.

## Step 5 · Prove coverage, not just greenness

"Is this green suite proof the agent still works?" is a set question. Compare
three sets: the tools the agent exposes, the tools the trace exercises, and the
tools the registry can drive.

```bash
python scripts/check_trace_coverage.py \
  --trace traces/trace-001.json \
  --registry replay/registry.py \
  --agent-tools rehearse/agent-tools.json \
  --require-assertions
```

`--agent-tools` is a JSON list of the agent's current tool names, or an object
with a `tools` list. The gate exits 1 when the agent has a tool the trace never
exercises, when the trace names a tool the registry cannot drive, or — with
`--require-assertions` — when a replayed tool has no `expected` outcome. Exit 2
means the inputs themselves are unusable.

Without an `--agent-tools` manifest the gate can only compare trace against
registry, and it will tell you the coverage is unmeasured. Believe it: that
warning is the gap this gate exists to close.

## Step 6 · Report honestly

State, in this order:

1. Which trace, and how many steps were declared versus executed.
2. Which tools had no mapping, if any.
3. What was asserted, and what was merely replayed.
4. Where the evidence lives: `report.json`, screenshots, or a video.
5. What this run cannot tell you — untraced tools, branches never exercised, or
   state that was assumed rather than created.

"Replayed 3 of 3 steps, no assertions beyond step success" is an honest and
useful result. "Verified the checkout flow" is not, from the same data.

## Evidence has to be real

An evidence directory full of files that cannot be opened is worse than an empty
one, because it stops the next person from looking. Before reporting a pass:

- every PNG in the results directory loads (PIL or `file` can tell you);
- `integrity.screenshotBytes` has no entry under ~1 KB, which is what a blank
  page compresses to, and `blankScreenshots` is empty;
- the recorded `traceSha256` and `registrySha256` match the files you claim to
  have run;
- `report.json` parses and its `assertions.checked` is not zero when you claim
  outcomes were verified.

If a bundle ships placeholder or truncated images — a common artifact of copying
a demo directory — delete them and re-run, or label them as absent. Do not report
a pass over evidence you have not opened.

## Wiring it into CI

Replay belongs where the agent changes: on a prompt or model change, on a tool
change, and on a schedule that catches silent UI drift.

```yaml
- name: Replay recorded agent traces
  run: |
    python scripts/replay_trace.py --trace traces/trace-001.json \
      --registry replay/registry.py --out results/trace-001
```

Publish `results/` as the job artifact. A replay job whose screenshots vanish
with the runner is a job nobody can debug later.

## Failure modes and what they mean

| Symptom | Likely cause |
| --- | --- |
| `unknown tool: refund_order` | a tool was added without a registry entry |
| `stepsExecuted: 0` with `status: passed` | the trace was empty or all steps skipped |
| Replay passes, product is broken | the assertions test clicks, not outcomes |
| Replay green, page was throwing | faults recorded in `runtime` but no budget declared |
| Coverage gate says "unmeasured" | no `--agent-tools` manifest, so new tools are invisible |
| `report.json` has no `runtime` block | the runner predates diagnostics; upgrade it |
| Evidence images will not open | placeholders copied into a results directory |
| Flaky only in CI | the trace assumed state the job never created |
| Screenshots all identical | navigation never happened; check for a swallowed error |

## Bundled files

- `scripts/replay_trace.py` — schema validation, registry loading, `expected`
  assertion checks, console/page/request diagnostics, per-step screenshots,
  integrity hashes, `report.json`. Importable, so tests can call
  `validate_trace` and `check_expected`.
- `scripts/check_trace_coverage.py` — the coverage gate: agent tools versus trace
  steps versus registry, with `--require-assertions`. Exit 0 covered, 1 gap,
  2 invalid input.
- `references/trace-schema.md` — the trace format, field by field, with a
  captured-versus-expected split.
