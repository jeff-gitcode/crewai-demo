import dataclasses
import http.client
import importlib
import os
import threading
import urllib.error
from unittest.mock import MagicMock

import pytest
from crewai.flow.flow import Flow

from crewai_sdlc_poc import smoke_tracing, tracing
from crewai_sdlc_poc.tracing import (
    LangfuseConfig,
    LangfuseConfigError,
    flush_langfuse,
    initialize_langfuse,
    load_langfuse_config,
)

PUBLIC_KEY = "pk-lf-test-public"
SECRET_KEY = "sk-lf-test-secret"
ENV_VARS = (
    "LANGFUSE_PUBLIC_KEY",
    "LANGFUSE_SECRET_KEY",
    "LANGFUSE_BASE_URL",
    "LANGFUSE_TRACING_ENVIRONMENT",
)


def test_load_config_reads_environment_values():
    config = load_langfuse_config(
        {
            "LANGFUSE_PUBLIC_KEY": PUBLIC_KEY,
            "LANGFUSE_SECRET_KEY": SECRET_KEY,
            "LANGFUSE_BASE_URL": "http://langfuse.test:3000/",
            "LANGFUSE_TRACING_ENVIRONMENT": "staging",
        }
    )

    assert config == LangfuseConfig(
        base_url="http://langfuse.test:3000",
        public_key=PUBLIC_KEY,
        secret_key=SECRET_KEY,
        environment="staging",
    )


def test_load_config_defaults_to_local_instance():
    config = load_langfuse_config(
        {"LANGFUSE_PUBLIC_KEY": PUBLIC_KEY, "LANGFUSE_SECRET_KEY": SECRET_KEY}
    )

    assert config.base_url == "http://localhost:3000"
    assert config.environment == "local"


@pytest.mark.parametrize(
    ("env", "missing"),
    [
        ({"LANGFUSE_SECRET_KEY": SECRET_KEY}, "LANGFUSE_PUBLIC_KEY"),
        ({"LANGFUSE_PUBLIC_KEY": PUBLIC_KEY}, "LANGFUSE_SECRET_KEY"),
        (
            {"LANGFUSE_PUBLIC_KEY": "  ", "LANGFUSE_SECRET_KEY": SECRET_KEY},
            "LANGFUSE_PUBLIC_KEY",
        ),
        (
            {"LANGFUSE_PUBLIC_KEY": PUBLIC_KEY, "LANGFUSE_SECRET_KEY": ""},
            "LANGFUSE_SECRET_KEY",
        ),
        ({}, "LANGFUSE_PUBLIC_KEY"),
    ],
)
def test_load_config_rejects_missing_or_blank_keys(env, missing):
    with pytest.raises(LangfuseConfigError, match=missing):
        load_langfuse_config(env)


def test_config_is_immutable_and_hides_secrets_in_repr():
    config = LangfuseConfig(
        base_url="http://localhost:3000",
        public_key=PUBLIC_KEY,
        secret_key=SECRET_KEY,
        environment="local",
    )

    with pytest.raises(dataclasses.FrozenInstanceError):
        config.secret_key = "other"
    assert SECRET_KEY not in repr(config)
    assert PUBLIC_KEY not in repr(config)


@pytest.mark.parametrize(
    "module",
    [
        "langfuse",
        "openinference.instrumentation.crewai",
        "opentelemetry.exporter.otlp.proto.http.trace_exporter",
        "opentelemetry.sdk.trace",
    ],
)
def test_tracing_dependencies_are_importable(module):
    assert importlib.import_module(module)


@pytest.fixture
def config():
    return LangfuseConfig(
        base_url="http://localhost:3000",
        public_key=PUBLIC_KEY,
        secret_key=SECRET_KEY,
        environment="local",
    )


@pytest.fixture
def langfuse_mocks(monkeypatch):
    # Pre-setting each variable makes monkeypatch restore the original environment.
    for name in ENV_VARS:
        monkeypatch.setenv(name, "unset")
    monkeypatch.setattr(tracing, "_instrumented", False)
    instrumentor_cls = MagicMock(name="CrewAIInstrumentor")
    client = MagicMock(name="langfuse-client")
    get_client = MagicMock(name="get_client", return_value=client)
    monkeypatch.setattr(tracing, "CrewAIInstrumentor", instrumentor_cls)
    monkeypatch.setattr(tracing, "get_client", get_client)
    return instrumentor_cls, get_client, client


def test_initialize_sets_langfuse_environment_and_returns_client(config, langfuse_mocks):
    _, get_client, client = langfuse_mocks

    result = initialize_langfuse(config)

    assert result is client
    get_client.assert_called_once_with()
    assert os.environ["LANGFUSE_PUBLIC_KEY"] == PUBLIC_KEY
    assert os.environ["LANGFUSE_SECRET_KEY"] == SECRET_KEY
    assert os.environ["LANGFUSE_BASE_URL"] == "http://localhost:3000"
    assert os.environ["LANGFUSE_TRACING_ENVIRONMENT"] == "local"


def test_initialize_applies_instrumentation_once(config, langfuse_mocks):
    instrumentor_cls, get_client, _ = langfuse_mocks

    initialize_langfuse(config)
    initialize_langfuse(config)

    instrumentor_cls.assert_called_once_with()
    instrumentor_cls.return_value.instrument.assert_called_once_with(
        skip_dep_check=True, use_event_listener=True
    )
    assert get_client.call_count == 2


def test_initialize_applies_instrumentation_once_across_threads(config, langfuse_mocks):
    instrumentor_cls, _, _ = langfuse_mocks
    threads = [threading.Thread(target=initialize_langfuse, args=(config,)) for _ in range(8)]

    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    instrumentor_cls.return_value.instrument.assert_called_once_with(
        skip_dep_check=True, use_event_listener=True
    )


def test_initialize_creates_client_before_instrumenting(config, langfuse_mocks):
    instrumentor_cls, get_client, _ = langfuse_mocks
    order = []
    get_client.side_effect = lambda: order.append("client") or MagicMock()
    instrumentor_cls.return_value.instrument.side_effect = lambda **kwargs: order.append(
        "instrument"
    )

    initialize_langfuse(config)

    assert order == ["client", "instrument"]


def test_initialize_retries_instrumentation_after_failure(config, langfuse_mocks):
    instrumentor_cls, _, _ = langfuse_mocks
    instrument = instrumentor_cls.return_value.instrument
    instrument.side_effect = [RuntimeError("boom"), None]

    with pytest.raises(RuntimeError):
        initialize_langfuse(config)
    initialize_langfuse(config)

    assert instrument.call_count == 2


def test_flush_flushes_the_given_client(langfuse_mocks):
    _, get_client, client = langfuse_mocks
    other = MagicMock(name="other-client")

    flush_langfuse(other)

    other.flush.assert_called_once_with()
    client.flush.assert_not_called()
    get_client.assert_not_called()


def test_flush_defaults_to_the_shared_client(langfuse_mocks):
    _, _, client = langfuse_mocks

    flush_langfuse()

    client.flush.assert_called_once_with()


class FakeResponse:
    def __init__(self, status):
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return False


def test_http_ready_requests_health_endpoint():
    calls = []

    def urlopen(url, timeout):
        calls.append((url, timeout))
        return FakeResponse(200)

    assert smoke_tracing.check_http_ready("http://localhost:3000", timeout=3, urlopen=urlopen)
    assert calls == [("http://localhost:3000/api/public/health", 3)]


@pytest.mark.parametrize(
    "failure",
    [
        urllib.error.URLError("refused"),
        ConnectionRefusedError(),
        TimeoutError(),
        http.client.RemoteDisconnected("closed"),
    ],
)
def test_http_ready_is_false_when_langfuse_is_unreachable(failure):
    def urlopen(url, timeout):
        raise failure

    assert not smoke_tracing.check_http_ready("http://localhost:3000", urlopen=urlopen)


def test_http_ready_is_false_for_unhealthy_status():
    assert not smoke_tracing.check_http_ready(
        "http://localhost:3000", urlopen=lambda url, timeout: FakeResponse(503)
    )


def test_http_ready_rejects_non_http_schemes_without_opening():
    urlopen = MagicMock()

    assert not smoke_tracing.check_http_ready("file:///etc/passwd", urlopen=urlopen)
    urlopen.assert_not_called()


def test_auth_check_reports_success_and_failure():
    client = MagicMock()
    client.auth_check.return_value = True
    assert smoke_tracing.check_auth(client)

    client.auth_check.return_value = False
    assert not smoke_tracing.check_auth(client)

    client.auth_check.side_effect = RuntimeError("401")
    assert not smoke_tracing.check_auth(client)


def _root_observation(workflow_id="wf-1"):
    return MagicMock(metadata={"workflow_id": workflow_id, "environment": "local"})


def _observations(*observations):
    return MagicMock(data=list(observations))


def test_wait_for_trace_queries_the_named_root_observation():
    client = MagicMock()
    client.api.observations.get_many.return_value = _observations(_root_observation())

    assert smoke_tracing.wait_for_trace(client, "trace-1", "wf-1", sleep=MagicMock())

    kwargs = client.api.observations.get_many.call_args.kwargs
    assert kwargs["trace_id"] == "trace-1"
    assert kwargs["name"] == "crewai-sdlc-run"
    assert kwargs["is_root_observation"] is True


def test_wait_for_trace_retries_until_ingested():
    client = MagicMock()
    client.api.observations.get_many.side_effect = [
        RuntimeError("not ready"),
        _observations(),
        _observations(_root_observation()),
    ]
    sleep = MagicMock()

    assert smoke_tracing.wait_for_trace(client, "trace-1", "wf-1", attempts=5, delay=2, sleep=sleep)

    assert client.api.observations.get_many.call_count == 3
    assert [call.args for call in sleep.call_args_list] == [(2,), (2,)]


def test_wait_for_trace_gives_up_after_the_last_attempt():
    client = MagicMock()
    client.api.observations.get_many.return_value = _observations()
    sleep = MagicMock()

    assert not smoke_tracing.wait_for_trace(client, "trace-1", "wf-1", attempts=3, sleep=sleep)

    assert client.api.observations.get_many.call_count == 3
    assert sleep.call_count == 2


@pytest.mark.parametrize(
    "observations",
    [
        [_root_observation("other-workflow")],
        [_root_observation(), _root_observation()],
        [MagicMock(metadata=None)],
    ],
)
def test_wait_for_trace_requires_exactly_one_matching_workflow(observations):
    client = MagicMock()
    client.api.observations.get_many.return_value = _observations(*observations)

    assert not smoke_tracing.wait_for_trace(client, "trace-1", "wf-1", attempts=1)


@pytest.fixture
def smoke(monkeypatch, config):
    events = []
    client = MagicMock(name="langfuse-client")
    client.auth_check.side_effect = lambda: events.append("auth") or True
    client.flush.side_effect = lambda: events.append("flush")
    client.get_current_trace_id.return_value = "trace-1"
    client.api.projects.get.return_value = MagicMock(data=[MagicMock()])
    client.api.projects.get.return_value.data[0].name = "CrewAI Demo"

    class FakeFlow:
        def __init__(self, **kwargs):
            pass

        def kickoff(self):
            events.append("flow")
            return smoke_tracing.PROVIDER_FREE_RESULT

    def trace_cli_kickoff(cfg, workflow_id, kickoff):
        events.append(f"trace:{workflow_id}")
        result = kickoff()
        events.append("kickoff-done")
        return result

    monkeypatch.setattr(smoke_tracing, "ProviderFreeFlow", FakeFlow)
    monkeypatch.setattr(
        smoke_tracing, "check_http_ready", lambda url: events.append("http") or True
    )
    monkeypatch.setattr(
        smoke_tracing, "initialize_langfuse", lambda cfg: events.append("initialize") or client
    )
    monkeypatch.setattr(smoke_tracing, "trace_cli_kickoff", trace_cli_kickoff)
    monkeypatch.setattr(
        smoke_tracing,
        "wait_for_trace",
        lambda c, trace_id, workflow_id: events.append(f"verify:{trace_id}:{workflow_id}") or True,
    )
    lines = []
    return events, client, lines


def test_run_smoke_checks_runs_traced_flow_flushes_then_verifies(config, smoke):
    events, _, lines = smoke

    assert smoke_tracing.run_smoke(config, workflow_id="wf-1", emit=lines.append)

    assert events == [
        "http",
        "initialize",
        "auth",
        "trace:wf-1",
        "flow",
        "kickoff-done",
        "flush",
        "verify:trace-1:wf-1",
    ]
    assert lines == [
        "langfuse http: ok",
        "langfuse auth: ok",
        "smoke run: ok (span=crewai-sdlc-run, workflow_id=wf-1, provider_calls=none)",
        "langfuse flush: ok",
        "langfuse trace: visible (trace_id=trace-1, project=CrewAI Demo)",
    ]


def test_run_smoke_generates_a_workflow_id(config, smoke):
    events, _, lines = smoke

    assert smoke_tracing.run_smoke(config, emit=lines.append)

    workflow_id = next(e for e in events if e.startswith("trace:")).removeprefix("trace:")
    assert workflow_id.startswith("smoke-")
    assert f"verify:trace-1:{workflow_id}" in events


def test_run_smoke_output_never_contains_credentials(config, smoke):
    _, _, lines = smoke

    smoke_tracing.run_smoke(config, workflow_id="wf-1", emit=lines.append)

    assert lines
    assert PUBLIC_KEY not in "\n".join(lines)
    assert SECRET_KEY not in "\n".join(lines)


def test_run_smoke_stops_before_initializing_when_http_is_not_ready(monkeypatch, config, smoke):
    events, _, lines = smoke
    monkeypatch.setattr(smoke_tracing, "check_http_ready", lambda url: False)

    assert not smoke_tracing.run_smoke(config, workflow_id="wf-1", emit=lines.append)

    assert events == []
    assert lines == ["langfuse http: FAIL (health endpoint not ready)"]


def test_run_smoke_stops_before_kickoff_when_auth_fails(config, smoke):
    events, client, lines = smoke
    client.auth_check.side_effect = lambda: events.append("auth") or False

    assert not smoke_tracing.run_smoke(config, workflow_id="wf-1", emit=lines.append)

    assert events == ["http", "initialize", "auth"]
    assert lines[-1].startswith("langfuse auth: FAIL")


def test_run_smoke_reports_kickoff_failure_without_its_message(monkeypatch, config, smoke):
    events, _, lines = smoke

    def failing_trace(cfg, workflow_id, kickoff):
        raise RuntimeError("credential-bearing detail")

    monkeypatch.setattr(smoke_tracing, "trace_cli_kickoff", failing_trace)

    assert not smoke_tracing.run_smoke(config, workflow_id="wf-1", emit=lines.append)

    assert lines[-1] == "smoke run: FAIL (RuntimeError)"
    assert "flush" not in events
    assert "credential-bearing detail" not in "\n".join(lines)


def test_run_smoke_fails_without_an_active_trace(config, smoke):
    events, client, lines = smoke
    client.get_current_trace_id.return_value = None

    assert not smoke_tracing.run_smoke(config, workflow_id="wf-1", emit=lines.append)

    assert lines[-1] == "smoke run: FAIL (no active trace id)"
    assert "flush" not in events


def test_run_smoke_fails_when_the_explicit_flush_fails(config, smoke):
    events, client, lines = smoke
    client.flush.side_effect = ConnectionError("langfuse down")

    assert not smoke_tracing.run_smoke(config, workflow_id="wf-1", emit=lines.append)

    assert lines[-1] == "langfuse flush: FAIL (ConnectionError)"
    assert not any(e.startswith("verify") for e in events)


def test_run_smoke_fails_when_the_trace_is_not_visible(monkeypatch, config, smoke):
    _, _, lines = smoke
    monkeypatch.setattr(smoke_tracing, "wait_for_trace", lambda *args: False)

    assert not smoke_tracing.run_smoke(config, workflow_id="wf-1", emit=lines.append)

    assert lines[-1] == "langfuse trace: FAIL (trace_id=trace-1 not visible)"


@pytest.fixture
def crewai_offline(monkeypatch):
    monkeypatch.setenv("CREWAI_DISABLE_TELEMETRY", "true")


def test_provider_free_flow_is_a_real_crewai_flow_that_needs_no_provider(crewai_offline):
    assert issubclass(smoke_tracing.ProviderFreeFlow, Flow)

    result = smoke_tracing.ProviderFreeFlow(tracing=False).kickoff()

    assert result == smoke_tracing.PROVIDER_FREE_RESULT


def test_provider_free_kickoff_runs_the_flow_and_returns_the_active_trace_id(crewai_offline):
    client = MagicMock()
    client.get_current_trace_id.return_value = "trace-9"

    assert smoke_tracing.provider_free_kickoff(client) == "trace-9"


def test_provider_free_kickoff_fails_when_the_flow_does_not_complete(monkeypatch):
    class IncompleteFlow:
        def __init__(self, **kwargs):
            pass

        def kickoff(self):
            return None

    monkeypatch.setattr(smoke_tracing, "ProviderFreeFlow", IncompleteFlow)
    client = MagicMock()

    with pytest.raises(RuntimeError, match="did not complete"):
        smoke_tracing.provider_free_kickoff(client)

    client.get_current_trace_id.assert_not_called()


def test_load_local_env_loads_values_without_overriding_the_process(monkeypatch, tmp_path):
    for name in ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_BASE_URL"):
        monkeypatch.setenv(name, "unset")
    monkeypatch.delenv("LANGFUSE_PUBLIC_KEY")
    monkeypatch.setenv("LANGFUSE_BASE_URL", "http://process:3000")
    env_file = tmp_path / ".env"
    env_file.write_text(
        "LANGFUSE_PUBLIC_KEY=from-file\nLANGFUSE_BASE_URL=http://file:3000\n", encoding="utf-8"
    )

    assert smoke_tracing.load_local_env(env_file)

    assert os.environ["LANGFUSE_PUBLIC_KEY"] == "from-file"
    assert os.environ["LANGFUSE_BASE_URL"] == "http://process:3000"


def test_load_local_env_returns_false_for_a_missing_file(tmp_path):
    assert not smoke_tracing.load_local_env(tmp_path / "missing.env")


@pytest.fixture
def smoke_env(monkeypatch):
    monkeypatch.setattr(smoke_tracing, "load_local_env", lambda path=None: True)
    for name in ENV_VARS:
        monkeypatch.setenv(name, "unset")
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", PUBLIC_KEY)
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", SECRET_KEY)


@pytest.mark.parametrize(("passed", "code"), [(True, 0), (False, 1)])
def test_main_maps_smoke_result_to_exit_code(monkeypatch, smoke_env, passed, code):
    run_smoke = MagicMock(return_value=passed)
    monkeypatch.setattr(smoke_tracing, "run_smoke", run_smoke)

    assert smoke_tracing.main(["--workflow-id", "wf-1"]) == code

    config = run_smoke.call_args.args[0]
    assert (config.public_key, config.secret_key) == (PUBLIC_KEY, SECRET_KEY)
    assert run_smoke.call_args.kwargs == {"workflow_id": "wf-1"}


def test_main_reports_missing_credentials_without_running(monkeypatch, smoke_env, capsys):
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "")
    run_smoke = MagicMock()
    monkeypatch.setattr(smoke_tracing, "run_smoke", run_smoke)

    assert smoke_tracing.main([]) == 1

    output = capsys.readouterr().out
    assert "LANGFUSE_SECRET_KEY" in output
    assert PUBLIC_KEY not in output
    run_smoke.assert_not_called()
