import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest
from stub_llm import StubLLM

from crewai_app.sdlc.crews import build_stage_crew
from crewai_app.sdlc.flow import SdlcFlow, run_full
from crewai_app.sdlc.kanban import move_card
from crewai_app.sdlc.models import CampaignState, Stage
from crewai_app.sdlc.roles import roles_for_stage
from crewai_app.sdlc.tools import build_implement_tools, build_repo_tools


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


def test_read_tools_stay_inside_repository(tmp_path):
    (tmp_path / "notes.txt").write_text("notes api\nsecond line\n", encoding="utf-8")
    _, read, search = build_repo_tools(str(tmp_path))
    assert read._run(path="notes.txt") == "notes api\nsecond line\n"
    assert read._run(path="../outside.txt").startswith("error:")
    assert search._run(text="second") == "notes.txt:2: second line"


def test_only_read_stages_receive_repo_tools(tmp_path):
    state = CampaignState(feature="Notes API", repository=str(tmp_path))
    discover = build_stage_crew(Stage.DISCOVER, state, StubLLM(responses=[]))
    implement = build_stage_crew(Stage.IMPLEMENT, state, StubLLM(responses=[]))
    test = build_stage_crew(Stage.TEST, state, StubLLM(responses=[]))
    assert len(discover.agents[0].tools) == 3
    assert [tool.name for tool in implement.agents[0].tools] == [
        "repo_write",
        "create_pull_request",
    ]
    assert test.agents[0].tools == []


def test_plan_roles_map_onto_existing_stages(tmp_path):
    state = CampaignState(feature="Notes API", repository=str(tmp_path))
    crew = build_stage_crew(Stage.SPECIFY, state, StubLLM(responses=[]))
    assert roles_for_stage(Stage.SPECIFY) == ["Product Owner", "Business Analyst"]
    assert (
        "Roles covered: Product Owner, Business Analyst." in crew.tasks[0].description
    )
    assert roles_for_stage(Stage.CICD) == []


def _git_repo(path, branch):
    subprocess.run(["git", "init", "-q", "-b", branch, str(path)], check=True)


def test_repo_write_only_on_feature_branch(tmp_path):
    write = build_implement_tools(str(tmp_path), [])[0]
    assert write._run(path="a.txt", content="x").startswith("error:")
    _git_repo(tmp_path, "master")
    assert "refused" in write._run(path="a.txt", content="x")
    subprocess.run(
        ["git", "-C", str(tmp_path), "switch", "-q", "-c", "feat/notes"], check=True
    )
    assert write._run(path="notes/a.txt", content="x") == "wrote notes/a.txt"
    assert (tmp_path / "notes" / "a.txt").read_text() == "x"
    assert write._run(path="../escape.txt", content="x").startswith("error:")


def test_pull_request_requires_approval(tmp_path):
    pr = build_implement_tools(str(tmp_path), [])[1]
    assert (
        pr._run(title="t", body="b")
        == "error: pull_request approval was not given for this run"
    )


def test_kanban_move_requires_approval_and_verifies_status():
    calls = []

    def fake_run(command, **kwargs):
        calls.append(command)
        if command[2] == "item-edit":
            return SimpleNamespace(stdout="", stderr="")
        return SimpleNamespace(
            stdout=json.dumps({"items": [{"id": "PVTI_1", "status": "In review"}]})
        )

    move = {
        "owner": "jeff-gitcode",
        "project_number": 2,
        "project_id": "PVT_1",
        "item_id": "PVTI_1",
        "field_id": "PVTSSF_1",
        "option_id": "opt-review",
        "status": "In review",
        "run": fake_run,
    }
    with pytest.raises(PermissionError):
        move_card(approvals=[], **move)
    assert calls == []
    assert move_card(approvals=["kanban_move"], **move) == "In review"
    assert [command[2] for command in calls] == ["item-edit", "item-list"]


def _board_state(**overrides):
    values = {
        "feature": "Notes API",
        "project_owner": "jeff-gitcode",
        "project_number": 2,
        "project_id": "PVT_1",
        "project_item_id": "ITEM_1",
        "status_field_id": "FIELD_1",
        "status_option_ids": {"Done": "OPT_DONE"},
    }
    values.update(overrides)
    return CampaignState(**values)


def test_completion_moves_card_only_with_approval_and_board_ids(monkeypatch):
    from crewai_app.sdlc import flow as flow_module

    calls = []
    monkeypatch.setattr(flow_module, "move_card", lambda **kw: calls.append(kw))

    approved = _board_state(approvals=["kanban_move"])
    flow_module._move_card(approved, "Done")
    assert calls[-1]["status"] == "Done"
    assert calls[-1]["option_id"] == "OPT_DONE"
    assert approved.kanban_status == "Done"

    count = len(calls)
    flow_module._move_card(_board_state(approvals=[]), "Done")
    flow_module._move_card(
        _board_state(approvals=["kanban_move"], status_option_ids={}), "Done"
    )
    assert len(calls) == count


def test_full_mode_runs_in_order_and_stops_at_unapproved_gate(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    state = CampaignState(
        feature="Notes API",
        repository=str(tmp_path),
        requested_stage=Stage.DISCOVER,
        execution_mode="full",
        evidence={
            "discover": ["entry points inspected"],
            "specify": ["specification drafted"],
        },
    )
    result = run_full(state, llm=StubLLM(responses=[artifact(), artifact()]))
    assert result.stage is Stage.PLAN
    assert result.status == "blocked"
    assert "requires explicit approval: specification" in result.artifact.stop_reason
    payload = json.loads(Path(result.checkpoint).read_text())
    assert payload["campaign"]["completed_stages"] == ["discover", "specify"]


def test_offline_sdlc_run_uses_repo_tools_and_stops_at_gate(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "app.py").write_text("def create_note(text):\n    return text\n")
    llm = StubLLM(
        responses=[
            'Thought: find the note creator.\nAction: repo_search\nAction Input: {"text": "create_note"}',
            artifact(),
            artifact(),
        ]
    )
    state = CampaignState(
        feature="Notes API",
        repository=str(tmp_path),
        requested_stage=Stage.DISCOVER,
        execution_mode="full",
        evidence={
            "discover": ["create_note located in app.py"],
            "specify": ["specification drafted"],
        },
    )
    result = run_full(state, llm=llm)

    assert result.stage is Stage.PLAN
    assert result.status == "blocked"
    discover_prompt = str(llm.calls[0]["messages"])
    assert "Notes API" in discover_prompt
    assert "Roles covered: Architect." in discover_prompt
    assert any("create_note" in str(call["messages"]) for call in llm.calls[1:])
    payload = json.loads(Path(result.checkpoint).read_text())
    assert payload["campaign"]["completed_stages"] == ["discover", "specify"]
    assert payload["result"]["artifact"]["decision"] == "blocked"


def test_mock_deploy_completes_without_llm_and_real_target_still_gated(
    monkeypatch, tmp_path
):
    monkeypatch.chdir(tmp_path)
    base = {
        "feature": "Notes API",
        "requested_stage": Stage.DEPLOY,
        "execution_mode": "step-by-step",
        "approvals": ["deployment"],
        "completed_stages": ["prepare_deployment"],
        "review_decision": "Go",
        "current_revision": "37c4ee8",
        "final_revision": "37c4ee8",
    }
    mock_state = CampaignState(**base, target_environment="mock")
    result = SdlcFlow(initial_state=mock_state).kickoff()
    assert result.status == "completed"
    assert result.artifact.decision == "go"
    assert any("environment=mock" in item for item in result.artifact.evidence)

    real_state = CampaignState(**base, target_environment="production")
    blocked = SdlcFlow(initial_state=real_state).kickoff()
    assert blocked.status != "completed"
