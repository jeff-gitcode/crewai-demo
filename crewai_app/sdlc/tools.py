import subprocess
from pathlib import Path

from crewai.tools import BaseTool
from pydantic import BaseModel, Field

SKIP_DIRS = {".git", ".venv", "node_modules", "__pycache__", ".checkpoints"}
MAX_READ_CHARS = 20_000
MAX_RESULTS = 50


class GlobArgs(BaseModel):
    pattern: str = Field(
        description="Glob relative to the repository, e.g. 'crewai_app/**/*.py'"
    )


class ReadArgs(BaseModel):
    path: str = Field(description="Repository-relative file path")


class SearchArgs(BaseModel):
    text: str = Field(description="Literal text to find in files")
    glob: str = Field(
        default="**/*", description="Optional glob to limit files searched"
    )


def _resolve(root: Path, relative: str) -> Path:
    target = (root / relative).resolve()
    if not target.is_relative_to(root):
        raise ValueError(f"path escapes the repository: {relative}")
    return target


def _files(root: Path, pattern: str):
    for path in root.glob(pattern):
        if path.is_file() and not SKIP_DIRS.intersection(path.relative_to(root).parts):
            yield path


class RepoGlobTool(BaseTool):
    name: str = "repo_glob"
    description: str = "List repository files matching a glob pattern."
    args_schema: type[BaseModel] = GlobArgs
    root: str

    def _run(self, pattern: str) -> str:
        root = Path(self.root).resolve()
        try:
            matches = sorted(
                str(path.relative_to(root)) for path in _files(root, pattern)
            )
        except ValueError as exc:
            return f"error: {exc}"
        return "\n".join(matches[:MAX_RESULTS]) or "no matches"


class RepoReadTool(BaseTool):
    name: str = "repo_read"
    description: str = (
        "Read a text file inside the repository (truncated to 20000 characters)."
    )
    args_schema: type[BaseModel] = ReadArgs
    root: str

    def _run(self, path: str) -> str:
        root = Path(self.root).resolve()
        try:
            target = _resolve(root, path)
            return target.read_text(encoding="utf-8")[:MAX_READ_CHARS]
        except (ValueError, OSError, UnicodeDecodeError) as exc:
            return f"error: {exc}"


class RepoSearchTool(BaseTool):
    name: str = "repo_search"
    description: str = (
        "Find literal text in repository files; returns path:line matches."
    )
    args_schema: type[BaseModel] = SearchArgs
    root: str

    def _run(self, text: str, glob: str = "**/*") -> str:
        root = Path(self.root).resolve()
        hits: list[str] = []
        for path in sorted(_files(root, glob)):
            try:
                lines = path.read_text(encoding="utf-8").splitlines()
            except (OSError, UnicodeDecodeError):
                continue
            for number, line in enumerate(lines, start=1):
                if text in line:
                    hits.append(f"{path.relative_to(root)}:{number}: {line.strip()}")
                    if len(hits) >= MAX_RESULTS:
                        return "\n".join(hits)
        return "\n".join(hits) or "no matches"


PROTECTED_BRANCHES = {"master", "main"}


class WriteArgs(BaseModel):
    path: str = Field(
        description="Repository-relative file path to create or overwrite"
    )
    content: str = Field(description="Complete file content")


class PullRequestArgs(BaseModel):
    title: str = Field(description="Pull request title")
    body: str = Field(description="Pull request body")


def _current_branch(root: Path) -> str:
    result = subprocess.run(
        ["git", "-C", str(root), "symbolic-ref", "--short", "HEAD"],
        capture_output=True,
        text=True,
        check=True,
    )
    branch = result.stdout.strip()
    if branch in PROTECTED_BRANCHES:
        raise ValueError(f"writes and pull requests are refused on branch '{branch}'")
    return branch


class RepoWriteTool(BaseTool):
    name: str = "repo_write"
    description: str = (
        "Write a text file in the repository on the current feature branch "
        "(refused on master, main, or a detached HEAD)."
    )
    args_schema: type[BaseModel] = WriteArgs
    root: str

    def _run(self, path: str, content: str) -> str:
        root = Path(self.root).resolve()
        try:
            _current_branch(root)
            target = _resolve(root, path)
            if ".git" in target.relative_to(root).parts:
                raise ValueError("writes inside .git are refused")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        except (ValueError, OSError, subprocess.SubprocessError) as exc:
            return f"error: {exc}"
        return f"wrote {path}"


class PullRequestTool(BaseTool):
    name: str = "create_pull_request"
    description: str = (
        "Open a pull request from the current feature branch. Only works when "
        "pull_request approval was given for this run."
    )
    args_schema: type[BaseModel] = PullRequestArgs
    root: str
    approved: bool = False

    def _run(self, title: str, body: str) -> str:
        if not self.approved:
            return "error: pull_request approval was not given for this run"
        root = Path(self.root).resolve()
        try:
            branch = _current_branch(root)
            result = subprocess.run(
                [
                    "gh",
                    "pr",
                    "create",
                    "--title",
                    title,
                    "--body",
                    body,
                    "--head",
                    branch,
                ],
                cwd=root,
                capture_output=True,
                text=True,
                check=False,
            )
        except (ValueError, subprocess.SubprocessError) as exc:
            return f"error: {exc}"
        return result.stdout.strip() or result.stderr.strip()


def build_implement_tools(repository: str, approvals: list[str]) -> list[BaseTool]:
    root = str(Path(repository).resolve())
    return [
        RepoWriteTool(root=root),
        PullRequestTool(root=root, approved="pull_request" in approvals),
    ]


def build_repo_tools(repository: str) -> list[BaseTool]:
    root = str(Path(repository).resolve())
    return [
        RepoGlobTool(root=root),
        RepoReadTool(root=root),
        RepoSearchTool(root=root),
    ]
