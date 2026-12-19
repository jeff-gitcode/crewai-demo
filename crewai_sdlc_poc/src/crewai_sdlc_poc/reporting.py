"""Execution evidence and report generation for the CrewAI SDLC POC."""

from __future__ import annotations

import json
import os
import subprocess
import time
from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path


def utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()


def execute_command(
    argv: Sequence[str],
    *,
    cwd: str | Path | None = None,
    timeout: float | None = None,
    env: Mapping[str, str] | None = None,
) -> dict[str, object]:
    """Run a process once and return complete, durable command evidence."""
    started = time.perf_counter()
    timestamp = utc_timestamp()
    process_env = os.environ.copy()
    if env:
        process_env.update(env)
    try:
        completed = subprocess.run(
            list(argv),
            cwd=str(cwd) if cwd is not None else None,
            capture_output=True,
            text=True,
            timeout=timeout,
            env=process_env,
            check=False,
        )
        exit_code = completed.returncode
        stdout = completed.stdout
        stderr = completed.stderr
    except subprocess.TimeoutExpired as exc:
        exit_code = 124
        stdout = exc.stdout if isinstance(exc.stdout, str) else ""
        stderr = exc.stderr if isinstance(exc.stderr, str) else f"command timed out after {timeout}s"
    except OSError as exc:
        exit_code = 127
        stdout = ""
        stderr = str(exc)

    return {
        "command": list(argv),
        "exit_code": exit_code,
        "stdout": stdout,
        "stderr": stderr,
        "duration_seconds": round(time.perf_counter() - started, 6),
        "timestamp": timestamp,
    }


def write_json_report(path: str | Path, report: dict[str, object]) -> Path:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return destination


def write_execution_report(path: str | Path, report: dict[str, object]) -> Path:
    """Write a JSON execution report; compatibility name for callers."""
    return write_json_report(path, report)


def append_command_evidence(path: str | Path, evidence: dict[str, object]) -> Path:
    """Append one real CLI command record while preserving prior history."""
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        try:
            loaded = json.loads(destination.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise RuntimeError(
                f"refusing to overwrite corrupt CLI evidence JSON: {destination}: {exc}"
            ) from exc
        except OSError as exc:
            raise RuntimeError(
                f"unable to read CLI evidence JSON: {destination}: {exc}"
            ) from exc
        if not isinstance(loaded, dict) or not isinstance(loaded.get("commands"), list):
            raise RuntimeError(
                f"refusing to overwrite invalid CLI evidence JSON: {destination}"
            )
        existing = loaded
    else:
        existing: dict[str, object] = {"commands": []}
    existing["commands"].append(evidence)
    return write_json_report(destination, existing)


def generate_workflow_coverage() -> dict[str, object]:
    """Describe workflow and test coverage without overstating CrewAI execution."""
    stages = [
        "requirements",
        "architecture",
        "implementation",
        "qa",
        "review",
        "completed",
    ]
    mocked = {
        "mode": "mocked",
        "executed": True,
        "description": "Deterministic unit/flow tests and fake StageRunner implementations.",
        "stages": stages,
    }
    real_crewai = {
        "mode": "real_crewai",
        "executed": False,
        "description": "No real CrewAI LLM kickoff was executed by this test-report command.",
    }
    return {
        "workflow": "AI-native SDLC",
        "stages": stages,
        "approval_gates": ["architecture", "final"],
        "mocked": mocked,
        "real_crewai": real_crewai,
    }


def generate_test_report(
    *,
    workflow_id: str | None = None,
    package_root: str | Path,
    extra_pytest_args: Iterable[str] = (),
) -> dict[str, object]:
    """Run pytest, Ruff, compileall and record real process evidence."""
    package_root = Path(package_root)
    root = package_root.parent if package_root.name == "crewai_sdlc_poc" else package_root
    pytest_command = [
        "python",
        "-m",
        "pytest",
        "-v",
        "--basetemp=.pytest-tmp",
        *list(extra_pytest_args),
    ]
    commands = [
        execute_command(pytest_command, cwd=root),
        execute_command(["python", "-m", "ruff", "check", "crewai_sdlc_poc/src", "crewai_sdlc_poc/tests"], cwd=root),
        execute_command(["python", "-m", "compileall", "-q", "crewai_sdlc_poc/src", "crewai_sdlc_poc/tests"], cwd=root),
    ]
    passed = all(int(command["exit_code"]) == 0 for command in commands)
    return {
        "workflow_id": workflow_id,
        "timestamp": utc_timestamp(),
        "passed": passed,
        "mode": "mocked/unit tests",
        "real_crewai_executed": False,
        "coverage": generate_workflow_coverage(),
        "commands": commands,
    }
