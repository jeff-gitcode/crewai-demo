"""Workspace-only text file tools."""

from pathlib import Path


def _workspace_and_path(workspace_root: str | Path, path: str | Path) -> tuple[Path, Path]:
    workspace = Path(workspace_root).expanduser().resolve()
    candidate = Path(path).expanduser()
    if not candidate.is_absolute():
        candidate = workspace / candidate
    candidate = candidate.resolve()

    try:
        candidate.relative_to(workspace)
    except ValueError as exc:
        raise ValueError(f"path escapes workspace root: {path}") from exc

    return workspace, candidate


def read_text(workspace_root: str | Path, path: str | Path) -> str:
    """Read one UTF-8 text file beneath the workspace root."""
    _, candidate = _workspace_and_path(workspace_root, path)
    return candidate.read_text(encoding="utf-8")


def write_text(workspace_root: str | Path, path: str | Path, content: str) -> Path:
    """Write one UTF-8 text file beneath the workspace root."""
    _, candidate = _workspace_and_path(workspace_root, path)
    candidate.parent.mkdir(parents=True, exist_ok=True)
    candidate.write_text(content, encoding="utf-8")
    return candidate
