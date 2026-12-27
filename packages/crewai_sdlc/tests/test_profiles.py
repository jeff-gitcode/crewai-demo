from pathlib import Path

import pytest

from crewai_sdlc_poc.cli import build_parser
from crewai_sdlc_poc.flows.sdlc_flow import (
    create_workflow,
    run_workflow,
    workflow_dir,
    workflow_file,
)
from crewai_sdlc_poc.profiles import (
    DEFAULT_PROFILE_NAME,
    FASTAPI_PROFILE,
    FastAPIProfile,
    ProjectProfile,
    available_profiles,
    get_profile,
    register_profile,
    resolve_profile,
)
from crewai_sdlc_poc.state import WorkflowStatus
from crewai_sdlc_poc.tasks import (
    ApiEndpoint,
    DesignOutput,
    GeneratedTestsOutput,
    ImplementationOutput,
    RequirementsOutput,
    ReviewOutput,
    SourceFile,
)
from crewai_sdlc_poc.tools import SandboxResult, apply_approval

TIMESTAMP = "2026-01-01T00:00:00+00:00"


class CustomProfile(FastAPIProfile):
    name = "custom-profile-test"
    app_directory = "service"

    def validate_design(self, output: DesignOutput) -> list[str]:
        return []

    def validation_checks(self):
        return (("custom-check", ["customtool", "check"], 5.0),)

    def allowed_commands(self) -> tuple[str, ...]:
        return ("customtool",)

    def write_readiness_probe(self, app_directory: Path) -> Path | None:
        return None


class RejectingProfile(FastAPIProfile):
    name = "rejecting-profile-test"

    def validate_design(self, output: DesignOutput) -> list[str]:
        return ["custom design rule failed"]


class FakeRunner:
    def requirements(self, objective):
        return RequirementsOutput(
            summary="Todo API",
            functional_requirements=["CRUD todos"],
            acceptance_criteria=["GET /todos returns 200"],
        )

    def design(self, objective, requirements):
        return DesignOutput(
            summary="Service",
            endpoints=[
                ApiEndpoint(
                    method="GET", path="/items", description="list", success_status=200
                )
            ],
            data_models=["Item"],
            error_handling=["404 for unknown ids"],
        )

    def implementation(self, objective, requirements, design):
        return ImplementationOutput(
            summary="Implemented",
            files=[SourceFile(path="main.py", content="app = 1\n")],
        )

    def tests(self, objective, requirements, design, implementation):
        return GeneratedTestsOutput(
            files=[SourceFile(path="test_main.py", content="def test_ok():\n    assert True\n")],
            covered_acceptance_criteria=["GET /todos returns 200"],
        )

    def repair(self, objective, requirements, design, implementation, failure_evidence):
        return ImplementationOutput(
            summary="Repaired",
            files=[SourceFile(path="main.py", content="app = 2\n")],
        )

    def review(self, requirements, design, implementation, tests):
        return ReviewOutput(summary="clean", findings=[])


def _ok_result() -> SandboxResult:
    return SandboxResult(
        exit_code=0,
        stdout="ok",
        stderr="",
        duration=0.01,
        timestamp=TIMESTAMP,
    )


def test_default_profile_is_fastapi():
    assert DEFAULT_PROFILE_NAME == "fastapi"
    assert get_profile() is FASTAPI_PROFILE
    assert get_profile("FastAPI") is FASTAPI_PROFILE
    assert "fastapi" in available_profiles()
    assert isinstance(FASTAPI_PROFILE, ProjectProfile)


def test_unknown_profile_is_rejected():
    with pytest.raises(ValueError, match="unknown SDLC profile"):
        get_profile("does-not-exist")


def test_resolve_profile_from_environment_and_toml(tmp_path, monkeypatch):
    monkeypatch.delenv("SDLC_PROFILE", raising=False)
    assert resolve_profile(project_root=tmp_path) is FASTAPI_PROFILE

    profile = CustomProfile()
    register_profile(profile)
    monkeypatch.setenv("SDLC_PROFILE", profile.name)
    assert resolve_profile(project_root=tmp_path) is profile
    monkeypatch.delenv("SDLC_PROFILE", raising=False)

    (tmp_path / ".sdlc.toml").write_text('profile = "custom-profile-test"\n', encoding="utf-8")
    assert resolve_profile(project_root=tmp_path) is profile
    assert resolve_profile("fastapi", project_root=tmp_path) is FASTAPI_PROFILE


def test_cli_parser_accepts_profile_option():
    parser = build_parser()
    args = parser.parse_args(["status", "--workflow-id", "wf", "--profile", "fastapi"])
    assert args.profile == "fastapi"


def test_flow_uses_custom_profile_for_paths_checks_and_probe(tmp_path):
    profile = CustomProfile()
    state = create_workflow(tmp_path, "Build a service")
    calls = []

    def commands(command, cwd, timeout, workspace_root=None, **kwargs):
        calls.append(
            {
                "command": list(command),
                "cwd": Path(cwd),
                "timeout": timeout,
                "workspace_root": Path(workspace_root),
            }
        )
        return _ok_result()

    run_workflow(
        tmp_path,
        state.workflow_id,
        FakeRunner(),
        command_runner=commands,
        profile=profile,
    )
    apply_approval(workflow_file(tmp_path, state.workflow_id), "architecture", "APPROVE")
    paused = run_workflow(
        tmp_path,
        state.workflow_id,
        FakeRunner(),
        command_runner=commands,
        profile=profile,
    )

    assert paused.status == WorkflowStatus.WAITING_FINAL_APPROVAL
    service_dir = workflow_dir(tmp_path, state.workflow_id) / "service"
    assert (service_dir / "main.py").is_file()
    assert (service_dir / "test_main.py").is_file()
    assert not (service_dir / "test_readiness.py").exists()
    assert paused.artifact_paths["implementation:main.py"] == "service/main.py"
    assert calls and calls[0]["command"] == ["customtool", "check"]
    assert calls[0]["cwd"] == service_dir
    assert calls[0]["timeout"] == 5.0


def test_flow_uses_profile_design_validation(tmp_path):
    state = create_workflow(tmp_path, "Build a service")

    def commands(command, cwd, timeout, workspace_root=None, **kwargs):
        return _ok_result()

    failed = run_workflow(
        tmp_path,
        state.workflow_id,
        FakeRunner(),
        command_runner=commands,
        profile=RejectingProfile(),
    )

    assert failed.status == WorkflowStatus.FAILED
    assert failed.error_details == {
        "stage": "architecture",
        "problems": ["custom design rule failed"],
    }
