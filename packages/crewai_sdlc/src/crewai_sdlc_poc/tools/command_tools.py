"""Allowlisted command execution tools."""

from collections.abc import Iterable, Sequence
from pathlib import Path

from .sandbox_tools import SandboxResult, run_in_sandbox

DEFAULT_ALLOWED_COMMANDS = ("python", "py", "pytest", "ruff", "uvicorn", "git")


def _normalize_command(command: str | Sequence[str]) -> list[str]:
    if isinstance(command, str):
        import shlex

        return shlex.split(command, posix=True)
    return [str(part) for part in command]


def _is_allowed(argv: Sequence[str], allowed_commands: Iterable[str]) -> bool:
    if not argv:
        return False
    executable = Path(argv[0]).name.lower()
    allowed = {Path(str(name)).name.lower() for name in allowed_commands}
    if executable not in allowed:
        return False

    # Keep the POC allowlist limited to the required operations.
    if executable in {"python", "py"}:
        return (
            len(argv) >= 3
            and argv[1] == "-m"
            and argv[2] in {"compileall", "pytest", "ruff"}
        )
    if executable == "pytest":
        return True
    if executable == "ruff":
        return len(argv) >= 2 and argv[1] in {"check", "format"}
    if executable == "uvicorn":
        return True
    if executable == "git":
        return len(argv) >= 2 and argv[1] in {"status", "--version", "diff"}
    # Any other executable is allowed only when a profile explicitly allowlists it.
    return True


def run_allowlisted_command(
    command: str | Sequence[str],
    cwd: str | Path,
    timeout: float,
    allowed_commands: Iterable[str] = DEFAULT_ALLOWED_COMMANDS,
    workspace_root: str | Path | None = None,
) -> SandboxResult:
    """Execute only an allowlisted argv command with exact process capture."""
    argv = _normalize_command(command)
    if not _is_allowed(argv, allowed_commands):
        from datetime import datetime, timezone

        return SandboxResult(
            exit_code=126,
            stdout="",
            stderr="command rejected: command or subcommand is not allowlisted",
            duration=0.0,
            timestamp=datetime.now(timezone.utc).isoformat(),
        )

    root = Path(workspace_root or cwd).resolve()
    return run_in_sandbox(argv, cwd=cwd, timeout=timeout, workspace_root=root)
