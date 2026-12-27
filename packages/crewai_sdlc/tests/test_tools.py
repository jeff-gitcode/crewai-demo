import subprocess
from types import SimpleNamespace

import pytest

from crewai_sdlc_poc.state import (
    ApprovalDecision,
    StageStatus,
    WorkflowState,
    WorkflowStatus,
)
from crewai_sdlc_poc.storage import load_state
from crewai_sdlc_poc.tools.approval_tools import apply_approval
from crewai_sdlc_poc.tools.command_tools import run_allowlisted_command
from crewai_sdlc_poc.tools.file_tools import read_text, write_text
from crewai_sdlc_poc.tools.sandbox_tools import _missing_docker_tool, run_in_sandbox


def test_path_traversal_rejection(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    with pytest.raises(ValueError, match="workspace"):
        read_text(workspace, "../outside.txt")

    with pytest.raises(ValueError, match="workspace"):
        write_text(workspace, "../outside.txt", "not allowed")


def test_write_and_read_text_are_workspace_only(tmp_path):
    workspace = tmp_path / "workspace"
    path = write_text(workspace, "notes/result.txt", "hello")

    assert path.is_file()
    assert read_text(workspace, "notes/result.txt") == "hello"


def test_allowed_command_capture(monkeypatch, tmp_path):
    monkeypatch.setenv("ALLOW_HOST_SANDBOX_TESTS", "true")
    monkeypatch.setattr("shutil.which", lambda name: None)
    result = run_allowlisted_command(
        ["python", "-m", "compileall", "-q", "."],
        cwd=tmp_path,
        timeout=5,
        allowed_commands=["python"],
        workspace_root=tmp_path,
    )

    assert result.exit_code == 0
    assert isinstance(result.stdout, str)
    assert isinstance(result.stderr, str)
    assert result.duration >= 0
    assert result.timestamp


def test_nonzero_exit_capture(tmp_path):
    write_text(tmp_path, "bad.py", "def broken(:\n")
    result = run_allowlisted_command(
        ["python", "-m", "compileall", "-q", "bad.py"],
        cwd=tmp_path,
        timeout=5,
        allowed_commands=["python"],
        workspace_root=tmp_path,
    )

    assert result.exit_code != 0
    assert isinstance(result.stderr, str)


def test_sandbox_blocks_host_execution_without_docker(monkeypatch, tmp_path):
    monkeypatch.delenv("ALLOW_HOST_SANDBOX_TESTS", raising=False)
    monkeypatch.setattr("shutil.which", lambda name: None)

    result = run_allowlisted_command(
        ["git", "--version"],
        cwd=tmp_path,
        timeout=5,
        allowed_commands=["git"],
        workspace_root=tmp_path,
    )

    assert result.exit_code != 0
    assert "sandbox" in result.stderr.lower()


def test_sandbox_host_opt_in(monkeypatch, tmp_path):
    monkeypatch.setenv("ALLOW_HOST_SANDBOX_TESTS", "true")
    monkeypatch.setattr("shutil.which", lambda name: None)

    result = run_allowlisted_command(
        ["git", "--version"],
        cwd=tmp_path,
        timeout=5,
        allowed_commands=["git"],
        workspace_root=tmp_path,
    )

    assert result.exit_code == 0


def test_sandbox_host_opt_in_scrubs_provider_and_tracing_secrets(monkeypatch, tmp_path):
    monkeypatch.setenv("ALLOW_HOST_SANDBOX_TESTS", "true")
    monkeypatch.setenv("OPENAI_API_KEY", "secret-openai")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "secret-langfuse")
    monkeypatch.setattr("shutil.which", lambda name: None)

    captured = {}

    def fake_run(argv, **kwargs):
        captured.update(kwargs)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(
        "crewai_sdlc_poc.tools.sandbox_tools.subprocess.run",
        fake_run,
    )

    run_in_sandbox(
        ["python", "-m", "compileall", "-q", "."],
        cwd=tmp_path,
        timeout=5,
        workspace_root=tmp_path,
    )

    host_env = captured["env"]
    assert "OPENAI_API_KEY" not in host_env
    assert "LANGFUSE_SECRET_KEY" not in host_env


def test_docker_sandbox_uses_relative_cwd(monkeypatch, tmp_path):
    workspace = tmp_path / "workspace"
    nested_cwd = workspace / "subdir"
    nested_cwd.mkdir(parents=True)
    docker_calls = []

    monkeypatch.setattr(
        "crewai_sdlc_poc.tools.sandbox_tools._docker_available",
        lambda: True,
    )
    monkeypatch.setattr(
        "crewai_sdlc_poc.tools.sandbox_tools._missing_docker_tool",
        lambda docker_image, argv: None,
    )

    def fake_run(argv, **kwargs):
        docker_calls.append(argv)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(
        "crewai_sdlc_poc.tools.sandbox_tools.subprocess.run",
        fake_run,
    )

    result = run_in_sandbox(
        ["python", "-m", "compileall", "-q", "."],
        cwd=nested_cwd,
        timeout=5,
        workspace_root=workspace,
    )

    assert result.exit_code == 0
    assert "-w" in docker_calls[0]
    assert docker_calls[0][docker_calls[0].index("-w") + 1] == "/workspace/subdir"


def test_docker_sandbox_stops_container_on_timeout(monkeypatch, tmp_path):
    monkeypatch.setattr(
        "crewai_sdlc_poc.tools.sandbox_tools._docker_available",
        lambda: True,
    )
    monkeypatch.setattr(
        "crewai_sdlc_poc.tools.sandbox_tools._missing_docker_tool",
        lambda docker_image, argv: None,
    )

    docker_calls = []

    def fake_run(argv, **kwargs):
        docker_calls.append(argv)
        if "run" in argv and "--name" in argv:
            raise subprocess.TimeoutExpired(argv, kwargs["timeout"])
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(
        "crewai_sdlc_poc.tools.sandbox_tools.subprocess.run",
        fake_run,
    )

    result = run_in_sandbox(
        ["python", "-m", "pytest", "-q"],
        cwd=tmp_path,
        timeout=1,
        workspace_root=tmp_path,
    )

    assert result.exit_code == 124
    assert any("docker" in str(call) and "stop" in str(call) for call in docker_calls)


@pytest.mark.parametrize(
    ("argv", "missing_tool"),
    [
        (["git", "status"], "git"),
        (["ruff", "check", "."], "ruff"),
        (["uvicorn", "app:app"], "uvicorn"),
    ],
)
def test_docker_sandbox_reports_missing_tool(monkeypatch, tmp_path, argv, missing_tool):
    monkeypatch.setattr(
        "crewai_sdlc_poc.tools.sandbox_tools._docker_available",
        lambda: True,
    )
    monkeypatch.setattr(
        "crewai_sdlc_poc.tools.sandbox_tools._missing_docker_tool",
        lambda docker_image, command: missing_tool,
    )

    result = run_in_sandbox(
        argv,
        cwd=tmp_path,
        timeout=5,
        workspace_root=tmp_path,
    )

    assert result.exit_code == 127
    assert missing_tool in result.stderr
    assert "missing required tool" in result.stderr


@pytest.mark.parametrize(
    ("argv", "missing_tool"),
    [
        (["git", "status"], "git"),
        (["ruff", "check", "."], "ruff"),
        (["uvicorn", "app:app"], "uvicorn"),
        (["pytest", "-q"], "pytest"),
        (["python", "-m", "pytest", "-q"], "pytest"),
        (["python", "-m", "custom_module", "-q"], "custom_module"),
    ],
)
def test_missing_docker_tool_confirmed_executable(monkeypatch, argv, missing_tool):
    monkeypatch.setattr(
        "crewai_sdlc_poc.tools.sandbox_tools.subprocess.run",
        lambda *args, **kwargs: SimpleNamespace(returncode=1),
    )

    assert _missing_docker_tool("python:3.13-slim", argv) == missing_tool


@pytest.mark.parametrize(
    ("argv", "returncode"),
    [
        (["git", "status"], 0),
        (["ruff", "check", "."], 0),
        (["uvicorn", "app:app"], 0),
        (["pytest", "-q"], 0),
        (["python", "-m", "custom_module", "-q"], 0),
    ],
)
def test_missing_docker_tool_present(monkeypatch, argv, returncode):
    monkeypatch.setattr(
        "crewai_sdlc_poc.tools.sandbox_tools.subprocess.run",
        lambda *args, **kwargs: SimpleNamespace(returncode=returncode),
    )

    assert _missing_docker_tool("python:3.13-slim", argv) is None


@pytest.mark.parametrize(
    "failure",
    [
        subprocess.TimeoutExpired(["docker", "run"], 5),
        OSError("docker daemon unavailable"),
    ],
)
def test_missing_docker_tool_preflight_start_failure_is_not_missing(monkeypatch, failure):
    def fail_preflight(*args, **kwargs):
        raise failure

    monkeypatch.setattr(
        "crewai_sdlc_poc.tools.sandbox_tools.subprocess.run",
        fail_preflight,
    )

    assert _missing_docker_tool("python:3.13-slim", ["git", "status"]) is None
    assert _missing_docker_tool("python:3.13-slim", ["ruff", "check", "."]) is None


@pytest.mark.parametrize("returncode", [125, 126, 127])
def test_missing_docker_tool_docker_start_failure_is_not_missing(monkeypatch, returncode):
    monkeypatch.setattr(
        "crewai_sdlc_poc.tools.sandbox_tools.subprocess.run",
        lambda *args, **kwargs: SimpleNamespace(returncode=returncode),
    )

    assert _missing_docker_tool("python:3.13-slim", ["git", "status"]) is None


def test_architecture_approval_rejection_and_persistence(tmp_path):
    state = WorkflowState(
        workflow_id="workflow-approval",
        stage=StageStatus.ARCHITECTURE,
        status=WorkflowStatus.WAITING_ARCHITECTURE_APPROVAL,
        requirements_approval=ApprovalDecision.APPROVED,
    )
    state_path = tmp_path / "workflow.json"

    rejected = apply_approval(
        state,
        "architecture",
        "REJECT",
        state_path=state_path,
    )

    assert rejected.architecture_approval == ApprovalDecision.REJECTED
    assert load_state(state_path).architecture_approval == ApprovalDecision.REJECTED


def test_final_approval_resume(tmp_path):
    state = WorkflowState(
        workflow_id="workflow-resume",
        stage=StageStatus.REVIEW,
        status=WorkflowStatus.WAITING_FINAL_APPROVAL,
        architecture_approval=ApprovalDecision.APPROVED,
    )
    state_path = tmp_path / "workflow.json"

    approved = apply_approval(
        state,
        "final",
        "APPROVE",
        state_path=state_path,
    )

    resumed = load_state(state_path)
    assert approved.final_approval == ApprovalDecision.APPROVED
    assert resumed.final_approval == ApprovalDecision.APPROVED
