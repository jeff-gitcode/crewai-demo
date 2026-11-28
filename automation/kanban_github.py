"""GitHub API access for the project poller."""

import json
import os
import select
import subprocess
import tempfile
import time
from typing import Any, BinaryIO


class GitHubError(RuntimeError):
    pass


class GitHub:
    def __init__(self, token: str):
        if not token:
            raise GitHubError("The project token is missing")
        self.env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": os.environ.get("HOME", ""),
            "GH_HOST": "github.com",
            "GH_TOKEN": token,
            "GH_PROMPT_DISABLED": "1",
            "NO_COLOR": "1",
        }
        self.token = token

    def _run(self, args: list[str], input_data: str | None = None) -> str:
        try:
            result = subprocess.run(
                ["gh", "api", *args],
                input=input_data,
                text=True,
                capture_output=True,
                env=self.env,
                timeout=60,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise GitHubError(
                f"GitHub API invocation failed: {type(exc).__name__}"
            ) from exc
        if result.returncode:
            message = result.stderr.strip().replace(self.token, "[REDACTED]")
            raise GitHubError(f"GitHub API request failed: {message}")
        return result.stdout

    def graphql(self, query: str, **variables: Any) -> dict[str, Any]:
        payload = json.dumps({"query": query, "variables": variables})
        response = json.loads(self._run(["graphql", "--input", "-"], payload))
        if response.get("errors"):
            raise GitHubError("GitHub GraphQL request returned errors")
        return response["data"]

    def get(self, endpoint: str) -> Any:
        return json.loads(self._run([endpoint]))

    def diff(self, endpoint: str) -> str:
        with tempfile.TemporaryFile() as target:
            self._stream(
                ["-H", "Accept: application/vnd.github.v3.diff", endpoint],
                target,
                2 * 1024 * 1024,
            )
            target.seek(0)
            try:
                return target.read().decode("utf-8")
            except UnicodeDecodeError as exc:
                raise GitHubError("GitHub diff is not valid UTF-8") from exc

    def pages(self, endpoint: str) -> list[dict[str, Any]]:
        pages = json.loads(self._run([endpoint, "--paginate", "--slurp"]))
        return [item for page in pages for item in page]

    def post(self, endpoint: str, payload: dict[str, Any]) -> Any:
        data = json.dumps(payload)
        return json.loads(
            self._run(["--method", "POST", endpoint, "--input", "-"], data)
        )

    def download(self, endpoint: str, path: str) -> None:
        with open(path, "wb") as target:
            self._stream([endpoint], target, 50 * 1024 * 1024)

    def _stream(self, args: list[str], target: BinaryIO, limit: int) -> None:
        try:
            with tempfile.TemporaryFile() as errors:
                process = subprocess.Popen(
                    ["gh", "api", *args],
                    stdout=subprocess.PIPE,
                    stderr=errors,
                    env=self.env,
                )
                try:
                    deadline = time.monotonic() + 120
                    size = 0
                    while True:
                        remaining = deadline - time.monotonic()
                        if (
                            remaining <= 0
                            or not select.select([process.stdout], [], [], remaining)[0]
                        ):
                            raise GitHubError("GitHub download timed out")
                        chunk = os.read(process.stdout.fileno(), 65536)
                        if not chunk:
                            break
                        size += len(chunk)
                        if size > limit:
                            raise GitHubError("GitHub response exceeds the size limit")
                        target.write(chunk)
                    returncode = process.wait(
                        timeout=max(0.1, deadline - time.monotonic())
                    )
                except (GitHubError, subprocess.TimeoutExpired, OSError):
                    if process.poll() is None:
                        process.kill()
                    process.wait()
                    raise
                finally:
                    process.stdout.close()
                if returncode:
                    errors.seek(0)
                    message = (
                        errors.read(8192).decode("utf-8", errors="replace").strip()
                    )
                    raise GitHubError(
                        f"GitHub download failed: {message.replace(self.token, '[REDACTED]')}"
                    )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise GitHubError(f"GitHub download failed: {type(exc).__name__}") from exc
