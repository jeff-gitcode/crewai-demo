import json
import subprocess
import sys
from unittest.mock import MagicMock

import pytest

from crewai_sdlc_poc import cli
from crewai_sdlc_poc.flows import sdlc_flow
from crewai_sdlc_poc.flows.sdlc_flow import (
    MAX_REPAIR_ATTEMPTS,
    UpstreamArtifactError,
    create_workflow,
    run_traced_kickoff,
    run_workflow,
    trace_kickoff,
    workflow_dir,
    workflow_file,
    write_readiness_probe,
)
from crewai_sdlc_poc.state import ApprovalDecision, StageStatus, WorkflowStatus
from crewai_sdlc_poc.storage import load_state
from crewai_sdlc_poc.tasks import (
    ApiEndpoint,
    DesignOutput,
    GeneratedTestsOutput,
    ImplementationOutput,
    RepairOutput,
    RequirementsOutput,
    ReviewFinding,
    ReviewOutput,
    SourceFile,
)
from crewai_sdlc_poc.tools import SandboxResult, apply_approval
from crewai_sdlc_poc.tracing import LangfuseConfig

PUBLIC_KEY = "pk-lf-test-public"
SECRET_KEY = "sk-lf-test-secret"
TIMESTAMP = "2026-01-01T00:00:00+00:00"


@pytest.fixture(autouse=True)
def _disable_crewai_trace_prompt(monkeypatch):
    monkeypatch.setenv("CREWAI_TRACING_ENABLED", "false")


def _requirements(summary="Todo API"):
    return RequirementsOutput(
        summary=summary,
        functional_requirements=["CRUD todos"],
        acceptance_criteria=["GET /todos returns 200"],
    )


def _design(item_route_has_404=True):
    item_errors = [404] if item_route_has_404 else []
    return DesignOutput(
        summary="FastAPI in-memory service",
        endpoints=[
            ApiEndpoint(method="GET", path="/todos", description="list", success_status=200),
            ApiEndpoint(
                method="GET",
                path="/todos/{id}",
                description="get",
                success_status=200,
                error_statuses=item_errors,
            ),
            ApiEndpoint(
                method="POST",
                path="/todos",
                description="create",
                success_status=201,
                error_statuses=[422],
            ),
        ],
        data_models=["Todo"],
        error_handling=["404 for unknown ids", "422 for invalid bodies"],
    )


def _implementation():
    return ImplementationOutput(
        summary="single module",
        files=[SourceFile(path="main.py", content="app = object()\n")],
    )


def _tests():
    return GeneratedTestsOutput(
        files=[SourceFile(path="test_main.py", content="def test_ok():\n    assert True\n")],
        covered_acceptance_criteria=["GET /todos returns 200"],
    )


def _review(blocking=False):
    findings = (
        [ReviewFinding(severity="blocking", location="main.py", description="unsafe input")]
        if blocking
        else []
    )
    return ReviewOutput(summary="review", findings=findings)


class FakeRunner:
    """Stands in for the CrewAI stage crews so orchestration tests make no LLM calls."""

    def __init__(self, reviews=None, design=None, requirements=None):
        self.calls: list[str] = []
        self.evidence: list[str] = []
        self.design_requirements: list[str] = []
        self.review_implementations: list[str] = []
        self.reviews = list(reviews) if reviews else [_review()]
        self._design = design
        self._requirements = requirements

    def requirements(self, objective):
        self.calls.append("requirements")
        assert "Build" in objective
        return self._requirements or _requirements()

    def design(self, objective, requirements):
        self.calls.append("design")
        self.design_requirements.append(requirements)
        assert "GET /todos returns 200" in requirements
        return self._design or _design()

    def implementation(self, objective, requirements, design):
        self.calls.append("implementation")
        assert "FastAPI" in design
        return _implementation()

    def tests(self, objective, requirements, design, implementation):
        self.calls.append("tests")
        assert "main.py" in implementation
        return _tests()

    def repair(self, objective, requirements, design, implementation, failure_evidence):
        self.calls.append("repair")
        self.evidence.append(failure_evidence)
        return RepairOutput(
            root_cause="defect", files=[SourceFile(path="main.py", content="app = 1\n")]
        )

    def review(self, requirements, design, implementation, tests):
        self.calls.append("review")
        self.review_implementations.append(implementation)
        assert "test_main.py" in tests
        return self.reviews.pop(0) if len(self.reviews) > 1 else self.reviews[0]


def _result(exit_code, stdout="", stderr="", timed_out=False):
    return SandboxResult(
        exit_code=exit_code,
        stdout=stdout,
        stderr=stderr,
        duration=0.1,
        timestamp=TIMESTAMP,
        timed_out=timed_out,
    )


PASS = _result(0, stdout="ok")
TIMED_OUT = _result(124, timed_out=True)
_CHECK_BY_EXECUTABLE = {"compileall": "syntax", "ruff": "lint", "pytest": "tests"}


class FakeCommands:
    """Scripted command runner keyed by validation check; the last script entry repeats."""

    def __init__(self, **scripts):
        defaults = {"syntax": [PASS], "lint": [PASS], "tests": [PASS], "readiness": [PASS]}
        self.scripts = {**defaults, **{k: list(v) for k, v in scripts.items()}}
        self.calls: list[str] = []

    def __call__(self, command, cwd, timeout, workspace_root=None, **_):
        argv = list(command)
        if "test_readiness.py" in argv:
            check = "readiness"
        else:
            check = next(
                _CHECK_BY_EXECUTABLE[part] for part in argv if part in _CHECK_BY_EXECUTABLE
            )
        self.calls.append(check)
        queue = self.scripts[check]
        return queue.pop(0) if len(queue) > 1 else queue[0]


def _raise_stage_failed():
    raise RuntimeError("stage failed")


def _approve(tmp_path, workflow_id, kind, action="APPROVE"):
    if action == "REJECT":
        from crewai_sdlc_poc.cli import apply_architecture_rejection
        from crewai_sdlc_poc.storage import load_state, save_state

        state = load_state(workflow_file(tmp_path, workflow_id))
        state = apply_architecture_rejection(
            state,
            feedback="Revise the architecture.",
            final=(kind == "final"),
        )
        save_state(state, workflow_file(tmp_path, workflow_id))
        return
    apply_approval(workflow_file(tmp_path, workflow_id), kind, action)


def _pause_at_architecture(tmp_path, runner, commands):
    state = create_workflow(tmp_path, "Build a Todo API")
    paused = run_workflow(tmp_path, state.workflow_id, runner, command_runner=commands)
    assert paused.status == WorkflowStatus.WAITING_ARCHITECTURE_APPROVAL
    return state.workflow_id


def _pause_at_final(tmp_path, runner, commands):
    workflow_id = _pause_at_architecture(tmp_path, runner, commands)
    _approve(tmp_path, workflow_id, "architecture")
    paused = run_workflow(tmp_path, workflow_id, runner, command_runner=commands)
    assert paused.status == WorkflowStatus.WAITING_FINAL_APPROVAL
    return workflow_id


class Recorder:
    """Records ordered events from a fake Langfuse client and propagation context."""

    def __init__(self):
        self.events = []
        self.observation_kwargs = None
        self.propagated_kwargs = None
        self.client = MagicMock(name="langfuse-client")
        self.client.start_as_current_observation.side_effect = self._observation
        self.client.flush.side_effect = lambda: self.events.append("flush")

    def _observation(self, **kwargs):
        self.observation_kwargs = kwargs
        return self._context("observation")

    def propagate(self, **kwargs):
        self.propagated_kwargs = kwargs
        return self._context("propagate")

    def _context(self, label):
        recorder = self

        class Context:
            def __enter__(self):
                recorder.events.append(f"enter {label}")

            def __exit__(self, *exc_info):
                recorder.events.append(f"exit {label}")
                return False

        return Context()


@pytest.fixture
def recorder(monkeypatch):
    recorder = Recorder()
    monkeypatch.setattr(sdlc_flow, "propagate_attributes", recorder.propagate)
    return recorder


@pytest.fixture
def config():
    return LangfuseConfig(
        base_url="http://localhost:3000",
        public_key=PUBLIC_KEY,
        secret_key=SECRET_KEY,
        environment="staging",
    )


def test_trace_kickoff_creates_named_observation_and_flushes(recorder):
    def kickoff():
        recorder.events.append("kickoff")
        return {"approved": True}

    result = trace_kickoff(recorder.client, "workflow-001", kickoff, environment="local")

    assert result == {"approved": True}
    assert recorder.observation_kwargs["name"] == "crewai-sdlc-run"
    assert recorder.events == [
        "enter observation",
        "enter propagate",
        "kickoff",
        "exit propagate",
        "exit observation",
        "flush",
    ]
    recorder.client.flush.assert_called_once_with()


def test_trace_kickoff_propagates_workflow_id_and_environment_only(recorder):
    trace_kickoff(recorder.client, "workflow-001", lambda: "secret-result", environment="staging")

    assert recorder.propagated_kwargs == {
        "metadata": {"workflow_id": "workflow-001", "environment": "staging"},
        "environment": "staging",
    }
    traced = repr((recorder.observation_kwargs, recorder.propagated_kwargs))
    assert "secret-result" not in traced
    assert "input" not in recorder.observation_kwargs
    assert "output" not in recorder.observation_kwargs


def test_trace_kickoff_flushes_and_reraises_the_original_error(recorder):
    error = RuntimeError("stage failed")
    calls = []

    def kickoff():
        calls.append(1)
        raise error

    with pytest.raises(RuntimeError) as raised:
        trace_kickoff(recorder.client, "workflow-001", kickoff)

    assert raised.value is error
    assert calls == [1]
    assert recorder.events[-3:] == ["exit propagate", "exit observation", "flush"]


def test_trace_kickoff_does_not_mask_kickoff_error_when_flush_fails(recorder):
    recorder.client.flush.side_effect = ConnectionError("langfuse down")

    with pytest.raises(RuntimeError, match="stage failed"):
        trace_kickoff(recorder.client, "workflow-001", _raise_stage_failed)


def test_trace_kickoff_returns_result_when_flush_fails(recorder):
    recorder.client.flush.side_effect = ConnectionError("langfuse down")

    assert trace_kickoff(recorder.client, "workflow-001", lambda: "done") == "done"


def test_run_traced_kickoff_uses_configured_environment(recorder, config):
    result = run_traced_kickoff(recorder.client, config, "workflow-001", lambda: 42)

    assert result == 42
    assert recorder.propagated_kwargs["environment"] == "staging"
    assert recorder.propagated_kwargs["metadata"] == {
        "workflow_id": "workflow-001",
        "environment": "staging",
    }
    traced = repr((recorder.observation_kwargs, recorder.propagated_kwargs))
    assert PUBLIC_KEY not in traced
    assert SECRET_KEY not in traced


def test_trace_cli_kickoff_initializes_tracing_before_kickoff(monkeypatch, recorder, config):
    initialize = MagicMock(
        side_effect=lambda cfg: recorder.events.append("initialize") or recorder.client
    )
    monkeypatch.setattr(cli, "initialize_langfuse", initialize)

    result = cli.trace_cli_kickoff(
        config, "workflow-001", lambda: recorder.events.append("kickoff") or "ok"
    )

    assert result == "ok"
    initialize.assert_called_once_with(config)
    assert recorder.events[0] == "initialize"
    assert recorder.events.index("kickoff") > 0
    assert recorder.events[-1] == "flush"


def test_readiness_timeout_is_not_treated_as_started(tmp_path):
    runner = FakeRunner()
    commands = FakeCommands(readiness=[TIMED_OUT])
    workflow_id = _pause_at_architecture(tmp_path, runner, commands)
    _approve(tmp_path, workflow_id, "architecture")

    escalated = run_workflow(tmp_path, workflow_id, runner, command_runner=commands)

    assert escalated.status == WorkflowStatus.FAILED
    assert escalated.test_results["readiness_passed"] is False
    assert escalated.error_details["status"] == "HUMAN_INTERVENTION_REQUIRED"
    assert "[readiness]" in escalated.error_details["evidence"]
    assert "timed_out=True" in escalated.error_details["evidence"]


def test_readiness_failure_is_repaired_then_passes(tmp_path):
    runner = FakeRunner()
    commands = FakeCommands(readiness=[_result(1, stderr="ImportError: no app"), PASS])
    workflow_id = _pause_at_architecture(tmp_path, runner, commands)
    _approve(tmp_path, workflow_id, "architecture")

    repaired = run_workflow(tmp_path, workflow_id, runner, command_runner=commands)

    assert repaired.status == WorkflowStatus.WAITING_FINAL_APPROVAL
    assert repaired.test_results["readiness_passed"] is True
    assert runner.calls.count("repair") == 1
    assert "ImportError: no app" in runner.evidence[0]


@pytest.mark.parametrize(
    ("main_source", "expected_ready"),
    [
        ("from fastapi import FastAPI\n\napp = FastAPI()\n", True),
        ("from fastapi import FastAPI\n\nvalue = 1\n", False),
    ],
)
def test_readiness_probe_passes_only_for_a_served_app(tmp_path, main_source, expected_ready):
    (tmp_path / "main.py").write_text(main_source, encoding="utf-8")
    write_readiness_probe(tmp_path)

    completed = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "test_readiness.py"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )

    assert (completed.returncode == 0) is expected_ready


LIFESPAN_OK_MAIN = """from contextlib import asynccontextmanager

from fastapi import FastAPI


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield


app = FastAPI(lifespan=lifespan)
"""

LIFESPAN_FAILURE_MAIN = """from contextlib import asynccontextmanager

from fastapi import FastAPI


@asynccontextmanager
async def lifespan(app: FastAPI):
    msg = "database unavailable"
    raise RuntimeError(msg)
    yield


app = FastAPI(lifespan=lifespan)
"""


@pytest.mark.parametrize(
    ("main_source", "expected_ready"),
    [(LIFESPAN_OK_MAIN, True), (LIFESPAN_FAILURE_MAIN, False)],
    ids=["successful-lifespan", "raising-lifespan"],
)
def test_readiness_probe_runs_lifespan_before_requesting_openapi(
    tmp_path, main_source, expected_ready
):
    (tmp_path / "main.py").write_text(main_source, encoding="utf-8")
    write_readiness_probe(tmp_path)

    completed = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "test_readiness.py"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )

    assert (completed.returncode == 0) is expected_ready
    if not expected_ready:
        assert "database unavailable" in completed.stdout + completed.stderr


def _real_readiness_runner(argv, cwd, timeout, workspace_root=None, **_):
    """Run only the readiness probe for real; every other check passes."""
    if "test_readiness.py" not in argv:
        return PASS
    completed = subprocess.run(
        [sys.executable, "-m", *argv],
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    return _result(completed.returncode, stdout=completed.stdout, stderr=completed.stderr)


class LifespanFailureRunner(FakeRunner):
    def implementation(self, objective, requirements, design):
        self.calls.append("implementation")
        return ImplementationOutput(
            summary="raising lifespan",
            files=[SourceFile(path="main.py", content=LIFESPAN_FAILURE_MAIN)],
        )

    def repair(self, objective, requirements, design, implementation, failure_evidence):
        self.calls.append("repair")
        self.evidence.append(failure_evidence)
        return RepairOutput(
            root_cause="lifespan still raises",
            files=[SourceFile(path="main.py", content=LIFESPAN_FAILURE_MAIN)],
        )


def test_flow_fails_readiness_when_lifespan_startup_raises(tmp_path):
    runner = LifespanFailureRunner()
    workflow_id = _pause_at_architecture(tmp_path, runner, _real_readiness_runner)
    _approve(tmp_path, workflow_id, "architecture")

    escalated = run_workflow(tmp_path, workflow_id, runner, command_runner=_real_readiness_runner)

    assert escalated.status == WorkflowStatus.FAILED
    assert escalated.test_results["readiness_passed"] is False
    assert escalated.error_details["status"] == "HUMAN_INTERVENTION_REQUIRED"
    evidence = escalated.error_details["evidence"]
    assert "[readiness]" in evidence
    assert "database unavailable" in evidence


def test_flow_pauses_at_architecture_then_completes_after_final_approval(tmp_path):
    runner = FakeRunner()
    commands = FakeCommands()
    workflow_id = _pause_at_architecture(tmp_path, runner, commands)

    state = load_state(workflow_file(tmp_path, workflow_id))
    assert state.stage == StageStatus.ARCHITECTURE
    assert state.requirements_approval == ApprovalDecision.APPROVED
    assert state.architecture_approval == ApprovalDecision.PENDING
    assert runner.calls == ["requirements", "design"]
    assert (workflow_dir(tmp_path, workflow_id) / "design.md").read_text(encoding="utf-8")

    _approve(tmp_path, workflow_id, "architecture")
    awaiting_final = run_workflow(tmp_path, workflow_id, runner, command_runner=commands)

    assert awaiting_final.status == WorkflowStatus.WAITING_FINAL_APPROVAL
    assert awaiting_final.stage == StageStatus.REVIEW
    assert awaiting_final.test_results["passed"] is True
    assert awaiting_final.test_results["readiness_passed"] is True
    assert awaiting_final.review_result["blocking"] is False
    assert runner.calls == ["requirements", "design", "implementation", "tests", "review"]
    assert commands.calls == ["syntax", "lint", "tests", "readiness"]
    assert (workflow_dir(tmp_path, workflow_id) / "app" / "main.py").exists()

    _approve(tmp_path, workflow_id, "final")
    completed = run_workflow(tmp_path, workflow_id, runner, command_runner=commands)

    assert completed.status == WorkflowStatus.COMPLETED
    assert completed.stage == StageStatus.COMPLETED
    assert load_state(workflow_file(tmp_path, workflow_id)).status == WorkflowStatus.COMPLETED


def test_resume_without_architecture_approval_stays_paused(tmp_path):
    runner = FakeRunner()
    workflow_id = _pause_at_architecture(tmp_path, runner, FakeCommands())
    calls_before = list(runner.calls)

    still_paused = run_workflow(tmp_path, workflow_id, runner, command_runner=FakeCommands())

    assert still_paused.status == WorkflowStatus.WAITING_ARCHITECTURE_APPROVAL
    assert still_paused.architecture_approval == ApprovalDecision.PENDING
    assert runner.calls == calls_before


def test_requirements_validation_failure_marks_workflow_failed(tmp_path):
    class BlankSummaryRunner(FakeRunner):
        def requirements(self, objective):
            self.calls.append("requirements")
            return _requirements(summary="   ")

    runner = BlankSummaryRunner()
    state = create_workflow(tmp_path, "Build a Todo API")

    failed = run_workflow(tmp_path, state.workflow_id, runner, command_runner=FakeCommands())

    assert failed.status == WorkflowStatus.FAILED
    assert failed.error_details["stage"] == "requirements"
    assert runner.calls == ["requirements"]


def test_architecture_without_404_for_item_route_fails_validation(tmp_path):
    runner = FakeRunner(design=_design(item_route_has_404=False))
    state = create_workflow(tmp_path, "Build a Todo API")

    failed = run_workflow(tmp_path, state.workflow_id, runner, command_runner=FakeCommands())

    assert failed.status == WorkflowStatus.FAILED
    assert failed.error_details["stage"] == "architecture"
    assert "implementation" not in runner.calls


def test_architecture_rejection_returns_to_revision_with_feedback(tmp_path):
    runner = FakeRunner()
    workflow_id = _pause_at_architecture(tmp_path, runner, FakeCommands())

    _approve(tmp_path, workflow_id, "architecture", "REJECT")
    rejected = load_state(workflow_file(tmp_path, workflow_id))
    assert rejected.error_details["revision_required"] is True
    assert rejected.error_details["feedback"] == "Revise the architecture."

    revised = run_workflow(tmp_path, workflow_id, runner, command_runner=FakeCommands())

    assert revised.status == WorkflowStatus.WAITING_ARCHITECTURE_APPROVAL
    assert revised.architecture_approval == ApprovalDecision.REJECTED
    assert "revision_required" not in revised.error_details
    assert runner.calls == ["requirements", "design", "design"]
    assert "Revise the architecture." in runner.design_requirements[-1]


def test_failing_test_is_repaired_with_real_stderr_evidence(tmp_path):
    runner = FakeRunner()
    commands = FakeCommands(tests=[_result(1, stderr="AssertionError: expected 200"), PASS])
    workflow_id = _pause_at_architecture(tmp_path, runner, commands)
    _approve(tmp_path, workflow_id, "architecture")

    repaired = run_workflow(tmp_path, workflow_id, runner, command_runner=commands)

    assert repaired.status == WorkflowStatus.WAITING_FINAL_APPROVAL
    assert repaired.retry_count == 1
    assert runner.calls.count("repair") == 1
    assert "AssertionError: expected 200" in runner.evidence[0]


def test_repair_exhaustion_escalates_to_human_with_evidence_preserved(tmp_path):
    runner = FakeRunner()
    commands = FakeCommands(tests=[_result(1, stderr="boom")])
    workflow_id = _pause_at_architecture(tmp_path, runner, commands)
    _approve(tmp_path, workflow_id, "architecture")

    escalated = run_workflow(tmp_path, workflow_id, runner, command_runner=commands)

    assert escalated.status == WorkflowStatus.FAILED
    assert escalated.retry_count == MAX_REPAIR_ATTEMPTS == 3
    assert runner.calls.count("repair") == MAX_REPAIR_ATTEMPTS
    assert escalated.error_details["status"] == "HUMAN_INTERVENTION_REQUIRED"
    assert "boom" in escalated.error_details["evidence"]


def test_blocking_review_finding_returns_to_developer_then_passes(tmp_path):
    runner = FakeRunner(reviews=[_review(blocking=True), _review()])
    workflow_id = _pause_at_architecture(tmp_path, runner, FakeCommands())
    _approve(tmp_path, workflow_id, "architecture")

    reviewed = run_workflow(tmp_path, workflow_id, runner, command_runner=FakeCommands())

    assert reviewed.status == WorkflowStatus.WAITING_FINAL_APPROVAL
    assert reviewed.retry_count == 1
    assert runner.calls.count("review") == 2
    assert runner.calls.count("repair") == 1


def test_unresolved_blocking_review_escalates_after_repair_limit(tmp_path):
    runner = FakeRunner(reviews=[_review(blocking=True)])
    workflow_id = _pause_at_architecture(tmp_path, runner, FakeCommands())
    _approve(tmp_path, workflow_id, "architecture")

    escalated = run_workflow(tmp_path, workflow_id, runner, command_runner=FakeCommands())

    assert escalated.status == WorkflowStatus.FAILED
    assert escalated.retry_count == MAX_REPAIR_ATTEMPTS
    assert escalated.error_details["status"] == "HUMAN_INTERVENTION_REQUIRED"
    assert "unsafe input" in escalated.error_details["evidence"]


def test_final_rejection_returns_to_review_without_completion(tmp_path):
    runner = FakeRunner()
    commands = FakeCommands()
    workflow_id = _pause_at_final(tmp_path, runner, commands)

    _approve(tmp_path, workflow_id, "final", "REJECT")
    rejected = run_workflow(tmp_path, workflow_id, runner, command_runner=commands)

    assert rejected.status == WorkflowStatus.WAITING_FINAL_APPROVAL
    assert rejected.final_approval == ApprovalDecision.REJECTED
    assert "revision_required" not in rejected.error_details
    assert rejected.stage != StageStatus.COMPLETED
    # A clean re-review must still receive the rejected human's feedback.
    assert "Revise the architecture." in runner.review_implementations[-1]
    assert rejected.review_result["revision_feedback"] == "Revise the architecture."


def test_final_rejection_feedback_reaches_repair(tmp_path):
    runner = FakeRunner(reviews=[_review(), _review(blocking=True), _review()])
    commands = FakeCommands()
    workflow_id = _pause_at_final(tmp_path, runner, commands)

    _approve(tmp_path, workflow_id, "final", "REJECT")
    revised = run_workflow(tmp_path, workflow_id, runner, command_runner=commands)

    assert revised.status == WorkflowStatus.WAITING_FINAL_APPROVAL
    assert "revision_required" not in revised.error_details
    assert runner.calls.count("repair") == 1
    assert "Revise the architecture." in runner.evidence[0]


@pytest.mark.parametrize("exit_code", [125, 126, 127])
def test_sandbox_tool_failure_stops_without_repair(tmp_path, exit_code):
    runner = FakeRunner()
    commands = FakeCommands(syntax=[_result(exit_code, stderr="sandbox unavailable")])
    workflow_id = _pause_at_architecture(tmp_path, runner, commands)
    _approve(tmp_path, workflow_id, "architecture")

    failed = run_workflow(tmp_path, workflow_id, runner, command_runner=commands)

    assert failed.status == WorkflowStatus.FAILED
    assert failed.error_details["status"] == "TOOL_FAILURE"
    assert failed.error_details["exit_code"] == exit_code
    assert "sandbox unavailable" in failed.error_details["stderr"]
    assert "repair" not in runner.calls


def test_rejection_feedback_survives_a_tool_failure_before_revision(tmp_path):
    runner = FakeRunner()
    commands = FakeCommands(syntax=[PASS, _result(125, stderr="sandbox unavailable")])
    workflow_id = _pause_at_final(tmp_path, runner, commands)

    _approve(tmp_path, workflow_id, "final", "REJECT")
    failed = run_workflow(tmp_path, workflow_id, runner, command_runner=commands)

    assert failed.error_details["status"] == "TOOL_FAILURE"
    assert failed.error_details["revision_required"] is True
    assert failed.error_details["feedback"] == "Revise the architecture."


def test_missing_upstream_artifact_fails_loudly(tmp_path):
    runner = FakeRunner()
    workflow_id = _pause_at_architecture(tmp_path, runner, FakeCommands())
    (workflow_dir(tmp_path, workflow_id) / "requirements.md").unlink()
    _approve(tmp_path, workflow_id, "architecture")

    with pytest.raises(UpstreamArtifactError, match="requirements"):
        run_workflow(tmp_path, workflow_id, runner, command_runner=FakeCommands())

    persisted = load_state(workflow_file(tmp_path, workflow_id))
    assert persisted.status == WorkflowStatus.FAILED
    assert "implementation" not in runner.calls


def test_cli_start_reports_architecture_pause(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(cli, "_load_tracing_config", lambda: None)

    exit_code = cli.main(
        ["start", "--objective", "Build a Todo API", "--state-root", str(tmp_path)],
        runner_factory=FakeRunner,
        command_runner=FakeCommands(),
    )

    report = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert report["status"] == "waiting_architecture_approval"
    assert report["stage"] == "architecture"
