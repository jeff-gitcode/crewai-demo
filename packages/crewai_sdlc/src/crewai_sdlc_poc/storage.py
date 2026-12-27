"""Atomic JSON persistence for workflow state."""

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from .state import WorkflowState, WorkflowStatus


def save_state(state: WorkflowState | Path, path: Path | WorkflowState) -> Path:
    """Atomically save state to a JSON file or state directory."""
    if isinstance(path, WorkflowState) and isinstance(state, (Path, str)):
        state, path = path, state
    if not isinstance(state, WorkflowState):
        raise TypeError("state must be a WorkflowState")

    destination = Path(path)
    if destination.suffix.lower() != ".json":
        destination.mkdir(parents=True, exist_ok=True)
        destination = destination / f"{state.workflow_id}.json"
    else:
        destination.parent.mkdir(parents=True, exist_ok=True)

    fd, temporary_name = tempfile.mkstemp(
        prefix=f".{destination.stem}.",
        suffix=".tmp",
        dir=str(destination.parent),
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as temporary:
            json.dump(
                state.model_dump(mode="json"),
                temporary,
                indent=2,
                ensure_ascii=False,
            )
            temporary.write("\n")
            temporary.flush()
            os.fsync(temporary.fileno())
        os.replace(temporary_name, destination)
    except Exception:
        try:
            os.unlink(temporary_name)
        except FileNotFoundError:
            pass
        raise
    return destination


def load_state(path: Path | str) -> WorkflowState:
    """Load and validate workflow state from JSON."""
    with Path(path).open("r", encoding="utf-8") as source:
        data: Any = json.load(source)
    return WorkflowState.model_validate(data)


def find_resumable_state(
    directory: Path | str,
    workflow_id: str | None = None,
) -> WorkflowState | None:
    """Find a workflow that can be resumed, newest first."""
    directory = Path(directory)
    if not directory.exists():
        return None

    candidates = [
        path
        for path in directory.glob("*.json")
        if path.is_file()
    ]
    candidates.sort(key=lambda path: path.stat().st_mtime, reverse=True)

    for path in candidates:
        try:
            state = load_state(path)
        except (json.JSONDecodeError, OSError, ValueError):
            continue
        if workflow_id is not None and state.workflow_id != workflow_id:
            continue
        if state.status not in {WorkflowStatus.COMPLETED, WorkflowStatus.FAILED}:
            return state
    return None


def atomic_save_json(data: dict[str, Any], path: Path | str) -> Path:
    """Atomically write arbitrary JSON data."""
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(
        prefix=f".{destination.stem}.",
        suffix=".tmp",
        dir=str(destination.parent),
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as temporary:
            json.dump(data, temporary, indent=2, ensure_ascii=False)
            temporary.write("\n")
            temporary.flush()
            os.fsync(temporary.fileno())
        os.replace(temporary_name, destination)
    finally:
        if os.path.exists(temporary_name):
            os.unlink(temporary_name)
    return destination


save_workflow_state = save_state
load_workflow_state = load_state
get_resumable_state = find_resumable_state
atomic_save_state = save_state
