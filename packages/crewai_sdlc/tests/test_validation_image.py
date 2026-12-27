from pathlib import Path


def test_validation_image_defaults_to_python_slim_when_not_configured(monkeypatch):
    monkeypatch.delenv("CREWAI_VALIDATION_DOCKER_IMAGE", raising=False)
    # The implementation will expose this selector through a helper.
    from crewai_sdlc_poc.tools.sandbox_tools import validation_docker_image

    assert validation_docker_image() == "crewai-sdlc-validation:local"


def test_validation_image_can_be_configured(monkeypatch):
    from crewai_sdlc_poc.tools.sandbox_tools import validation_docker_image

    monkeypatch.setenv("CREWAI_VALIDATION_DOCKER_IMAGE", "example/validation:1")
    assert validation_docker_image() == "example/validation:1"


def test_validation_dockerfile_declares_required_tools():
    package_root = Path(__file__).resolve().parents[1]
    dockerfile = package_root / "Dockerfile.validation"

    assert dockerfile.is_file()
    content = dockerfile.read_text(encoding="utf-8")
    for required in ("python", "ruff", "pytest", "fastapi", "httpx"):
        assert required in content
