"""Docker-first command sandbox with an explicit local POC opt-in."""

import os
import re
import shutil
import subprocess
import time
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from pydantic import BaseModel, ConfigDict


class SandboxResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    exit_code: int
    stdout: str
    stderr: str
    duration: float
    timestamp: str
    timed_out: bool = False


DEFAULT_VALIDATION_DOCKER_IMAGE = "crewai-sdlc-validation:local"
SECRET_ENV_NAMES = frozenset(
    {
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "GOOGLE_API_KEY",
        "GEMINI_API_KEY",
        "AZURE_OPENAI_API_KEY",
        "GROQ_API_KEY",
        "MISTRAL_API_KEY",
        "LANGFUSE_PUBLIC_KEY",
        "LANGFUSE_SECRET_KEY",
        "GITHUB_TOKEN",
        "GH_TOKEN",
    }
)

SECRET_ENV_PATTERNS = (
    re.compile(
        r"(?:^|[_-])(KEY|TOKEN|SECRET|PASSWORD|CREDENTIAL)(?:$|[_-])",
        re.IGNORECASE,
    ),
)


def _is_secret_env_name(name: str) -> bool:
    upper = name.upper()
    if upper in SECRET_ENV_NAMES:
        return True
    return any(pattern.search(upper) for pattern in SECRET_ENV_PATTERNS)


def validation_docker_image() -> str:
    configured = os.getenv("CREWAI_VALIDATION_DOCKER_IMAGE", "").strip()
    return configured or DEFAULT_VALIDATION_DOCKER_IMAGE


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


def _missing_docker_tool(docker_image: str, argv: Sequence[str]) -> str | None:
    """Preflight tools that are not guaranteed by the default slim Python image."""
    executable = Path(str(argv[0])).name.lower()
    module: str | None = None
    command: list[str] | None = None

    if executable == "git":
        tool = "git"
        command = [
            "docker",
            "run",
            "--rm",
            "--entrypoint",
            "sh",
            docker_image,
            "-c",
            "command -v git >/dev/null 2>&1",
        ]
    elif executable == "ruff":
        tool = "ruff"
        module = "ruff"
    elif executable == "uvicorn":
        tool = "uvicorn"
        module = "uvicorn"
    elif executable in {"pytest", "py"} or (
        executable in {"python", "python3"}
        and len(argv) >= 3
        and argv[1] == "-m"
    ):
        if executable in {"python", "python3"} and len(argv) >= 3:
            module = str(argv[2])
            if module == "compileall":
                return None
            tool = module
        else:
            module = "pytest"
            tool = "pytest"
    else:
        return None

    if module is not None:
        command = [
            "docker",
            "run",
            "--rm",
            docker_image,
            "python",
            "-c",
            (
                "import importlib.util,sys;"
                f"sys.exit(0 if importlib.util.find_spec({module!r}) else 1)"
            ),
        ]

    if command is None:
        return tool
    try:
        completed = subprocess.run(
            command,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=5,
            check=False,
        )
        if completed.returncode == 0:
            return None
        # 1 means the explicit executable/module check failed. Docker's own
        # startup and entrypoint failures use other status codes (125-127).
        return tool if completed.returncode == 1 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def run_in_sandbox(
    command: str | Sequence[str],
    cwd: str | Path,
    timeout: float,
    workspace_root: str | Path,
    docker_image: str | None = None,
) -> SandboxResult:
    """Run argv in Docker, or host only with the explicit POC opt-in."""
    if docker_image is None:
        docker_image = validation_docker_image()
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
        relative_cwd = working_directory.relative_to(workspace)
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
        missing_tool = _missing_docker_tool(docker_image, argv)
        if missing_tool is not None:
            return SandboxResult(
                exit_code=127,
                stdout="",
                stderr=f"docker sandbox missing required tool: {missing_tool}",
                duration=time.perf_counter() - started,
                timestamp=_timestamp(),
            )

        container_cwd = "/workspace"
        if relative_cwd != Path("."):
            container_cwd += "/" + "/".join(relative_cwd.parts)
        container_name = f"crewai-validation-{uuid4().hex}"
        docker_argv = [
            "docker",
            "run",
            "--rm",
            "--name",
            container_name,
            "--network",
            "none",
            "--cpus",
            "1",
            "--memory",
            "1g",
            "--pids-limit",
            "128",
            "-v",
            f"{workspace}:{'/workspace'}",
            "-w",
            container_cwd,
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
            try:
                subprocess.run(
                    ["docker", "stop", container_name],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=5,
                    check=False,
                )
            except (OSError, subprocess.TimeoutExpired):
                pass
            return SandboxResult(
                exit_code=124,
                stdout=(
                    exc.stdout.decode()
                    if isinstance(exc.stdout, bytes)
                    else (exc.stdout or "")
                ),
                stderr=(
                    exc.stderr.decode()
                    if isinstance(exc.stderr, bytes)
                    else (exc.stderr or "")
                ),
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

    safe_env = os.environ.copy()
    for name in list(safe_env):
        if _is_secret_env_name(name):
            safe_env.pop(name, None)

    try:
        completed = subprocess.run(
            argv,
            cwd=str(working_directory),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            shell=False,
            env=safe_env,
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
