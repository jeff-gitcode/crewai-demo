from crewai_app.sdlc.models import CampaignState, StageArtifact

MOCK_ENVIRONMENT = "mock"


def mock_deploy_artifact(state: CampaignState) -> StageArtifact:
    deployment_id = f"mock-{state.id}"
    return StageArtifact(
        summary=f"Mock deployment to {MOCK_ENVIRONMENT} recorded; no real infrastructure touched.",
        evidence=[
            f"deploymentId={deployment_id}",
            f"environment={MOCK_ENVIRONMENT}",
            "status=success",
        ],
        risks=[],
        next_stage="deploy",
        stop_reason="Mock deploy complete",
        decision="go",
    )
