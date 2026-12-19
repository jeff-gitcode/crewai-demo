import dataclasses
import importlib
import os
import threading
from unittest.mock import MagicMock

import pytest

from crewai_sdlc_poc import tracing
from crewai_sdlc_poc.tracing import (
    LangfuseConfig,
    LangfuseConfigError,
    build_trace_metadata,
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


def test_trace_metadata_excludes_credentials():
    config = load_langfuse_config(
        {"LANGFUSE_PUBLIC_KEY": PUBLIC_KEY, "LANGFUSE_SECRET_KEY": SECRET_KEY}
    )

    metadata = build_trace_metadata(config, "workflow-001")

    assert metadata == {"workflow_id": "workflow-001", "environment": "local"}
    serialized = repr(metadata)
    assert PUBLIC_KEY not in serialized
    assert SECRET_KEY not in serialized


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
    instrumentor_cls.return_value.instrument.assert_called_once_with()
    assert get_client.call_count == 2


def test_initialize_applies_instrumentation_once_across_threads(config, langfuse_mocks):
    instrumentor_cls, _, _ = langfuse_mocks
    threads = [threading.Thread(target=initialize_langfuse, args=(config,)) for _ in range(8)]

    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    instrumentor_cls.return_value.instrument.assert_called_once_with()


def test_initialize_creates_client_before_instrumenting(config, langfuse_mocks):
    instrumentor_cls, get_client, _ = langfuse_mocks
    order = []
    get_client.side_effect = lambda: order.append("client") or MagicMock()
    instrumentor_cls.return_value.instrument.side_effect = lambda: order.append("instrument")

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
