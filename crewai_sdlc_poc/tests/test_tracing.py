import dataclasses
import importlib

import pytest

from crewai_sdlc_poc.tracing import (
    LangfuseConfig,
    LangfuseConfigError,
    build_trace_metadata,
    load_langfuse_config,
)

PUBLIC_KEY = "pk-lf-test-public"
SECRET_KEY = "sk-lf-test-secret"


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
