import json
from pathlib import Path

from stub_llm import StubLLM

from crewai_app.sdlc.flow import SdlcFlow
from crewai_app.sdlc.models import CampaignState, Stage


def artifact(decision="continue"):
    return {
        "summary": "Stage evidence generated",
        "evidence": ["test or inspection evidence"],
        "risks": [],
        "next_stage": "specify",
        "stop_reason": "stage boundary",
        "decision": decision,
    }


def test_flow_prepares_stage_without_llm(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    flow = SdlcFlow(
        initial_state=CampaignState(
            feature="Notes API",
            requested_stage=Stage.DISCOVER,
        )
    )
    result = flow.kickoff()
    assert result.status == "prepared"
    assert result.artifact.decision == "blocked"
    assert "Run with --run-agent" in result.artifact.stop_reason
    assert Path(result.checkpoint).exists()


def test_run_agent_requires_configured_provider(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    for key in ("MODEL", "CREWAI_MODEL", "OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    flow = SdlcFlow(
        initial_state=CampaignState(
            feature="Notes API",
            requested_stage=Stage.DISCOVER,
        ),
        run_agent=True,
    )
    result = flow.kickoff()
    assert result.status == "prepared"
    assert "provider configuration" in result.artifact.stop_reason


def test_stage_without_required_prior_evidence_is_blocked(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    flow = SdlcFlow(
        initial_state=CampaignState(
            feature="Notes API",
            requested_stage=Stage.IMPLEMENT,
        ),
        llm=StubLLM(responses=[artifact()]),
    )
    result = flow.kickoff()
    assert result.status == "blocked"
    assert "completed backlog" in result.artifact.stop_reason


def test_backlog_requires_explicit_approval(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    flow = SdlcFlow(
        initial_state=CampaignState(
            feature="Notes API",
            requested_stage=Stage.BACKLOG,
            completed_stages=["plan"],
        ),
        llm=StubLLM(responses=[artifact()]),
    )
    result = flow.kickoff()
    assert result.status == "blocked"
    assert "backlog" in result.artifact.stop_reason


def test_approved_stage_uses_stub_crew_and_writes_checkpoint(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    state = CampaignState(
        feature="Notes API",
        requested_stage=Stage.BACKLOG,
        completed_stages=["plan"],
        approvals=["implementation_plan", "backlog"],
        evidence={"backlog": ["verified issue and project item"]},
    )
    flow = SdlcFlow(initial_state=state, llm=StubLLM(responses=[artifact()]))
    result = flow.kickoff()
    assert result.status == "completed"
    assert result.kanban_target == "Backlog"
    payload = json.loads(Path(result.checkpoint).read_text())
    assert payload["campaign"]["completed_stages"] == ["plan", "backlog"]
    assert payload["result"]["artifact"]["summary"] == "Stage evidence generated"


def test_crew_output_needs_independent_stage_evidence(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    state = CampaignState(
        feature="Notes API",
        requested_stage=Stage.BACKLOG,
        completed_stages=["plan"],
        approvals=["implementation_plan", "backlog"],
    )
    result = SdlcFlow(
        initial_state=state,
        llm=StubLLM(responses=[artifact()]),
    ).kickoff()
    assert result.status == "prepared"
    assert result.artifact.decision == "blocked"
    assert "independently verified" in result.artifact.stop_reason
    assert (
        "backlog"
        not in json.loads(Path(result.checkpoint).read_text())["campaign"][
            "completed_stages"
        ]
    )


def test_review_go_targets_done_but_requires_revision(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    base = CampaignState(
        feature="Notes API",
        requested_stage=Stage.REVIEW,
        completed_stages=["cicd"],
    )
    blocked = SdlcFlow(
        initial_state=base,
        llm=StubLLM(responses=[artifact("go")]),
    ).kickoff()
    assert blocked.status == "blocked"

    approved = base.model_copy(
        update={
            "final_revision": "abc123",
            "current_revision": "abc123",
            "completed_stages": ["cicd"],
            "evidence": {"review": ["reviewed revision abc123"]},
        }
    )
    completed = SdlcFlow(
        initial_state=approved,
        llm=StubLLM(responses=[artifact("go")]),
    ).kickoff()
    assert completed.status == "completed"
    assert completed.kanban_target == "Done"
    assert completed.kanban_sequence == ["Done"]
    payload = json.loads(Path(completed.checkpoint).read_text())
    assert payload["campaign"]["review_decision"] == "Go"
    assert payload["campaign"]["final_revision"] == "abc123"


def test_prepared_implementation_only_recommends_ready(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    result = SdlcFlow(
        initial_state=CampaignState(
            feature="Notes API",
            requested_stage=Stage.IMPLEMENT,
            execution_mode="stage-only",
            approvals=["implementation_plan"],
        )
    ).kickoff()
    assert result.status == "prepared"
    assert result.kanban_sequence == ["Ready"]


def test_review_go_requires_revision_bound_evidence(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    state = CampaignState(
        feature="Notes API",
        requested_stage=Stage.REVIEW,
        completed_stages=["cicd"],
        final_revision="abc123",
        current_revision="def456",
        evidence={"review": ["reviewed revision abc123"]},
    )
    result = SdlcFlow(
        initial_state=state,
        llm=StubLLM(responses=[artifact("go")]),
    ).kickoff()
    assert result.status == "blocked"
    assert result.kanban_sequence == []


def test_review_requires_both_current_and_final_revision(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    state = CampaignState(
        feature="Notes API",
        requested_stage=Stage.REVIEW,
        completed_stages=["cicd"],
        final_revision="abc123",
        evidence={"review": ["reviewed revision abc123"]},
    )
    result = SdlcFlow(
        initial_state=state,
        llm=StubLLM(responses=[artifact("go")]),
    ).kickoff()
    assert result.status == "blocked"
    assert result.kanban_sequence == []


def test_review_requires_revision_text_in_evidence(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    state = CampaignState(
        feature="Notes API",
        requested_stage=Stage.REVIEW,
        completed_stages=["cicd"],
        final_revision="abc123",
        current_revision="abc123",
        evidence={"review": ["review completed without a revision identifier"]},
    )
    result = SdlcFlow(
        initial_state=state,
        llm=StubLLM(responses=[artifact("go")]),
    ).kickoff()
    assert result.status == "blocked"
    assert result.kanban_target is None
    assert result.kanban_sequence == []
    assert (
        "review"
        not in json.loads(Path(result.checkpoint).read_text())["campaign"][
            "completed_stages"
        ]
    )


def test_full_mode_is_rejected_for_direct_flow_call(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    flow = SdlcFlow(
        initial_state=CampaignState(
            feature="Notes API",
            execution_mode="full",
        )
    )
    try:
        flow.kickoff()
    except ValueError as exc:
        assert "Full mode is not implemented" in str(exc)
    else:
        raise AssertionError("full mode should be rejected")
