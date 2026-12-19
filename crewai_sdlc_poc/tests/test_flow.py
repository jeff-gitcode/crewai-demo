from unittest.mock import MagicMock

import pytest

from crewai_sdlc_poc import cli
from crewai_sdlc_poc.flows import sdlc_flow
from crewai_sdlc_poc.flows.sdlc_flow import run_traced_kickoff, trace_kickoff
from crewai_sdlc_poc.tracing import LangfuseConfig

PUBLIC_KEY = "pk-lf-test-public"
SECRET_KEY = "sk-lf-test-secret"


class Recorder:
    """Records ordered events from a fake Langfuse client and propagation context."""

    def __init__(self):
        self.events = []
        self.observation_kwargs = None
        self.propagated_kwargs = None
        self.client = MagicMock(name="langfuse-client")
        self.client.start_as_current_observation.side_effect = self._observation
        self.client.flush.side_effect = lambda: self.events.append("flush")

    def _observation(self, **kwargs):
        self.observation_kwargs = kwargs
        return self._context("observation")

    def propagate(self, **kwargs):
        self.propagated_kwargs = kwargs
        return self._context("propagate")

    def _context(self, label):
        recorder = self

        class Context:
            def __enter__(self):
                recorder.events.append(f"enter {label}")

            def __exit__(self, *exc_info):
                recorder.events.append(f"exit {label}")
                return False

        return Context()


@pytest.fixture
def recorder(monkeypatch):
    recorder = Recorder()
    monkeypatch.setattr(sdlc_flow, "propagate_attributes", recorder.propagate)
    return recorder


@pytest.fixture
def config():
    return LangfuseConfig(
        base_url="http://localhost:3000",
        public_key=PUBLIC_KEY,
        secret_key=SECRET_KEY,
        environment="staging",
    )


def test_trace_kickoff_creates_named_observation_and_flushes(recorder):
    def kickoff():
        recorder.events.append("kickoff")
        return {"approved": True}

    result = trace_kickoff(recorder.client, "workflow-001", kickoff, environment="local")

    assert result == {"approved": True}
    assert recorder.observation_kwargs["name"] == "crewai-sdlc-run"
    assert recorder.events == [
        "enter observation",
        "enter propagate",
        "kickoff",
        "exit propagate",
        "exit observation",
        "flush",
    ]
    recorder.client.flush.assert_called_once_with()


def test_trace_kickoff_propagates_workflow_id_and_environment_only(recorder):
    trace_kickoff(recorder.client, "workflow-001", lambda: "secret-result", environment="staging")

    assert recorder.propagated_kwargs == {
        "metadata": {"workflow_id": "workflow-001", "environment": "staging"},
        "environment": "staging",
    }
    traced = repr((recorder.observation_kwargs, recorder.propagated_kwargs))
    assert "secret-result" not in traced
    assert "input" not in recorder.observation_kwargs
    assert "output" not in recorder.observation_kwargs


def test_trace_kickoff_flushes_and_reraises_the_original_error(recorder):
    error = RuntimeError("stage failed")
    calls = []

    def kickoff():
        calls.append(1)
        raise error

    with pytest.raises(RuntimeError) as raised:
        trace_kickoff(recorder.client, "workflow-001", kickoff)

    assert raised.value is error
    assert calls == [1]
    assert recorder.events[-3:] == ["exit propagate", "exit observation", "flush"]


def test_trace_kickoff_does_not_mask_kickoff_error_when_flush_fails(recorder):
    recorder.client.flush.side_effect = ConnectionError("langfuse down")

    with pytest.raises(RuntimeError, match="stage failed"):
        trace_kickoff(recorder.client, "workflow-001", _raise_stage_failed)


def test_trace_kickoff_returns_result_when_flush_fails(recorder):
    recorder.client.flush.side_effect = ConnectionError("langfuse down")

    assert trace_kickoff(recorder.client, "workflow-001", lambda: "done") == "done"


def test_run_traced_kickoff_uses_configured_environment(recorder, config):
    result = run_traced_kickoff(recorder.client, config, "workflow-001", lambda: 42)

    assert result == 42
    assert recorder.propagated_kwargs["environment"] == "staging"
    assert recorder.propagated_kwargs["metadata"] == {
        "workflow_id": "workflow-001",
        "environment": "staging",
    }
    traced = repr((recorder.observation_kwargs, recorder.propagated_kwargs))
    assert PUBLIC_KEY not in traced
    assert SECRET_KEY not in traced


def test_trace_cli_kickoff_initializes_tracing_before_kickoff(monkeypatch, recorder, config):
    initialize = MagicMock(
        side_effect=lambda cfg: recorder.events.append("initialize") or recorder.client
    )
    monkeypatch.setattr(cli, "initialize_langfuse", initialize)

    result = cli.trace_cli_kickoff(
        config, "workflow-001", lambda: recorder.events.append("kickoff") or "ok"
    )

    assert result == "ok"
    initialize.assert_called_once_with(config)
    assert recorder.events[0] == "initialize"
    assert recorder.events.index("kickoff") > 0
    assert recorder.events[-1] == "flush"


def _raise_stage_failed():
    raise RuntimeError("stage failed")
