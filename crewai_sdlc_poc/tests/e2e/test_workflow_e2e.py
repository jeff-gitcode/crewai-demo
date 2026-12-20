"""End-to-end CLI workflow tests. Run explicitly with: pytest -m e2e."""

import pytest


@pytest.mark.e2e
def test_start_pauses_at_architecture(run_cli, workflow_id_from, load_workflow_state):
    result = run_cli("start", "--objective", "Build a Todo REST API")

    workflow_id = workflow_id_from(result)
    state = load_workflow_state(workflow_id)
    assert state["stage"] == "architecture"
    assert state["status"] == "waiting_architecture_approval"
    assert result["stage"] == "architecture"
