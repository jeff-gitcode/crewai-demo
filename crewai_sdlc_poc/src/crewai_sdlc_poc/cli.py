"""CLI for the SDLC workflow: start, resume, approve, and inspect persisted workflows."""

import argparse
import json
import os
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import TypeVar

from crewai_sdlc_poc.crews.sdlc_crews import CrewStageRunner, StageRunner
from crewai_sdlc_poc.flows.sdlc_flow import (
    create_workflow,
    run_traced_kickoff,
    run_workflow,
    workflow_file,
)
from crewai_sdlc_poc.state import WorkflowState
from crewai_sdlc_poc.storage import load_state
from crewai_sdlc_poc.tools import apply_approval
from crewai_sdlc_poc.tools.command_tools import run_allowlisted_command
from crewai_sdlc_poc.tracing import (
    LangfuseConfig,
    LangfuseConfigError,
    initialize_langfuse,
    load_langfuse_config,
)

T = TypeVar("T")

DEFAULT_STATE_ROOT = Path(".sdlc-runs")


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
    return {
        "workflow_id": state.workflow_id,
        "stage": state.stage.value,
        "status": state.status.value,
        "requirements_approval": state.requirements_approval.value,
        "architecture_approval": state.architecture_approval.value,
        "final_approval": state.final_approval.value,
        "error": state.error_details,
    }


def _execute(
    state_root: Path,
    workflow_id: str,
    runner_factory: Callable[[], StageRunner] | None,
    command_runner: Callable[..., object],
) -> WorkflowState:
    runner = (runner_factory or CrewStageRunner)()

    def kickoff() -> WorkflowState:
        return run_workflow(state_root, workflow_id, runner, command_runner=command_runner)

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
    approve.add_argument("--state-root", default=str(DEFAULT_STATE_ROOT))
    return parser


def main(
    argv: Sequence[str] | None = None,
    *,
    runner_factory: Callable[[], StageRunner] | None = None,
    command_runner: Callable[..., object] | None = None,
) -> int:
    os.environ.setdefault("CREWAI_TRACING_ENABLED", "false")
    args = build_parser().parse_args(argv)
    state_root = Path(args.state_root)
    command_runner = command_runner or run_allowlisted_command

    if args.command == "start":
        workflow_id = create_workflow(state_root, args.objective).workflow_id
        state = _execute(state_root, workflow_id, runner_factory, command_runner)
    elif args.command == "resume":
        state = _execute(state_root, args.workflow_id, runner_factory, command_runner)
    elif args.command == "status":
        state = load_state(workflow_file(state_root, args.workflow_id))
    else:
        try:
            apply_approval(workflow_file(state_root, args.workflow_id), args.kind, args.action)
        except (FileNotFoundError, ValueError) as exc:
            print(f"approval rejected: {exc}", file=sys.stderr)
            return 2
        state = load_state(workflow_file(state_root, args.workflow_id))

    print(json.dumps(_report(state), indent=2, default=str))
    return 1 if state.status.value == "failed" else 0


if __name__ == "__main__":
    raise SystemExit(main())
