"""Project profile contract for stack-specific SDLC behavior."""

from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from crewai_sdlc_poc.agents import AgentRoster
    from crewai_sdlc_poc.tasks import DesignOutput, StageTasks

CheckSpec = tuple[str, Sequence[str], float]


@runtime_checkable
class ProjectProfile(Protocol):
    """Stack-specific pieces the generic SDLC Flow delegates to."""

    name: str
    app_directory: str

    def build_tasks(self, agents: "AgentRoster") -> "StageTasks": ...

    def validate_design(self, output: "DesignOutput") -> list[str]: ...

    def validation_checks(self) -> tuple[CheckSpec, ...]: ...

    def allowed_commands(self) -> tuple[str, ...]: ...

    def write_readiness_probe(self, app_directory: Path) -> Path | None: ...
