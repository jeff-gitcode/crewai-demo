"""CrewAI Flow orchestration for the SDLC workflow and its Langfuse trace boundary.

The Flow owns stage transitions, approval pauses, bounded repair, and persistence. Agents
only produce structured stage output; every pass/fail decision is made deterministically.
"""

import logging
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TypeVar

from crewai.flow.flow import Flow, listen, router, start
from langfuse import Langfuse, propagate_attributes

from crewai_sdlc_poc.crews.sdlc_crews import StageRunner
from crewai_sdlc_poc.policies import retry_policy
from crewai_sdlc_poc.policies.retry_policy import can_repair, format_command_result
from crewai_sdlc_poc.policies.review_policy import blocking_findings, review_evidence
from crewai_sdlc_poc.state import (
    ApprovalDecision,
    StageStatus,
    WorkflowState,
    WorkflowStatus,
)
from crewai_sdlc_poc.storage import load_state, save_state
from crewai_sdlc_poc.tasks import DesignOutput, RequirementsOutput, ReviewOutput
from crewai_sdlc_poc.tools.command_tools import run_allowlisted_command
from crewai_sdlc_poc.tools.file_tools import read_text, write_text
from crewai_sdlc_poc.tools.sandbox_tools import SandboxResult
from crewai_sdlc_poc.tracing import DEFAULT_ENVIRONMENT, LangfuseConfig, flush_langfuse

SPAN_NAME = "crewai-sdlc-run"

MAX_REPAIR_ATTEMPTS = retry_policy.MAX_REPAIR_ATTEMPTS
APP_DIRECTORY = "app"
WORKFLOW_FILE = "workflow.json"
OBJECTIVE_FILE = "objective.txt"
TOOL_FAILURE_EXIT_CODES = frozenset({125, 126, 127})
HUMAN_INTERVENTION_STATUS = "HUMAN_INTERVENTION_REQUIRED"
TOOL_FAILURE_STATUS = "TOOL_FAILURE"

_SYNTAX_CHECK = ("syntax", ["python", "-m", "compileall", "-q", "."], 120.0)
_VALIDATION_CHECKS = (
    _SYNTAX_CHECK,
    ("lint", ["ruff", "check", "--extend-ignore", "EXE002", "."], 120.0),
    ("tests", ["pytest", "-q"], 300.0),
)
READINESS_TEST_FILE = "test_readiness.py"
_READINESS_CHECK = ("readiness", ["pytest", "-q", READINESS_TEST_FILE], 120.0)
# Orchestrator-owned probe: readiness means the generated app imports and serves its
# OpenAPI document through the ASGI stack. It is fixed text, never LLM output.
_READINESS_PROBE = """from fastapi.testclient import TestClient


def test_application_is_ready():
    from main import app

    with TestClient(app) as client:
        response = client.get("/openapi.json")
    assert response.status_code == 200
"""

logger = logging.getLogger(__name__)

T = TypeVar("T")
CommandRunner = Callable[..., SandboxResult]


class UpstreamArtifactError(RuntimeError):
    """Raised when a stage needs an upstream artifact that was never produced or is missing."""


class SDLCFlowState(WorkflowState):
    """WorkflowState plus the ``id`` field CrewAI Flow requires; ``workflow_id`` stays canonical."""

    id: str = ""


def workflow_dir(state_root: str | Path, workflow_id: str) -> Path:
    return Path(state_root) / workflow_id


def workflow_file(state_root: str | Path, workflow_id: str) -> Path:
    return workflow_dir(state_root, workflow_id) / WORKFLOW_FILE


def create_workflow(state_root: str | Path, objective: str) -> WorkflowState:
    """Create and persist a new pending workflow that stores its objective as an artifact."""
    state = WorkflowState()
    directory = workflow_dir(state_root, state.workflow_id)
    write_text(directory, OBJECTIVE_FILE, objective)
    state.artifact_paths["objective"] = OBJECTIVE_FILE
    save_state(state, workflow_file(state_root, state.workflow_id))
    return state


def run_workflow(
    state_root: str | Path,
    workflow_id: str,
    runner: StageRunner,
    command_runner: CommandRunner | None = None,
) -> WorkflowState:
    """Resume a persisted workflow until it completes, fails, or pauses for approval."""
    stored = load_state(workflow_file(state_root, workflow_id))
    flow = SDLCFlow(
        runner=runner,
        state_root=Path(state_root),
        command_runner=command_runner or run_allowlisted_command,
    )
    flow.kickoff(inputs={**stored.model_dump(), "id": stored.workflow_id})
    return WorkflowState.model_validate(flow.state.model_dump(exclude={"id"}))


def validate_requirements(output: RequirementsOutput) -> list[str]:
    problems = []
    if not output.summary.strip():
        problems.append("summary is blank")
    for item in [*output.functional_requirements, *output.acceptance_criteria]:
        if not item.strip():
            problems.append("requirement or acceptance criterion is blank")
            break
    return problems


def validate_design(output: DesignOutput) -> list[str]:
    problems = []
    for endpoint in output.endpoints:
        label = f"{endpoint.method} {endpoint.path}"
        if "{" in endpoint.path and 404 not in endpoint.error_statuses:
            problems.append(f"{label} takes an identifier but does not declare 404")
        if endpoint.method.upper() in {"POST", "PUT"} and 422 not in endpoint.error_statuses:
            problems.append(f"{label} accepts a body but does not declare 422")
        if not 200 <= endpoint.success_status < 300:
            problems.append(f"{label} declares non-success status {endpoint.success_status}")
    return problems


def render_requirements(output: RequirementsOutput) -> str:
    functional = "\n".join(f"- {item}" for item in output.functional_requirements)
    criteria = "\n".join(f"- {item}" for item in output.acceptance_criteria)
    return (
        f"# Requirements\n\n## Summary\n\n{output.summary}\n\n"
        f"## Functional requirements\n\n{functional}\n\n"
        f"## Acceptance criteria\n\n{criteria}\n"
    )


def render_design(output: DesignOutput) -> str:
    endpoints = "\n".join(
        f"- {endpoint.method} {endpoint.path} -> {endpoint.success_status}; "
        f"errors {endpoint.error_statuses}: {endpoint.description}"
        for endpoint in output.endpoints
    )
    models = "\n".join(f"- {model}" for model in output.data_models)
    handling = "\n".join(f"- {item}" for item in output.error_handling)
    return (
        f"# Design\n\n## Summary\n\n{output.summary}\n\n"
        f"## Endpoints\n\n{endpoints}\n\n"
        f"## Data models\n\n{models}\n\n"
        f"## Error handling\n\n{handling}\n"
    )


def with_revision_feedback(evidence: str, feedback: str) -> str:
    """Append queued rejection feedback to the inputs of a revision kickoff."""
    feedback = feedback.strip()
    if not feedback:
        return evidence
    return f"{evidence}\n\n## Revision feedback\n{feedback}".strip()


def completion_gaps(state: WorkflowState) -> list[str]:
    """Return every unmet completion condition; an empty list means completion is allowed."""
    gaps = []
    if state.requirements_approval != ApprovalDecision.APPROVED:
        gaps.append("requirements are not approved")
    if state.architecture_approval != ApprovalDecision.APPROVED:
        gaps.append("architecture is not approved")
    if state.final_approval != ApprovalDecision.APPROVED:
        gaps.append("final approval is not recorded")
    if state.implementation_status != "generated":
        gaps.append("API implementation does not exist")
    if not state.test_results.get("passed"):
        gaps.append("automated tests have not passed")
    if not state.test_results.get("readiness_passed"):
        gaps.append("application readiness has not been verified")
    if not state.review_result:
        gaps.append("code review has not been recorded")
    elif state.review_result.get("blocking"):
        gaps.append("code review has blocking findings")
    return gaps


def _entry_route(state: WorkflowState) -> str:
    """Pick the next step from persisted state so a resume never skips an approval gate."""
    if state.status in {WorkflowStatus.COMPLETED, WorkflowStatus.FAILED}:
        return "halt"
    if state.stage == StageStatus.REQUIREMENTS:
        return "requirements"
    if state.stage == StageStatus.ARCHITECTURE:
        if state.status == WorkflowStatus.WAITING_ARCHITECTURE_APPROVAL:
            if state.architecture_approval == ApprovalDecision.APPROVED:
                return "implementation"
            return "pause"
        return "architecture"
    if state.stage == StageStatus.IMPLEMENTATION:
        return "implementation"
    if state.stage == StageStatus.QA:
        return "qa"
    if state.stage == StageStatus.REVIEW:
        if state.status == WorkflowStatus.WAITING_FINAL_APPROVAL:
            if state.final_approval == ApprovalDecision.APPROVED:
                return "complete"
            return "pause"
        return "remediate"
    return "halt"


def _status_of_outcome(state: WorkflowState) -> str:
    return "continue" if state.status != WorkflowStatus.FAILED else "halt"


@dataclass(frozen=True)
class _Validation:
    passed: bool
    readiness_passed: bool
    tool_failure: dict[str, Any] | None
    evidence: str


def write_readiness_probe(app_directory: Path) -> Path:
    """Write the fixed readiness test into the generated app directory."""
    return write_text(app_directory, READINESS_TEST_FILE, _READINESS_PROBE)


class SDLCFlow(Flow[SDLCFlowState]):
    """Typed SDLC flow: explicit stage listeners, deterministic routers, and approval pauses."""

    initial_state = SDLCFlowState
    suppress_flow_events: bool = True
    runner: Any
    state_root: Path
    command_runner: Any = run_allowlisted_command

    @start()
    def entry(self) -> None:
        return None

    @router(entry)
    def route_entry(self) -> str:
        return _entry_route(self.state)

    @listen("requirements")
    def requirements_stage(self) -> None:
        with self._guard("requirements"):
            objective = self._read_artifact("objective")
            output = self.runner.requirements(objective=objective)
            problems = validate_requirements(output)
            if problems:
                self._fail("requirements", {"problems": problems})
                return
            self.state.artifact_paths["requirements"] = self._write_markdown(
                "requirements", render_requirements(output)
            )
            self.state.set_requirements_approval(ApprovalDecision.APPROVED)
            self.state.advance_stage(StageStatus.ARCHITECTURE)
            self._persist()

    @router(requirements_stage)
    def gate_requirements(self) -> str:
        return "architecture" if _status_of_outcome(self.state) == "continue" else "halt"

    @listen("architecture")
    def architecture_stage(self) -> None:
        with self._guard("architecture"):
            self.state.transition_status(WorkflowStatus.RUNNING)
            objective = self._read_artifact("objective")
            feedback = self._revision_feedback()
            requirements = with_revision_feedback(self._read_artifact("requirements"), feedback)
            output = self.runner.design(objective=objective, requirements=requirements)
            if feedback:
                self._consume_revision_feedback()
            problems = validate_design(output)
            if problems:
                self._fail("architecture", {"problems": problems})
                return
            self.state.artifact_paths["design"] = self._write_markdown(
                "design", render_design(output)
            )
            self.state.transition_status(WorkflowStatus.WAITING_ARCHITECTURE_APPROVAL)
            self._persist()

    @listen("implementation")
    def implementation_stage(self) -> None:
        with self._guard("implementation"):
            if self.state.architecture_approval != ApprovalDecision.APPROVED:
                raise PermissionError("implementation requires approved architecture")
            self.state.transition_status(WorkflowStatus.RUNNING)
            self._enter(StageStatus.IMPLEMENTATION)
            objective = self._read_artifact("objective")
            requirements = self._read_artifact("requirements")
            design = self._read_artifact("design")
            output = self.runner.implementation(
                objective=objective, requirements=requirements, design=design
            )
            self._write_sources("implementation", output.files)
            self.state.implementation_status = "generated"
            self._persist()

    @router(implementation_stage)
    def gate_implementation(self) -> str:
        return "qa" if _status_of_outcome(self.state) == "continue" else "halt"

    @listen("qa")
    def qa_stage(self) -> None:
        with self._guard("qa"):
            self.state.transition_status(WorkflowStatus.RUNNING)
            self._enter(StageStatus.QA)
            objective = self._read_artifact("objective")
            output = self.runner.tests(
                objective=objective,
                requirements=self._read_artifact("requirements"),
                design=self._read_artifact("design"),
                implementation=self._implementation_text(),
            )
            self._write_sources("tests", output.files)
            self._persist()

    @router(qa_stage)
    def gate_qa(self) -> str:
        return "remediate" if _status_of_outcome(self.state) == "continue" else "halt"

    @listen("remediate")
    def remediation_stage(self) -> None:
        """Validate, repair within the attempt budget, and review until the gates pass."""
        with self._guard("remediation"):
            self.state.transition_status(WorkflowStatus.RUNNING)
            revision_feedback = self._revision_feedback()
            while True:
                validation = self._validate()
                if validation.tool_failure is not None:
                    # No revision kickoff used the feedback; keep it queued for a later resume.
                    self._fail_tool(validation.tool_failure)
                    return
                if not validation.passed:
                    evidence = with_revision_feedback(validation.evidence, revision_feedback)
                    if not self._can_repair():
                        self._escalate("validation", evidence)
                        self._consume_revision_feedback()
                        return
                    self._repair(evidence)
                    self._consume_revision_feedback()
                    continue

                blocking_evidence = self._review(feedback=revision_feedback)
                self._consume_revision_feedback()
                if blocking_evidence is None:
                    return
                evidence = with_revision_feedback(blocking_evidence, revision_feedback)
                if not self._can_repair():
                    self._escalate("review", evidence)
                    return
                self._repair(evidence)

    @router(remediation_stage)
    def gate_remediation(self) -> str:
        return "final_gate" if _status_of_outcome(self.state) == "continue" else "halt"

    @listen("final_gate")
    def final_gate_stage(self) -> None:
        with self._guard("final_gate"):
            self.state.transition_status(WorkflowStatus.WAITING_FINAL_APPROVAL)
            self._persist()

    @listen("complete")
    def completion_stage(self) -> None:
        with self._guard("completion"):
            gaps = completion_gaps(self.state)
            if gaps:
                self._fail("completion", {"unmet": gaps})
                return
            self.state.advance_stage(StageStatus.COMPLETED)
            self.state.transition_status(WorkflowStatus.COMPLETED)
            self._persist()

    def _validate(self) -> _Validation:
        write_readiness_probe(self._app_directory)
        checks: list[dict[str, Any]] = []
        tool_failure: dict[str, Any] | None = None
        for name, argv, timeout in (*_VALIDATION_CHECKS, _READINESS_CHECK):
            result = self.command_runner(
                argv,
                cwd=self._app_directory,
                timeout=timeout,
                workspace_root=self._app_directory,
            )
            record = {"name": name, "command": list(argv), **result.model_dump()}
            record["passed"] = result.exit_code == 0 and not result.timed_out
            checks.append(record)
            if result.exit_code in TOOL_FAILURE_EXIT_CODES and not result.timed_out:
                tool_failure = record
                break

        readiness_passed = any(c["name"] == "readiness" and c["passed"] for c in checks)
        passed = (
            tool_failure is None
            and all(c["passed"] for c in checks)
            and len(checks) == len(_VALIDATION_CHECKS) + 1
        )
        evidence = "\n\n".join(_format_failure(c) for c in checks if not c["passed"])
        self.state.test_results = {
            "passed": passed,
            "readiness_passed": readiness_passed,
            "tool_failure": tool_failure is not None,
            "checks": checks,
        }
        self._persist()
        return _Validation(passed, readiness_passed, tool_failure, evidence)

    def _review(self, feedback: str = "") -> str | None:
        """Run the review; return blocking-finding evidence, or None when review is clean.

        Rejection feedback is passed to the reviewer as part of the implementation input
        and recorded in the review result so a clean re-review still acts on the human's
        stated reason instead of silently dropping it.
        """
        self._enter(StageStatus.REVIEW)
        output: ReviewOutput = self.runner.review(
            requirements=self._read_artifact("requirements"),
            design=self._read_artifact("design"),
            implementation=with_revision_feedback(self._implementation_text(), feedback),
            tests=self._tests_text(),
        )
        blocking = blocking_findings(output.findings)
        self.state.review_result = {
            "summary": output.summary,
            "blocking": bool(blocking),
            "findings": [finding.model_dump() for finding in output.findings],
            "revision_feedback": feedback,
        }
        self._persist()
        if not blocking:
            return None
        return review_evidence(blocking)

    def _revision_feedback(self) -> str:
        """Read queued rejection feedback without clearing it from persisted state."""
        details = self.state.error_details
        if not isinstance(details, dict) or not details.get("revision_required"):
            return ""
        return str(details.get("feedback", "")).strip()

    def _consume_revision_feedback(self) -> None:
        """Clear rejection feedback only after a revision kickoff has used it."""
        details = self.state.error_details
        if not isinstance(details, dict) or not details.get("revision_required"):
            return
        details.pop("revision_required", None)
        details.pop("feedback", None)
        self.state.error_details = details
        self._persist()

    def _repair(self, evidence: str) -> None:
        self.state.increment_retry()
        output = self.runner.repair(
            objective=self._read_artifact("objective"),
            requirements=self._read_artifact("requirements"),
            design=self._read_artifact("design"),
            implementation=self._implementation_text(),
            failure_evidence=evidence,
        )
        self._write_sources("implementation", output.files)
        self.state.implementation_status = "generated"
        self._persist()

    def _can_repair(self) -> bool:
        return can_repair(self.state.retry_count)

    def _escalate(self, stage: str, evidence: str) -> None:
        self.state.mark_failed(
            {
                "status": HUMAN_INTERVENTION_STATUS,
                "stage": stage,
                "retry_count": self.state.retry_count,
                "evidence": evidence,
            }
        )
        self._persist()

    def _fail_tool(self, record: dict[str, Any]) -> None:
        details: dict[str, Any] = {
            "status": TOOL_FAILURE_STATUS,
            "check": record["name"],
            "exit_code": record["exit_code"],
            "stdout": record["stdout"],
            "stderr": record["stderr"],
        }
        feedback = self._revision_feedback()
        if feedback:
            details["revision_required"] = True
            details["feedback"] = feedback
        self.state.mark_failed(details)
        self._persist()

    def _fail(self, stage: str, details: dict[str, Any]) -> None:
        self.state.mark_failed({"stage": stage, **details})
        self._persist()

    def _enter(self, target: StageStatus) -> None:
        """Advance to the target stage; the Flow never moves backwards or skips a stage."""
        if self.state.stage != target:
            self.state.advance_stage(target)

    @property
    def _directory(self) -> Path:
        return workflow_dir(self.state_root, self.state.workflow_id)

    @property
    def _app_directory(self) -> Path:
        return self._directory / APP_DIRECTORY

    def _read_artifact(self, key: str) -> str:
        relative = self.state.artifact_paths.get(key)
        if relative is None or not (self._directory / relative).is_file():
            raise UpstreamArtifactError(f"upstream artifact '{key}' is missing")
        return read_text(self._directory, relative)

    def _implementation_text(self) -> str:
        return self._source_text("implementation")

    def _tests_text(self) -> str:
        return self._source_text("tests")

    def _source_text(self, prefix: str) -> str:
        keys = [key for key in self.state.artifact_paths if key.startswith(f"{prefix}:")]
        if not keys:
            raise UpstreamArtifactError(f"upstream artifact '{prefix}' is missing")
        return "\n\n".join(
            f"--- {self.state.artifact_paths[key]} ---\n"
            f"{read_text(self._directory, self.state.artifact_paths[key])}"
            for key in keys
        )

    def _write_markdown(self, name: str, text: str) -> str:
        filename = f"{name}.md"
        write_text(self._directory, filename, text)
        return filename

    def _write_sources(self, prefix: str, files: list[Any]) -> None:
        for source in files:
            write_text(self._app_directory, source.path, source.content)
            relative = (Path(APP_DIRECTORY) / source.path).as_posix()
            self.state.artifact_paths[f"{prefix}:{source.path}"] = relative
        self._persist()

    def _persist(self) -> None:
        persisted = WorkflowState.model_validate(self.state.model_dump(exclude={"id"}))
        save_state(persisted, workflow_file(self.state_root, self.state.workflow_id))

    @contextmanager
    def _guard(self, stage: str):
        """Record unexpected stage errors as FAILED and re-raise them loudly."""
        try:
            yield
        except Exception as exc:
            if self.state.status not in {WorkflowStatus.COMPLETED, WorkflowStatus.FAILED}:
                self.state.mark_failed(
                    {"stage": stage, "error": type(exc).__name__, "message": str(exc)}
                )
            self._persist()
            raise


def _format_failure(record: dict[str, Any]) -> str:
    return format_command_result(record, name=record["name"])


def trace_kickoff(
    client: Langfuse,
    workflow_id: str,
    kickoff: Callable[[], T],
    *,
    environment: str = DEFAULT_ENVIRONMENT,
) -> T:
    """Run ``kickoff`` inside a ``crewai-sdlc-run`` observation and flush afterwards.

    Only the workflow ID and environment are attached to the trace; the kickoff
    payload and result are deliberately kept out of trace metadata. The kickoff
    runs exactly once and its result or exception is passed through unchanged, so
    approval and retry behavior stay with the flow.
    """
    metadata = {"workflow_id": workflow_id, "environment": environment}
    try:
        with (
            client.start_as_current_observation(name=SPAN_NAME, as_type="span"),
            propagate_attributes(metadata=metadata, environment=environment),
        ):
            return kickoff()
    finally:
        _flush_quietly(client)


def run_traced_kickoff(
    client: Langfuse,
    config: LangfuseConfig,
    workflow_id: str,
    kickoff: Callable[[], T],
) -> T:
    """Trace a kickoff using the environment from the Langfuse configuration."""
    return trace_kickoff(client, workflow_id, kickoff, environment=config.environment)


def _flush_quietly(client: Langfuse) -> None:
    # A tracing failure must not replace the kickoff outcome or its exception.
    try:
        flush_langfuse(client)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Langfuse flush failed: %s", type(exc).__name__)
