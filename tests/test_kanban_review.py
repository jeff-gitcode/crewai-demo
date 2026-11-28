import io
import json
import subprocess
import tarfile
import zipfile

import pytest

from automation.kanban_github import GitHubError
from automation.kanban_review import (
    ci_warnings,
    extract_evidence,
    parse_report,
    run_review,
)


def test_extract_rejects_traversal_and_links(tmp_path):
    for name, kind in (
        ("../outside", tarfile.REGTYPE),
        ("source/link", tarfile.SYMTYPE),
    ):
        archive = tmp_path / "source.tar.gz"
        with tarfile.open(archive, "w:gz") as source:
            member = tarfile.TarInfo(name)
            member.type = kind
            member.linkname = "/etc/passwd" if kind == tarfile.SYMTYPE else ""
            source.addfile(member)
        with pytest.raises(GitHubError, match="unsafe entry"):
            extract_evidence(archive, tmp_path / "out")


def test_ci_warning_extraction_finds_deprecation_warnings(tmp_path):
    archive = tmp_path / "logs.zip"
    with zipfile.ZipFile(archive, "w") as logs:
        logs.writestr("verify/1.txt", "OK\nStarletteDeprecationWarning: deprecated\n")
    assert "StarletteDeprecationWarning" in ci_warnings(archive)


def test_report_rejects_invalid_or_unresolved_go():
    assert (
        parse_report(
            '```json\n{"decision":"No-Go","evidence":["CI"],"findings":[]}\n```'
        )["decision"]
        == "No-Go"
    )
    with pytest.raises(GitHubError, match="required JSON"):
        parse_report("Go")
    with pytest.raises(GitHubError, match="unresolved"):
        parse_report('{"decision":"Go","evidence":["CI"],"findings":["broken"]}')
    with pytest.raises(GitHubError, match="no evidence"):
        parse_report('{"decision":"Go","evidence":[],"findings":[]}')


def test_review_does_not_expose_project_token_or_execute_pr_code(monkeypatch):
    class Evidence:
        def download(self, endpoint, path):
            if endpoint.endswith("/logs"):
                with zipfile.ZipFile(path, "w") as logs:
                    logs.writestr("verify/log.txt", "Test successful\n")
            else:
                data = b"def value(): return 42\n"
                with tarfile.open(path, "w:gz") as archive:
                    member = tarfile.TarInfo("source/app.py")
                    member.size = len(data)
                    archive.addfile(member, io.BytesIO(data))

        def diff(self, endpoint):
            assert "b" * 40 in endpoint and "a" * 40 in endpoint
            return "+def value(): return 42\n"

        def pages(self, endpoint):
            assert "/check-runs/55/annotations" in endpoint
            return []

    def run(command, **kwargs):
        assert kwargs["env"]["COPILOT_GITHUB_TOKEN"] == "copilot-token"
        assert "SDLC_PROJECT_TOKEN" not in kwargs["env"]
        assert "SDLC_REPOSITORY_READ_TOKEN" not in kwargs["env"]
        assert "--available-tools=view,glob,rg" in command
        assert "--disable-builtin-mcps" in command
        assert (kwargs["cwd"] / "ci-warnings.txt").exists()
        return subprocess.CompletedProcess(
            command,
            0,
            json.dumps({"decision": "No-Go", "evidence": ["CI"], "findings": ["test"]}),
            "",
        )

    monkeypatch.setenv("SDLC_PROJECT_TOKEN", "project-secret")
    monkeypatch.setenv("SDLC_REPOSITORY_READ_TOKEN", "read-secret")
    monkeypatch.setattr(subprocess, "run", run)
    report = run_review(
        Evidence(),
        {"number": 3, "title": "Feature", "body": "Plan"},
        {"number": 7, "headRefOid": "a" * 40, "baseRefOid": "b" * 40},
        99,
        55,
        "copilot-token",
    )
    assert report["decision"] == "No-Go"
