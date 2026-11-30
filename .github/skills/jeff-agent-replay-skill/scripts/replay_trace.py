"""Replay a recorded agent tool trace in a real browser.

Reads a trace of agent tool calls, looks each tool up in a registry of Playwright
actions, executes the steps in order, checks any declared ``expected`` assertions,
screenshots after every step, and writes ``report.json``.

The runner refuses to start when the trace names a tool the registry does not
implement. Silently skipping an unknown tool is how a replay ends up green while
half the journey was never exercised.

It also records what the browser complained about while the replay ran: console
errors, uncaught page errors, failed requests, and HTTP >= 400 responses. A
journey can reach the right screen while the page is throwing, and a screenshot
taken after a swallowed exception looks exactly like success. Those counters are
always reported; they only fail the run when the trace declares a budget for them
under top-level ``expected``.

Registry file contract: a Python module defining ``SKILLS``, a mapping from the
exact tool name in the trace to ``callable(page, args)``.

Exit codes: 0 passed, 1 failed, 2 invalid trace or registry.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
import time
import traceback
from pathlib import Path
from typing import Any, Callable

RUNNER_VERSION = "2"

Skill = Callable[[Any, dict[str, Any]], None]


class TraceError(ValueError):
    """The trace or registry cannot be replayed as written."""


def load_trace(path: Path) -> dict[str, Any]:
    try:
        trace = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise TraceError(f"cannot read trace {path}: {exc}") from None
    except json.JSONDecodeError as exc:
        raise TraceError(f"trace {path} is not valid JSON: {exc}") from None
    if not isinstance(trace, dict):
        raise TraceError(f"trace {path} must be a JSON object")
    return trace


def _validate_expected(expected: Any, where: str) -> None:
    if not isinstance(expected, dict):
        raise TraceError(f"{where} expected must be an object")
    known = {"visibleText", "urlContains", "locator", "count"}
    unknown = set(expected) - known
    if unknown:
        raise TraceError(
            f"{where} expected has unsupported key(s): {', '.join(sorted(unknown))}; "
            f"supported: {', '.join(sorted(known))}"
        )


def _validate_budget(expected: Any) -> None:
    if not isinstance(expected, dict):
        raise TraceError("top-level expected must be an object of runtime budgets")
    known = {"consoleErrors", "failedRequests", "httpErrors", "pageErrors"}
    unknown = set(expected) - known
    if unknown:
        raise TraceError(
            f"top-level expected has unsupported budget(s): {', '.join(sorted(unknown))}; "
            f"supported: {', '.join(sorted(known))}"
        )
    for key, value in expected.items():
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            raise TraceError(f"top-level expected.{key} must be a non-negative integer")


def validate_trace(trace: dict[str, Any]) -> dict[str, Any]:
    """Return the trace with defaults applied, or raise ``TraceError``."""
    trace_id = trace.get("traceId")
    if not isinstance(trace_id, str) or not trace_id.strip():
        raise TraceError("traceId is required and must be a non-empty string")
    steps = trace.get("steps")
    if not isinstance(steps, list) or not steps:
        raise TraceError("steps must be a non-empty list; a replay of nothing always passes")
    for index, step in enumerate(steps):
        if not isinstance(step, dict):
            raise TraceError(f"step {index} must be an object")
        tool = step.get("tool")
        if not isinstance(tool, str) or not tool.strip():
            raise TraceError(f"step {index} is missing a tool name")
        if "args" not in step:
            raise TraceError(
                f"step {index} ({tool}) is missing args; replay would have to guess the input"
            )
        if not isinstance(step["args"], dict):
            raise TraceError(f"step {index} ({tool}) args must be an object")
        status = step.get("status", "ok")
        if status not in ("ok", "error"):
            raise TraceError(f"step {index} ({tool}) status must be 'ok' or 'error'")
        if "expected" in step:
            _validate_expected(step["expected"], f"step {index} ({tool})")
    if "expected" in trace:
        _validate_budget(trace["expected"])
    normalized = dict(trace)
    normalized.setdefault("startTime", "")
    normalized.setdefault("baseUrl", "")
    return normalized


def load_registry(path: Path) -> dict[str, Skill]:
    if not path.is_file():
        raise TraceError(f"registry not found: {path}")
    spec = importlib.util.spec_from_file_location("replay_registry", path)
    if spec is None or spec.loader is None:
        raise TraceError(f"cannot import registry {path}")
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except Exception as exc:  # noqa: BLE001 - surfaced as a TraceError below
        raise TraceError(f"registry {path} raised on import: {exc}") from None
    skills = getattr(module, "SKILLS", None)
    if not isinstance(skills, dict) or not skills:
        raise TraceError(f"registry {path} must define a non-empty SKILLS mapping")
    for name, skill in skills.items():
        if not callable(skill):
            raise TraceError(f"registry entry {name!r} is not callable")
    return skills


def missing_tools(trace: dict[str, Any], skills: dict[str, Skill]) -> list[str]:
    unknown = {
        str(step["tool"]) for step in trace["steps"] if step["tool"] not in skills
    }
    return sorted(unknown)


def sha256_file(path: Path | None) -> str:
    if path is None or not path.is_file():
        return ""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


class Diagnostics:
    """Console, page, request, and HTTP faults observed during the replay."""

    def __init__(self) -> None:
        self.console: list[dict[str, Any]] = []
        self.page_errors: list[str] = []
        self.failed_requests: list[dict[str, Any]] = []
        self.http_errors: list[dict[str, Any]] = []
        self.since = {
            "consoleErrors": 0,
            "pageErrors": 0,
            "failedRequests": 0,
            "httpErrors": 0,
        }

    def attach(self, page: Any) -> None:
        def on_console(message: Any) -> None:
            try:
                if message.type == "error":
                    self.console.append(
                        {"text": message.text, "location": dict(message.location or {})}
                    )
            except Exception:  # noqa: BLE001 - diagnostics must never break a replay
                pass

        def on_page_error(error: Any) -> None:
            self.page_errors.append(str(error))

        def on_request_failed(request: Any) -> None:
            try:
                failure = request.failure
            except Exception:  # noqa: BLE001
                failure = None
            self.failed_requests.append(
                {
                    "url": request.url,
                    "method": getattr(request, "method", ""),
                    "failure": failure or "",
                }
            )

        def on_response(response: Any) -> None:
            try:
                status = response.status
            except Exception:  # noqa: BLE001
                return
            if isinstance(status, int) and status >= 400:
                self.http_errors.append({"url": response.url, "status": status})

        page.on("console", on_console)
        page.on("pageerror", on_page_error)
        page.on("requestfailed", on_request_failed)
        page.on("response", on_response)

    def counts(self) -> dict[str, int]:
        return {
            "consoleErrors": len(self.console),
            "pageErrors": len(self.page_errors),
            "failedRequests": len(self.failed_requests),
            "httpErrors": len(self.http_errors),
        }

    def drain(self) -> dict[str, Any]:
        """Return only the faults recorded since the previous drain."""
        current = self.counts()
        delta = {key: current[key] - self.since[key] for key in current}
        self.since = current
        return {
            **delta,
            "consoleSamples": [item["text"] for item in self.console[-delta["consoleErrors"] :]]
            if delta["consoleErrors"]
            else [],
            "pageErrorSamples": self.page_errors[-delta["pageErrors"] :]
            if delta["pageErrors"]
            else [],
            "failedRequestSamples": self.failed_requests[-delta["failedRequests"] :]
            if delta["failedRequests"]
            else [],
            "httpErrorSamples": self.http_errors[-delta["httpErrors"] :]
            if delta["httpErrors"]
            else [],
        }


def _is_visible(locator: Any) -> bool:
    return bool(locator.first.is_visible())


def check_expected(page: Any, expected: dict[str, Any]) -> list[str]:
    """Return one problem string per declared expectation that did not hold."""
    problems: list[str] = []
    if "visibleText" in expected:
        text = str(expected["visibleText"])
        try:
            if not _is_visible(page.get_by_text(text)):
                problems.append(f"visibleText {text!r} not visible")
        except Exception as exc:  # noqa: BLE001 - reported as a failed assertion
            problems.append(f"visibleText {text!r} could not be evaluated: {exc}")
    if "urlContains" in expected:
        fragment = str(expected["urlContains"])
        if fragment not in page.url:
            problems.append(f"url {page.url!r} does not contain {fragment!r}")
    spec = expected.get("locator")
    if isinstance(spec, dict):
        role = str(spec.get("role", ""))
        name = spec.get("name")
        try:
            locator = page.get_by_role(role, name=name) if name else page.get_by_role(role)
            if spec.get("hasText"):
                locator = locator.filter(has_text=str(spec["hasText"]))
            if not _is_visible(locator):
                problems.append(f"locator role={role!r} name={name!r} not visible")
        except Exception as exc:  # noqa: BLE001
            problems.append(f"locator role={role!r} name={name!r} failed: {exc}")
    spec = expected.get("count")
    if isinstance(spec, dict):
        minimum = int(spec.get("min", 1))
        try:
            if spec.get("testid"):
                found = page.get_by_test_id(str(spec["testid"])).count()
            elif spec.get("role"):
                found = page.get_by_role(str(spec["role"])).count()
            else:
                found = 0
                problems.append("count expectation needs testid or role")
        except Exception as exc:  # noqa: BLE001
            found = 0
            problems.append(f"count expectation failed: {exc}")
        if found < minimum:
            problems.append(f"count {found} < expected min {minimum}")
    return problems


def replay(
    trace: dict[str, Any],
    skills: dict[str, Skill],
    page: Any,
    out: Path,
    stop_on_failure: bool = True,
    registry_path: Path | None = None,
    trace_path: Path | None = None,
) -> dict[str, Any]:
    """Execute the trace against ``page`` and return the report payload."""
    out.mkdir(parents=True, exist_ok=True)
    started = time.time()
    screenshots: list[str] = []
    failures: list[dict[str, Any]] = []
    assertions: list[dict[str, Any]] = []
    step_faults: dict[str, Any] = {}
    executed = 0

    diagnostics = Diagnostics()
    diagnostics.attach(page)

    base_url = trace.get("baseUrl") or ""
    if base_url:
        try:
            page.goto(base_url)
        except Exception as exc:  # noqa: BLE001 - recorded as a failure
            failures.append({"step": -1, "tool": "goto", "error": str(exc)})
    navigation = diagnostics.drain()
    if any(navigation[key] for key in ("consoleErrors", "pageErrors", "failedRequests")):
        step_faults["navigation"] = navigation

    for index, step in enumerate(trace["steps"]):
        tool = str(step["tool"])
        if index >= executed and failures and stop_on_failure:
            break
        try:
            skills[tool](page, dict(step["args"]))
        except Exception as exc:  # noqa: BLE001 - a failing step is data
            failures.append(
                {
                    "step": index,
                    "tool": tool,
                    "error": f"{type(exc).__name__}: {exc}",
                    "traceback": traceback.format_exc(limit=3),
                }
            )
        else:
            executed += 1

        for key, value in step.get("expected", {}).items():
            problems = check_expected(page, {key: value})
            record = {"step": index, "tool": tool, "check": key, "passed": not problems}
            if problems:
                record["problems"] = problems
                failures.append(
                    {
                        "step": index,
                        "tool": tool,
                        "error": "expected failed: " + "; ".join(problems),
                    }
                )
            assertions.append(record)

        faults = diagnostics.drain()
        if any(
            faults[key]
            for key in ("consoleErrors", "pageErrors", "failedRequests", "httpErrors")
        ):
            step_faults[f"{index}:{tool}"] = faults

        name = f"step-{index}-{tool.replace('/', '_')}.png"
        try:
            page.screenshot(path=str(out / name), full_page=True)
            screenshots.append(name)
        except Exception as exc:  # noqa: BLE001 - evidence is best effort
            failures.append({"step": index, "tool": tool, "error": f"screenshot: {exc}"})

    totals = diagnostics.counts()
    for key, budget in (trace.get("expected") or {}).items():
        if totals[key] > budget:
            failures.append(
                {
                    "step": -1,
                    "tool": "runtime",
                    "error": f"{key} budget is {budget}, replay recorded {totals[key]}",
                }
            )

    hard_failures = [f for f in failures if f["tool"] != "screenshot"]
    if executed == 0:
        failures.append(
            {
                "step": -1,
                "tool": "replay",
                "error": "stepsExecuted is 0; an empty replay is never a pass",
            }
        )
    status = "failed" if hard_failures or executed == 0 else "passed"

    blank = [name for name in screenshots if (out / name).stat().st_size < 1024]
    report = {
        "traceId": trace["traceId"],
        "status": status,
        "stepsDeclared": len(trace["steps"]),
        "stepsExecuted": executed,
        "screenshots": screenshots,
        "failures": failures,
        "assertions": {
            "checked": len(assertions),
            "failed": len([item for item in assertions if not item["passed"]]),
            "results": assertions,
        },
        "runtime": {
            **totals,
            "budgets": trace.get("expected") or {},
            "samples": {
                "consoleErrors": [item["text"] for item in diagnostics.console],
                "pageErrors": diagnostics.page_errors,
                "failedRequests": diagnostics.failed_requests,
                "httpErrors": diagnostics.http_errors,
            },
        },
        "stepFaults": step_faults,
        "integrity": {
            "runner": f"replay_trace.py/{RUNNER_VERSION}",
            "traceSha256": sha256_file(trace_path),
            "registrySha256": sha256_file(registry_path),
            "screenshotBytes": {
                name: (out / name).stat().st_size for name in screenshots
            },
            "blankScreenshots": blank,
        },
        "agent": trace.get("agent"),
        "expectedOutcome": trace.get("expectedOutcome"),
        "durationMs": int((time.time() - started) * 1000),
    }
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trace", type=Path, required=True)
    parser.add_argument("--registry", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--base-url", default=None)
    parser.add_argument(
        "--dry-run", action="store_true", help="validate only, do not open a browser"
    )
    parser.add_argument("--headed", action="store_true")
    args = parser.parse_args(argv)

    try:
        trace = validate_trace(load_trace(args.trace))
        skills = load_registry(args.registry)
        unknown = missing_tools(trace, skills)
        if unknown:
            raise TraceError(
                "unknown tool(s) in trace: "
                + ", ".join(unknown)
                + f"; registry implements: {', '.join(sorted(skills))}"
            )
    except TraceError as exc:
        print(f"invalid replay: {exc}", file=sys.stderr)
        return 2

    if args.base_url:
        trace["baseUrl"] = args.base_url

    if args.dry_run:
        print(
            f"dry ok: {trace['traceId']} — {len(trace['steps'])} step(s), "
            f"{len(skills)} mapped tool(s)"
        )
        return 0

    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=not args.headed)
        page = browser.new_page()
        try:
            report = replay(
                trace,
                skills,
                page,
                args.out,
                registry_path=args.registry,
                trace_path=args.trace,
            )
        finally:
            browser.close()

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
