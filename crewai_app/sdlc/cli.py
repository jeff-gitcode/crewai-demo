import argparse
import json
from pathlib import Path

from crewai_app.sdlc.flow import SdlcFlow, run_full
from crewai_app.sdlc.models import CampaignState, Stage


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(
        description="Run one CrewAI SDLC stage with explicit approval gates."
    )
    cli.add_argument("--feature", required=True)
    cli.add_argument("--repository", default=".")
    cli.add_argument("--stage", type=Stage)
    cli.add_argument("--checkpoint")
    cli.add_argument("--approval", action="append", default=[])
    cli.add_argument("--run-agent", action="store_true")
    cli.add_argument(
        "--execution-mode",
        choices=("step-by-step", "full", "stage-only"),
        default=None,
    )
    return cli


def main() -> None:
    args = parser().parse_args()
    state = CampaignState(
        feature=args.feature,
        repository=args.repository,
        requested_stage=args.stage or Stage.DISCOVER,
        execution_mode=args.execution_mode or "step-by-step",
        approvals=args.approval,
    )
    if args.checkpoint:
        payload = json.loads(Path(args.checkpoint).read_text())
        campaign = payload.get("campaign", payload)
        state = CampaignState.model_validate(campaign)
        if args.stage is not None:
            state.requested_stage = args.stage
        if args.execution_mode is not None:
            state.execution_mode = args.execution_mode
        state.approvals = list(dict.fromkeys([*state.approvals, *args.approval]))
    if state.execution_mode == "full":
        result = run_full(state, run_agent=args.run_agent)
    else:
        result = SdlcFlow(initial_state=state, run_agent=args.run_agent).kickoff()
    print(json.dumps(result.model_dump(mode="json"), indent=2))


if __name__ == "__main__":
    main()
