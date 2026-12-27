from dataclasses import dataclass
from typing import Any, Literal

from crewai_sdlc_poc.tools.sandbox_tools import SandboxResult

MAX_REPAIR_ATTEMPTS = 3

# Backward-compatible name for callers that use the conceptual CommandResult interface.
CommandResult = SandboxResult


@dataclass(frozen=True)
class RepairDecision:
    action: Literal["repair", "complete", "escalate"]
    retry_count: int
    evidence: str = ""


# Alternate descriptive name retained for policy consumers.
RetryDecision = RepairDecision


def can_repair(retry_count: int) -> bool:
    """Return whether another repair attempt is allowed."""
    return 0 <= retry_count < MAX_REPAIR_ATTEMPTS


def format_command_result(result: Any, name: str = "command") -> str:
    """Render real command output for Developer repair evidence."""
    if isinstance(result, dict):
        exit_code = result.get("exit_code", "")
        stdout = result.get("stdout", "")
        stderr = result.get("stderr", "")
        timed_out = result.get("timed_out", False)
        command = result.get("command", [])
    else:
        exit_code = getattr(result, "exit_code", "")
        stdout = getattr(result, "stdout", "")
        stderr = getattr(result, "stderr", "")
        timed_out = getattr(result, "timed_out", False)
        command = getattr(result, "command", [])

    command_text = " ".join(str(part) for part in command) if command else name
    return (
        f"[{name}] exit={exit_code} timed_out={timed_out}\n"
        f"$ {command_text}\n"
        f"stdout:\n{stdout}\n"
        f"stderr:\n{stderr}"
    )


def decide_repair(result: Any, retry_count: int) -> RepairDecision:
    """Decide whether a successful command completes or a failed command is repaired/escalated."""
    if isinstance(result, dict):
        exit_code = int(result.get("exit_code", 1))
        timed_out = bool(result.get("timed_out", False))
    else:
        exit_code = int(getattr(result, "exit_code", 1))
        timed_out = bool(getattr(result, "timed_out", False))

    if exit_code == 0 and not timed_out:
        return RepairDecision(action="complete", retry_count=retry_count)

    evidence = format_command_result(result)
    if can_repair(retry_count):
        return RepairDecision(action="repair", retry_count=retry_count, evidence=evidence)
    return RepairDecision(action="escalate", retry_count=retry_count, evidence=evidence)


def should_retry(result: Any, retry_count: int) -> bool:
    return decide_repair(result, retry_count).action == "repair"


def repair_decision(result: Any, retry_count: int) -> RepairDecision:
    return decide_repair(result, retry_count)
