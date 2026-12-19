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
from crewai_sdlc_poc.tools.sandbox_tools import run_in_sandbox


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


def test_allowed_command_capture(tmp_path):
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
