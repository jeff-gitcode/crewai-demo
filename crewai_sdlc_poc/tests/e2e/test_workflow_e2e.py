"""End-to-end CLI workflow tests. Run explicitly with: pytest -m e2e."""

import json

import httpx
import pytest

MISSING_TODO_ID = 999999


@pytest.mark.e2e
def test_start_pauses_at_architecture(run_cli, workflow_id_from, load_workflow_state):
    result = run_cli("start", "--objective", "Build a Todo REST API")

    workflow_id = workflow_id_from(result)
    state = load_workflow_state(workflow_id)
    assert state["stage"] == "architecture"
    assert state["status"] == "waiting_architecture_approval"
    assert result["stage"] == "architecture"


@pytest.mark.e2e
def test_happy_path_completes_and_api_smokes(
    run_cli, workflow_id_from, load_workflow_state, state_root, api_server, call_log
):
    started = run_cli("start", "--objective", "Build a Todo REST API")
    workflow_id = workflow_id_from(started)

    approved_arch = run_cli(
        "approve", "--workflow-id", workflow_id, "--kind", "architecture", "--action", "APPROVE"
    )
    # apply_approval records the decision but leaves the status waiting; resume
    # is what transitions the workflow back to RUNNING.
    assert approved_arch["status"] == "waiting_architecture_approval"

    resumed = run_cli("resume", "--workflow-id", workflow_id)
    assert resumed["stage"] == "review"
    assert resumed["status"] == "waiting_final_approval"

    approved_final = run_cli(
        "approve", "--workflow-id", workflow_id, "--kind", "final", "--action", "APPROVE"
    )
    # As with architecture approval, the decision is recorded without changing the status.
    assert approved_final["status"] == "waiting_final_approval"

    completed = run_cli("resume", "--workflow-id", workflow_id)

    state = load_workflow_state(workflow_id)
    assert completed["status"] == "completed"
    assert completed["stage"] == "completed"
    assert state["status"] == "completed"
    assert state["test_results"]["passed"] is True
    assert state["test_results"]["readiness_passed"] is True
    assert state["review_result"]["blocking"] is False

    app_dir = state_root / workflow_id / "app"
    assert (app_dir / "main.py").is_file()
    assert (app_dir / "test_main.py").is_file()
    assert (state_root / workflow_id / "requirements.md").is_file()
    assert (state_root / workflow_id / "design.md").is_file()
    assert any(call["stage"] == "implementation" for call in _calls(call_log))

    base_url = api_server(app_dir)
    assert httpx.get(f"{base_url}/openapi.json", timeout=5).status_code == 200
    assert httpx.get(f"{base_url}/docs", timeout=5).status_code == 200
    listed = httpx.get(f"{base_url}/todos", timeout=5)
    assert listed.status_code == 200
    assert isinstance(listed.json(), list)
    created = httpx.post(f"{base_url}/todos", json={"title": "e2e"}, timeout=5)
    assert created.status_code == 201
    todo_id = created.json()["id"]
    assert httpx.get(f"{base_url}/todos/{todo_id}", timeout=5).status_code == 200
    updated = httpx.put(
        f"{base_url}/todos/{todo_id}", json={"title": "e2e", "completed": True}, timeout=5
    )
    assert updated.status_code == 200
    assert updated.json()["completed"] is True
    assert httpx.get(f"{base_url}/todos/{MISSING_TODO_ID}", timeout=5).status_code == 404
    assert httpx.post(f"{base_url}/todos", json={"title": ""}, timeout=5).status_code == 422
    assert httpx.delete(f"{base_url}/todos/{todo_id}", timeout=5).status_code == 204
    assert httpx.delete(f"{base_url}/todos/{todo_id}", timeout=5).status_code == 404


def _calls(call_log):
    return json.loads(call_log.read_text(encoding="utf-8"))


@pytest.mark.e2e
def test_architecture_rejection_feeds_feedback_into_revision(
    run_cli, workflow_id_from, load_workflow_state, call_log
):
    started = run_cli("start", "--objective", "Build a Todo REST API")
    workflow_id = workflow_id_from(started)

    rejected = run_cli(
        "reject",
        "--workflow-id",
        workflow_id,
        "--kind",
        "architecture",
        "--feedback",
        "Add PUT and DELETE to the design",
    )
    assert rejected["status"] == "running"
    # The CLI exposes state.error_details as "error" in its approval evidence payload.
    assert rejected["error"]["revision_required"] is True

    revised = run_cli("resume", "--workflow-id", workflow_id)
    assert revised["stage"] == "architecture"

    designs = [call["inputs"] for call in _calls(call_log) if call["stage"] == "design"]
    assert len(designs) >= 2
    assert "Add PUT and DELETE to the design" in designs[-1]["requirements"]

    state = load_workflow_state(workflow_id)
    assert "revision_required" not in state["error_details"]

    run_cli(
        "approve", "--workflow-id", workflow_id, "--kind", "architecture", "--action", "APPROVE"
    )
    run_cli("resume", "--workflow-id", workflow_id)
    run_cli("approve", "--workflow-id", workflow_id, "--kind", "final", "--action", "APPROVE")
    completed = run_cli("resume", "--workflow-id", workflow_id)
    assert completed["status"] == "completed"


@pytest.mark.e2e
def test_state_survives_between_cli_processes(
    run_cli, workflow_id_from, load_workflow_state
):
    started = run_cli("start", "--objective", "Build a Todo REST API")
    workflow_id = workflow_id_from(started)

    status = run_cli("status", "--workflow-id", workflow_id)
    assert status["stage"] == "architecture"
    assert status["status"] == "waiting_architecture_approval"

    run_cli(
        "approve", "--workflow-id", workflow_id, "--kind", "architecture", "--action", "APPROVE"
    )
    midway = load_workflow_state(workflow_id)
    assert midway["architecture_approval"] == "approved"

    run_cli("resume", "--workflow-id", workflow_id)
    awaiting_final = load_workflow_state(workflow_id)
    assert awaiting_final["status"] == "waiting_final_approval"

    run_cli("approve", "--workflow-id", workflow_id, "--kind", "final", "--action", "APPROVE")
    final = run_cli("resume", "--workflow-id", workflow_id)
    assert final["status"] == "completed"
    assert load_workflow_state(workflow_id)["final_approval"] == "approved"
