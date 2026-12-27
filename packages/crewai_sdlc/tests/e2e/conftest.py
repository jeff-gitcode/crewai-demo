"""Fixtures for CLI-subprocess E2E tests."""

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT


@pytest.fixture
def state_root(tmp_path):
    return tmp_path / ".sdlc-runs"


@pytest.fixture
def reports_dir(tmp_path):
    return tmp_path / "reports"


@pytest.fixture
def call_log(tmp_path):
    return tmp_path / "e2e-calls.json"


@pytest.fixture
def run_cli(state_root, reports_dir, call_log):
    def _run(*args):
        env = os.environ.copy()
        env["PYTHONPATH"] = os.pathsep.join(
            [
                str(PACKAGE / "src"),
                str(PACKAGE),
                str(PACKAGE / "tests" / "e2e"),
                env.get("PYTHONPATH", ""),
            ]
        )
        env["CREWAI_TRACING_ENABLED"] = "false"
        env["ALLOW_HOST_SANDBOX_TESTS"] = "true"
        env["E2E_CALL_LOG"] = str(call_log)
        python_dir = Path(sys.executable).parent
        scripts_dir = python_dir / "Scripts"
        kept = [
            entry
            for entry in env.get("PATH", "").split(os.pathsep)
            if entry
            and "docker" not in entry.lower()
            and not (Path(entry) / "docker").exists()
            and not (Path(entry) / "docker.exe").exists()
        ]
        env["PATH"] = os.pathsep.join([str(python_dir), str(scripts_dir), *kept])
        command = [
            sys.executable,
            "-m",
            "tests.e2e._cli_entry",
            *args,
            "--state-root",
            str(state_root),
            "--reports-dir",
            str(reports_dir),
        ]
        completed = subprocess.run(
            command, cwd=ROOT, env=env, capture_output=True, text=True, timeout=120, check=False
        )
        assert completed.returncode == 0, (
            f"CLI failed ({completed.returncode}): {command}\n"
            f"stdout:\n{completed.stdout}\nstderr:\n{completed.stderr}"
        )
        return json.loads(completed.stdout)

    return _run


@pytest.fixture
def workflow_id_from():
    def _get(cli_json):
        value = cli_json.get("workflow_id")
        assert value, cli_json
        return value

    return _get


@pytest.fixture
def load_workflow_state(state_root):
    def _load(workflow_id):
        path = state_root / workflow_id / "workflow.json"
        assert path.is_file(), path
        return json.loads(path.read_text(encoding="utf-8"))

    return _load


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@pytest.fixture
def api_server():
    processes = []

    def _start(app_directory):
        port = _free_port()
        with tempfile.TemporaryFile(mode="w+b") as output:
            process = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    "main:app",
                    "--app-dir",
                    str(app_directory),
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(port),
                ],
                cwd=ROOT,
                stdout=output,
                stderr=subprocess.STDOUT,
            )
            processes.append(process)
            base_url = f"http://127.0.0.1:{port}"

            def _fail(reason):
                return_code = process.poll()
                output.seek(0)
                tail = output.read()[-4000:].decode("utf-8", errors="replace").strip()
                pytest.fail(
                    f"{reason} on {base_url} (return code: {return_code})\n"
                    f"uvicorn output (tail):\n{tail or '<empty>'}"
                )

            for _ in range(80):
                if process.poll() is not None:
                    _fail("API process exited before becoming ready")
                try:
                    response = httpx.get(f"{base_url}/openapi.json", timeout=1)
                    if response.status_code == 200:
                        return base_url
                except httpx.ConnectError:
                    pass
                time.sleep(0.25)
            _fail("API did not become ready")

    yield _start

    for process in processes:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=10)
