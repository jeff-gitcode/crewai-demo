"""Check whether a replay trace actually covers the agent's tools.

A green replay proves the steps inside the trace still work. It says nothing
about a tool the agent gained last sprint and nobody added to the trace. This
gate makes that gap loud: it compares three sets and fails when they disagree.

    agent tools   what the agent can actually call
    trace tools   what the replay exercises
    registry tools  what the replay knows how to drive

Exit codes: 0 fully covered, 1 coverage gap, 2 invalid input.
"""

from __future__ import annotations

import argparse
import ast
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any


class CoverageError(ValueError):
    """Input cannot be analysed."""


def load_trace(path: Path) -> dict[str, Any]:
    try:
        trace = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise CoverageError(f"cannot read trace {path}: {exc}") from None
    except json.JSONDecodeError as exc:
        raise CoverageError(f"trace {path} is not valid JSON: {exc}") from None
    if not isinstance(trace, dict) or not isinstance(trace.get("steps"), list):
        raise CoverageError(f"trace {path} must be an object with a steps list")
    return trace


def load_agent_tools(path: Path) -> list[str]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise CoverageError(f"cannot read agent tool manifest {path}: {exc}") from None
    except json.JSONDecodeError as exc:
        raise CoverageError(f"agent tool manifest {path} is not valid JSON: {exc}") from None
    if isinstance(payload, dict):
        payload = payload.get("tools")
    if not isinstance(payload, list) or not payload:
        raise CoverageError(
            f"agent tool manifest {path} must be a list of tool names "
            'or an object with a non-empty "tools" list'
        )
    names = [item for item in payload if isinstance(item, str)]
    if len(names) != len(payload):
        raise CoverageError(f"agent tool manifest {path} must contain only strings")
    return names


def registry_tools(path: Path) -> list[str]:
    """Read the SKILLS mapping without importing the module when possible."""
    if not path.is_file():
        raise CoverageError(f"registry not found: {path}")
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except SyntaxError as exc:
        raise CoverageError(f"registry {path} is not valid Python: {exc}") from None
    for node in tree.body:
        targets = getattr(node, "targets", [])
        if not any(isinstance(t, ast.Name) and t.id == "SKILLS" for t in targets):
            continue
        value = getattr(node, "value", None)
        if isinstance(value, ast.Dict):
            keys = [k.value for k in value.keys if isinstance(k, ast.Constant)]
            if len(keys) == len(value.keys) and all(isinstance(k, str) for k in keys):
                return keys
    return _registry_tools_by_import(path)


def _registry_tools_by_import(path: Path) -> list[str]:
    spec = importlib.util.spec_from_file_location("coverage_registry", path)
    if spec is None or spec.loader is None:
        raise CoverageError(f"cannot import registry {path}")
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except Exception as exc:  # noqa: BLE001 - surfaced as CoverageError
        raise CoverageError(f"registry {path} raised on import: {exc}") from None
    skills = getattr(module, "SKILLS", None)
    if not isinstance(skills, dict) or not skills:
        raise CoverageError(f"registry {path} must define a non-empty SKILLS mapping")
    return [str(name) for name in skills]


def trace_tools(trace: dict[str, Any]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for step in trace["steps"]:
        if isinstance(step, dict) and isinstance(step.get("tool"), str):
            counts[step["tool"]] = counts.get(step["tool"], 0) + 1
    return counts


def analyse(
    trace: dict[str, Any],
    registry: list[str],
    agent: list[str] | None,
    require_assertions: bool,
) -> dict[str, Any]:
    steps = trace_tools(trace)
    unmapped = sorted(set(steps) - set(registry))
    uncovered = sorted(set(agent or []) - set(steps))
    unexercised = sorted(set(registry) - set(steps))
    asserted = sorted(
        {
            str(step["tool"])
            for step in trace["steps"]
            if isinstance(step, dict) and step.get("expected")
        }
    )
    problems: list[str] = []
    if unmapped:
        problems.append(
            "trace names tools the registry cannot drive: " + ", ".join(unmapped)
        )
    if uncovered:
        problems.append(
            "agent has tools the trace never exercises: " + ", ".join(uncovered)
        )
    if require_assertions and not asserted:
        problems.append(
            "no step declares expected outcomes; this replay can only prove the "
            "clicks still go through"
        )
    if require_assertions:
        unasserted = sorted(set(steps) - set(asserted))
        if asserted and unasserted:
            problems.append(
                "steps replayed without any expected outcome: " + ", ".join(unasserted)
            )
    return {
        "traceId": trace.get("traceId"),
        "agentToolsMeasured": agent is not None,
        "steps": steps,
        "registry": sorted(registry),
        "assertedTools": asserted,
        "unmappedTools": unmapped,
        "uncoveredTools": uncovered,
        "unexercisedRegistryTools": unexercised,
        "problems": problems,
        "covered": not problems,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trace", type=Path, required=True)
    parser.add_argument("--registry", type=Path, required=True)
    parser.add_argument(
        "--agent-tools",
        type=Path,
        default=None,
        help="JSON list of the tools the agent currently exposes",
    )
    parser.add_argument(
        "--require-assertions",
        action="store_true",
        help="fail when a replayed tool has no expected outcome",
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    try:
        trace = load_trace(args.trace)
        registry = registry_tools(args.registry)
        agent = load_agent_tools(args.agent_tools) if args.agent_tools else None
    except CoverageError as exc:
        print(f"invalid coverage input: {exc}", file=sys.stderr)
        return 2

    result = analyse(trace, registry, agent, args.require_assertions)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"trace {result['traceId']}: {len(result['steps'])} tool(s) replayed")
        if not result["agentToolsMeasured"]:
            print("warning: no --agent-tools manifest, agent coverage is unmeasured")
        for key in ("unmappedTools", "uncoveredTools", "unexercisedRegistryTools"):
            if result[key]:
                print(f"{key}: {', '.join(result[key])}")
        for problem in result["problems"]:
            print(f"coverage gap: {problem}")
        if result["covered"]:
            print("coverage ok")
    return 0 if result["covered"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
