---
name: jeff-playwright-e2e-skill
description: Use when writing, reviewing, or repairing Playwright end-to-end tests and browser capture harnesses: choosing which layer a behavior belongs to, turning a discovered defect or session lesson into a regression test that fails first, driving a deterministic browser journey, recording a run as a chat or stage replay, and verifying a recording with counts and sampled frames. Also use for flaky browser tests, video/screenshot evidence, replay stage narration, and embedding transcript or user data into a page.
---

# Jeff Playwright E2E Skill

Build browser tests and replay recordings that prove a specific claim, fail when
that claim is false, and stay honest about what was not exercised.

The output of this skill is not "a passing Playwright script". It is a test or
recording whose failure mode is obvious, whose evidence is inspectable, and whose
scope is stated.

## When to use

- A behavior is only observable through a real browser: rendered UI, navigation,
  downloads, browser storage, console or network errors, visual layout.
- A defect or review finding must become a regression test.
- A run, campaign, or agent session must be shown to someone as a recording.
- A browser test is flaky, silently skipped, or passes for the wrong reason.
- A recording exists but nothing proves it is non-blank, complete, or current.

Do not use it for pure logic, validation rules, or data transformation that a
unit or API test can prove faster and more precisely. Reading an API response is
not a reason to launch a browser.

## Choose the layer first

Pick the cheapest layer that can observe the claim. Browser tests are for what
only a browser shows.

| Claim | Layer | Typical proof |
|---|---|---|
| A validation rule rejects input | unit or API | response code and body |
| A route persists and returns a record | API | follow-up read |
| A page renders, navigates, or reacts to a user | browser E2E | locator and visible text |
| Styling, layout, or theme is intact | browser screenshot | image or bounding box |
| Health, readiness, and smoke behavior of a started process | harness | HTTP checks plus one browser check |
| What an agent or person actually did during a run | replay | recorded transcript or re-executed stages |
| The run still passes today | live harness | re-executed commands in that run |

If the claim cannot be stated as "a user does X and observes Y", it does not
belong in a browser test yet.

## Turn a finding into a test

A finding is not covered until a test fails without the fix. Run this loop:

1. **Name the observable.** The exact thing a user, reviewer, or operator can
   see: a rendered element, a status code, a visible message, a recording whose
   frame is not blank, a manifest whose anchor resolves.
2. **Name the trigger.** The minimal action that produces it. Cut every step
   that is not required to reach the observable.
3. **Name the oracle.** What the test asserts, in the product's vocabulary, not
   the implementation's. Prefer visible labels, HTTP status, and rendered text
   over selectors, nesting, or internal IDs.
4. **Choose the layer** using the table above. Downgrade if a browser is not
   required; upgrade only when the defect is genuinely browser-visible.
5. **Write the failing test first** and confirm it fails for the stated reason,
   not because of a missing fixture, wrong URL, or timeout.
6. **Apply the smallest fix**, then re-run the single test and the affected
   suite. Record the failure and the pass.

Worked mappings from real findings:

| Finding | Bad test | Test that actually catches it |
|---|---|---|
| Embedded JSON contains `</script>` and kills the page script | "page loads without error" against fixed input | assert the rendered HTML contains exactly one `</script>` while the payload contains a `</script>` string |
| A stage narration points at the wrong chat item | hard-coded chat index | anchor by evidence regex and assert an unmatched anchor fails loudly |
| A recording is a blank frame | file exists and is non-empty | render counts from the page plus `ffprobe` duration and a sampled frame |
| A run looked truncated because the slice was too small | assert the last expected message exists | assert the item window covers the run start and its closing disposition |
| Server smoke passed on the wrong port | assert the requested URL responds | assert readiness, the smoke checks, and that the actual URL is the one reported |

## Test design rules

- One journey per test. Split independent outcomes instead of chaining them; a
  chained test reports the first failure and hides the rest.
- Assert user-visible outcomes. Role and accessible name, visible text, URL, HTTP
  status, downloaded file name. Not DOM depth, CSS class names, or animation
  timing.
- Never assert on arbitrary sleeps. Wait for a state: `expect(locator)`, a
  readiness poll, or a response event. `wait_for_timeout` is for pacing a
  recording, never for synchronization.
- Make data and ports deterministic. Fixed fixture values, a free ephemeral port
  chosen at test time, and one worker. A test that depends on another test's
  leftovers is a flake with a schedule.
- Isolate side effects. A test that starts a server stops it; a test that
  creates a resource deletes it or runs against disposable state. Never stop or
  reuse a listener you did not start.
- Fail with a usable message. Include the URL, status, expected and actual text,
  and the path of the screenshot or video on failure.
- Keep tests independent of run order and of wall-clock time.
- A skipped test is not coverage. Disable it explicitly with a reason or delete
  it; do not leave an `if` that turns the assertion off.

## Harness patterns

```python
from playwright.sync_api import expect, sync_playwright

with sync_playwright() as playwright:
    browser = playwright.chromium.launch(headless=True)
    context = browser.new_context(viewport={"width": 1280, "height": 900})
    page = context.new_page()
    page.goto(url)
    expect(page.get_by_role("heading", name="Notes API")).to_be_visible()
    context.close()
    browser.close()
```

Rules for harnesses:

- Always close context, browser, and the Playwright process, including on
  failure; use `try/finally` or a fixture, never a bare linear script.
- Set an explicit `viewport`, and if you record video set `record_video_size` to
  the same dimensions so text is not scaled or cropped.
- When a harness both records a page and visits another URL, save and restore the
  dashboard with `page.content()` / `page.set_content()` around the navigation.
- Bridge state into the page with `page.evaluate` and keep the JS minimal; return
  counts and text, not DOM nodes.
- Verify readiness by polling the intended endpoint with a real request, not by
  sleeping. If the process exits before it is ready, fail immediately and print
  its output.
- Attribute the artifacts: one screenshot name, one video directory, one
  evidence JSON per run, so a later reviewer can tie a file to a revision.

## Recordings are evidence, not decoration

A recording proves something only if you can state what and verify it without
watching the whole thing.

1. **Scope the material.** Replay a dedicated run, not a long working session.
   Bound it by event timestamps when available; an item-count slice silently
   drops the middle of a run.
2. **Narrate in the product's voice.** Interleave short messages that say what
   was just proven, between the real actions. A bare tool log is unreadable, and
   separate stage chrome reads as instrumentation rather than a story.
3. **Anchor narration to evidence.** Bind each message to an artifact, filename,
   or recorded action. A fixed index breaks the moment the run changes length.
   Fail the build when an anchor finds nothing; never delete narration to make
   the replay pass.
4. **Never narrate unrecorded work.** A message claiming a gate, review, or
   deployment happened must correspond to a recorded artifact or decision. If a
   stage was skipped, say it was skipped and why.
5. **Verify with counts.** Ask the page for what it rendered: message counts,
   tool cards, stage messages, final progress text. Assert them against the
   source, not against a screenshot of them.
6. **Verify the media.** Check duration and size with `ffprobe`, then sample
   frames early, middle, and late and confirm they differ and are not blank. A
   non-zero file proves nothing.
7. **State the configuration** in the handoff: resolution, frames per second,
   duration, speed factor, and whether the content is a replay or a live run.

## Embedding untrusted content in a page

Recorded transcripts, tool output, and user data are hostile input to HTML.

- Serialize data into an inline `<script>` with JSON **and** escape `</` as
  `<\/`. Otherwise a payload containing `</script>` closes the element and the
  page script dies with an unrelated error such as
  `TypeError: window.addUser is not a function`.
- Test that safety explicitly: count `</script>` occurrences in the rendered
  document and reject a payload that adds one.
- Redact secrets before rendering. Token-shaped strings, authorization headers,
  and `password=`-style pairs must not reach the page at all.
- Prefer text content over HTML injection for payloads; if markup is required,
  build it from escaped text nodes.

## Anti-patterns

| Anti-pattern | Why it fails | Do instead |
|---|---|---|
| Browser test for a pure API rule | Slow, noisy, and cannot pinpoint the rule | API test with status and body |
| `wait_for_timeout` before every action | Hides real timing bugs and flakes under load | Wait for the observable state |
| Asserting on CSS selectors or DOM shape | Breaks on refactor without a behavior change | Role, accessible name, visible text |
| Recording existence as proof | Blank or truncated video still exists | Counts, duration, sampled frames |
| Stage narration with fixed indexes | Silently points at the wrong item after any change | Evidence anchors with loud failure |
| Replaying a whole working session | Unrelated requests drown the run | Dedicated run, timestamp window |
| One test covering five outcomes | First failure hides the rest and scope is unclear | One journey per test |
| Leaving a started server or container behind | Leaks state and ports into later runs | Stop what you started and verify |

## Environment notes

- On WSL2, `python` may not exist; use `python3`. Install browsers with the
  project's own runner (for example `uv run --locked playwright install chromium`)
  so the version matches the library.
- Video recording writes `.webm`. Convert with `ffmpeg` only when a delivery
  format is required, and re-verify duration after conversion.
- Opening a WSL2 file in a Windows player may fail silently through
  `explorer.exe`. Copy to a Windows-visible path and launch with
  `cmd.exe /c start "" "C:\..."`, then confirm the player process exists.
- Browser tests that hit a local service need the service's real URL. Report the
  URL that was verified, not the port that was requested.
- If a cloud browser service is required, confirm authorization and a reachable
  target URL first; a deferred cloud run is a recorded deferral, not a pass.

## Worked examples in this repository

| File | Shows |
|---|---|
| `scripts/sdlc_chat_replay.py` | Transcript to chat replay, `</` escaping, evidence-anchored stages, render counts |
| `docs/sdlc/notes-api-replay-stages.json` | Anchor manifest with `match` entries and `"index": "end"` dispositions |
| `tests/test_sdlc_chat_replay.py` | Regression tests for windowing, script safety, and anchor resolution |
| `tests/test_playwright_smoke.py` | Browser smoke test for a started FastAPI service |
| `scripts/playwright_notes_runbook.py` | Live stage dashboard driven by re-executed checks, with video |
| `docs/sdlc/notes-api-runbook.md` | Runbook that names the evidence each replay stage must produce |

## Deliverables

Report:

- the claim each test proves, and the layer that owns it
- the failing run that justifies the test, and the command that reproduces it
- the exact command, base URL, and port used for any live check
- recording path, duration, resolution, and render counts, when a recording is
  part of the evidence
- what is not covered: skipped tests, deferred cloud runs, untested browsers, and
  any hard-coded fixture standing in for real data

Never report a browser suite as passing without the command and its output, and
never report a recording as evidence without the counts and a sampled frame.
