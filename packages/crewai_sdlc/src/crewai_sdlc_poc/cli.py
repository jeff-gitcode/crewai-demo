"""CLI for the SDLC workflow: start, resume, approve, and inspect persisted workflows."""

import argparse
import json
import os
import sys
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import TypeVar

from crewai_sdlc_poc.crews.sdlc_crews import StageRunner
from crewai_sdlc_poc.flows.sdlc_flow import (
    create_workflow,
    run_traced_kickoff,
    run_workflow,
    workflow_file,
)
from crewai_sdlc_poc.llm import build_llm
from crewai_sdlc_poc.profiles import ProjectProfile, resolve_profile
from crewai_sdlc_poc.reporting import (
    append_command_evidence,
    generate_test_report,
    utc_timestamp,
    write_execution_report,
)
from crewai_sdlc_poc.state import WorkflowState
from crewai_sdlc_poc.storage import load_state, save_state
from crewai_sdlc_poc.tools import apply_approval, apply_rejection
from crewai_sdlc_poc.tools.command_tools import run_allowlisted_command
from crewai_sdlc_poc.tracing import (
    LangfuseConfig,
    LangfuseConfigError,
    initialize_langfuse,
    load_langfuse_config,
)

T = TypeVar("T")

DEFAULT_STATE_ROOT = Path(".sdlc-runs")


def apply_architecture_rejection(
    state: WorkflowState,
    feedback: str,
    *,
    final: bool = False,
) -> WorkflowState:
    """Requeue a rejected architecture/final gate for revision via the shared validator."""
    return apply_rejection(state, feedback, final=final)


def trace_cli_kickoff(config: LangfuseConfig, workflow_id: str, kickoff: Callable[[], T]) -> T:
    """Initialize Langfuse, then run ``kickoff`` traced and flush before returning.

    Initialization happens before ``kickoff`` so CrewAI spans are captured.
    """
    client = initialize_langfuse(config)
    return run_traced_kickoff(client, config, workflow_id, kickoff)


def _load_tracing_config() -> LangfuseConfig | None:
    try:
        return load_langfuse_config()
    except LangfuseConfigError:
        return None


def _report(state: WorkflowState) -> dict[str, object]:
    return build_approval_evidence(state)


def build_approval_evidence(state: WorkflowState) -> dict[str, object]:
    implementation_artifacts = {
        key: value
        for key, value in state.artifact_paths.items()
        if key.startswith("implementation:")
    }
    test_artifacts = {
        key: value
        for key, value in state.artifact_paths.items()
        if key.startswith("tests:")
    }
    return {
        "workflow_id": state.workflow_id,
        "stage": state.stage.value,
        "status": state.status.value,
        "requirements_approval": state.requirements_approval.value,
        "architecture_approval": state.architecture_approval.value,
        "final_approval": state.final_approval.value,
        "error": state.error_details,
        "artifacts": dict(state.artifact_paths),
        "implementation_artifacts": implementation_artifacts,
        "test_artifacts": test_artifacts,
        "test_results": state.test_results,
        "review_result": state.review_result,
    }


def _default_runner_factory(profile: ProjectProfile | None = None) -> StageRunner:
    from crewai_sdlc_poc.crews.sdlc_crews import CrewStageRunner

    return CrewStageRunner(build_llm(), profile=profile)


def _execute(
    state_root: Path,
    workflow_id: str,
    runner_factory: Callable[[], StageRunner] | None,
    command_runner: Callable[..., object],
    profile: ProjectProfile | None = None,
) -> WorkflowState:
    runner = runner_factory() if runner_factory else _default_runner_factory(profile)

    def kickoff() -> WorkflowState:
        return run_workflow(
            state_root,
            workflow_id,
            runner,
            command_runner=command_runner,
            profile=profile,
        )

    config = _load_tracing_config()
    if config is None:
        return kickoff()
    return trace_cli_kickoff(config, workflow_id, kickoff)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="crewai-sdlc-poc")
    subcommands = parser.add_subparsers(dest="command", required=True)

    start = subcommands.add_parser("start", help="create a workflow and run it")
    start.add_argument("--objective", required=True)
    start.add_argument("--state-root", default=str(DEFAULT_STATE_ROOT))

    for name, help_text in (
        ("resume", "continue a paused or interrupted workflow"),
        ("status", "show a workflow's persisted state"),
    ):
        command = subcommands.add_parser(name, help=help_text)
        command.add_argument("--workflow-id", required=True)
        command.add_argument("--state-root", default=str(DEFAULT_STATE_ROOT))

    approve = subcommands.add_parser("approve", help="record an architecture or final decision")
    approve.add_argument("--workflow-id", required=True)
    approve.add_argument("--kind", required=True, choices=["architecture", "final"])
    approve.add_argument("--action", required=True, choices=["APPROVE", "REJECT"])
    approve.add_argument("--feedback", default="Rejected; revision required.")
    approve.add_argument("--state-root", default=str(DEFAULT_STATE_ROOT))

    reject = subcommands.add_parser("reject", help="reject an architecture or final approval")
    reject.add_argument("--workflow-id", required=True)
    reject.add_argument("--kind", required=True, choices=["architecture", "final"])
    reject.add_argument("--feedback", default="Rejected; revision required.")
    reject.add_argument("--state-root", default=str(DEFAULT_STATE_ROOT))

    for name, kind in (
        ("approve-architecture", "architecture"),
        ("approve-final", "final"),
        ("reject-architecture", "architecture"),
        ("reject-final", "final"),
    ):
        command = subcommands.add_parser(name, help=f"{name.replace('-', ' ')} a workflow")
        command.add_argument("--workflow-id", required=True)
        command.add_argument("--state-root", default=str(DEFAULT_STATE_ROOT))
        command.set_defaults(explicit_kind=kind)

    test_report = subcommands.add_parser(
        "test-report",
        help="run pytest, Ruff, and compile checks and write execution evidence",
    )
    test_report.add_argument("--workflow-id")
    test_report.add_argument("--state-root", default=str(DEFAULT_STATE_ROOT))
    test_report.add_argument("--pytest-arg", action="append", default=[], dest="pytest_args")
    test_report.add_argument(
        "--reports-dir",
        default=str(Path("crewai_sdlc_poc") / "reports"),
    )
    for command in subcommands.choices.values():
        if command is not test_report:
            command.add_argument(
                "--reports-dir",
                default=str(Path("crewai_sdlc_poc") / "reports"),
            )
            command.add_argument(
                "--profile",
                default=None,
                help="project profile name (default: fastapi; env SDLC_PROFILE or .sdlc.toml)",
            )
    return parser


def main(
    argv: Sequence[str] | None = None,
    *,
    runner_factory: Callable[[], StageRunner] | None = None,
    command_runner: Callable[..., object] | None = None,
    write_evidence: bool = False,
) -> int:
    os.environ.setdefault("CREWAI_TRACING_ENABLED", "false")
    args = build_parser().parse_args(argv)
    state_root = Path(args.state_root)
    command_runner = command_runner or run_allowlisted_command
    real_orig_argv = getattr(sys, "orig_argv", None)
    if isinstance(real_orig_argv, list) and real_orig_argv:
        real_invocation = list(real_orig_argv)
    elif argv is not None:
        real_invocation = [sys.executable, *list(argv)]
    else:
        real_invocation = [sys.executable, *sys.argv[1:]]
    invocation_text = " ".join(real_invocation)
    started = time.perf_counter()
    timestamp = utc_timestamp()
    command_stdout = ""
    command_stderr = ""
    command_exit = 0

    try:
        profile = resolve_profile(getattr(args, "profile", None), project_root=Path.cwd())
        if args.command == "start":
            workflow_id = create_workflow(state_root, args.objective).workflow_id
            state = _execute(state_root, workflow_id, runner_factory, command_runner, profile)
        elif args.command == "resume":
            state = _execute(
                state_root, args.workflow_id, runner_factory, command_runner, profile
            )
        elif args.command == "status":
            state = load_state(workflow_file(state_root, args.workflow_id))
        elif args.command == "test-report":
            package_root = Path.cwd()
            report = generate_test_report(
                workflow_id=args.workflow_id,
                package_root=package_root,
                extra_pytest_args=args.pytest_args,
            )
            report_path = Path(args.reports_dir) / "test-report.json"
            write_execution_report(report_path, report)
            state = None
            command_stdout = json.dumps(report, indent=2, default=str)
            command_exit = 0 if report["passed"] else 1
        else:
            if args.command == "approve":
                kind = args.kind
                action = args.action
                try:
                    if action == "REJECT":
                        state = apply_architecture_rejection(
                            load_state(workflow_file(state_root, args.workflow_id)),
                            getattr(args, "feedback", "Rejected; revision required."),
                            final=(kind == "final"),
                        )
                        save_state(state, workflow_file(state_root, args.workflow_id))
                    else:
                        apply_approval(workflow_file(state_root, args.workflow_id), kind, action)
                except (FileNotFoundError, ValueError) as exc:
                    command_stderr = f"approval rejected: {exc}"
                    command_exit = 2
                    print(command_stderr, file=sys.stderr)
                    state = None
                else:
                    state = load_state(workflow_file(state_root, args.workflow_id))
            elif args.command == "reject":
                kind = args.kind
                action = "REJECT"
                try:
                    state = load_state(workflow_file(state_root, args.workflow_id))
                    state = apply_architecture_rejection(
                        state,
                        getattr(args, "feedback", "Rejected; revision required."),
                        final=(kind == "final"),
                    )
                    save_state(state, workflow_file(state_root, args.workflow_id))
                except (FileNotFoundError, ValueError) as exc:
                    command_stderr = f"rejection rejected: {exc}"
                    command_exit = 2
                    print(command_stderr, file=sys.stderr)
                    state = None
                else:
                    command_exit = 0
            else:
                kind = args.explicit_kind
                action = "REJECT" if args.command.startswith("reject-") else "APPROVE"
                if action == "REJECT":
                    try:
                        state = load_state(workflow_file(state_root, args.workflow_id))
                        state = apply_architecture_rejection(
                            state,
                            "Rejected; revision required.",
                            final=(kind == "final"),
                        )
                        save_state(state, workflow_file(state_root, args.workflow_id))
                    except (FileNotFoundError, ValueError) as exc:
                        command_stderr = f"rejection rejected: {exc}"
                        command_exit = 2
                        print(command_stderr, file=sys.stderr)
                        state = None
                    else:
                        command_exit = 0
                else:
                    try:
                        apply_approval(workflow_file(state_root, args.workflow_id), kind, action)
                    except (FileNotFoundError, ValueError) as exc:
                        command_stderr = f"approval rejected: {exc}"
                        command_exit = 2
                        print(command_stderr, file=sys.stderr)
                        state = None
                    else:
                        state = load_state(workflow_file(state_root, args.workflow_id))
    except (FileNotFoundError, ValueError) as exc:
        command_stderr = str(exc)
        command_exit = 2
        print(command_stderr, file=sys.stderr)
        state = None

    if args.command != "test-report" and state is not None:
        command_stdout = json.dumps(_report(state), indent=2, default=str)
        print(command_stdout)
        if args.command not in {"approve", "reject"} and not args.command.startswith(
            ("approve-", "reject-")
        ):
            command_exit = 1 if state.status.value == "failed" else 0
        else:
            command_exit = 0

    evidence = {
        "command": real_invocation,
        "executable": sys.executable,
        "argv": real_invocation,
        "invocation": invocation_text,
        "exit_code": command_exit,
        "stdout": command_stdout,
        "stderr": command_stderr,
        "duration_seconds": round(time.perf_counter() - started, 6),
        "timestamp": timestamp,
    }
    if write_evidence and args.command != "test-report":
        append_command_evidence(
            Path(args.reports_dir) / "cli-command-evidence.json",
            evidence,
        )

    if args.command == "test-report":
        print(command_stdout)
    return command_exit


if __name__ == "__main__":
    raise SystemExit(main(write_evidence=True))
