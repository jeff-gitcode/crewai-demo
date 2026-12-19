"""Docker-first command sandbox with an explicit local POC opt-in."""

import shutil
import subprocess
import time
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path

from pydantic import BaseModel, ConfigDict


class SandboxResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    exit_code: int
    stdout: str
    stderr: str
    duration: float
    timestamp: str
    timed_out: bool = False


def _timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()


def _docker_available() -> bool:
    if shutil.which("docker") is None:
        return False
    try:
        completed = subprocess.run(
            ["docker", "info"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=5,
            check=False,
        )
        return completed.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def _normalize_command(command: str | Sequence[str]) -> list[str]:
    if isinstance(command, str):
        import shlex

        return shlex.split(command, posix=True)
    return [str(part) for part in command]


def run_in_sandbox(
    command: str | Sequence[str],
    cwd: str | Path,
    timeout: float,
    workspace_root: str | Path,
    docker_image: str = "python:3.13-slim",
) -> SandboxResult:
    """Run argv in Docker, or host only with the explicit POC opt-in."""
    argv = _normalize_command(command)
    if not argv:
        return SandboxResult(
            exit_code=2,
            stdout="",
            stderr="empty command",
            duration=0.0,
            timestamp=_timestamp(),
        )

    workspace = Path(workspace_root).resolve()
    working_directory = Path(cwd).resolve()
    try:
        working_directory.relative_to(workspace)
    except ValueError:
        return SandboxResult(
            exit_code=126,
            stdout="",
            stderr="sandbox error: cwd is outside the workspace",
            duration=0.0,
            timestamp=_timestamp(),
        )

    started = time.perf_counter()
    if _docker_available():
        docker_argv = [
            "docker",
            "run",
            "--rm",
            "--network",
            "none",
            "-v",
            f"{workspace}:{'/workspace'}",
            "-w",
            "/workspace",
            docker_image,
            *argv,
        ]
        try:
            completed = subprocess.run(
                docker_argv,
                cwd=str(working_directory),
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
            return SandboxResult(
                exit_code=completed.returncode,
                stdout=completed.stdout,
                stderr=completed.stderr,
                duration=time.perf_counter() - started,
                timestamp=_timestamp(),
            )
        except subprocess.TimeoutExpired as exc:
            return SandboxResult(
                exit_code=124,
                stdout=exc.stdout.decode() if isinstance(exc.stdout, bytes) else (exc.stdout or ""),
                stderr=exc.stderr.decode() if isinstance(exc.stderr, bytes) else (exc.stderr or ""),
                duration=time.perf_counter() - started,
                timestamp=_timestamp(),
                timed_out=True,
            )

    import os

    if os.getenv("ALLOW_HOST_SANDBOX_TESTS", "").lower() != "true":
        return SandboxResult(
            exit_code=126,
            stdout="",
            stderr="sandbox unavailable: Docker is unavailable and host execution is blocked",
            duration=time.perf_counter() - started,
            timestamp=_timestamp(),
        )

    try:
        completed = subprocess.run(
            argv,
            cwd=str(working_directory),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            shell=False,
        )
        return SandboxResult(
            exit_code=completed.returncode,
            stdout=completed.stdout,
            stderr=completed.stderr,
            duration=time.perf_counter() - started,
            timestamp=_timestamp(),
        )
    except subprocess.TimeoutExpired as exc:
        return SandboxResult(
            exit_code=124,
            stdout=exc.stdout.decode() if isinstance(exc.stdout, bytes) else (exc.stdout or ""),
            stderr=exc.stderr.decode() if isinstance(exc.stderr, bytes) else (exc.stderr or ""),
            duration=time.perf_counter() - started,
            timestamp=_timestamp(),
            timed_out=True,
        )
    except OSError as exc:
        return SandboxResult(
            exit_code=127,
            stdout="",
            stderr=str(exc),
            duration=time.perf_counter() - started,
            timestamp=_timestamp(),
        )
