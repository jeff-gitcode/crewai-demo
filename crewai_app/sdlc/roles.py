from crewai_app.sdlc.models import Stage

ROLE_STAGES: dict[str, Stage] = {
    "Product Owner": Stage.SPECIFY,
    "Business Analyst": Stage.SPECIFY,
    "Architect": Stage.DISCOVER,
    "Planner": Stage.PLAN,
    "Developer": Stage.IMPLEMENT,
    "Code Reviewer": Stage.REVIEW,
    "QA Engineer": Stage.TEST,
    "UAT Validator": Stage.TEST,
    "Release Manager": Stage.PREPARE_DEPLOYMENT,
}


def roles_for_stage(stage: Stage) -> list[str]:
    return [role for role, mapped in ROLE_STAGES.items() if mapped is stage]
