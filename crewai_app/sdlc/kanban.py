import json
import subprocess
from collections.abc import Callable
from typing import Any

KANBAN_APPROVAL = "kanban_move"


def move_card(
    *,
    owner: str,
    project_number: int,
    project_id: str,
    item_id: str,
    field_id: str,
    option_id: str,
    status: str,
    approvals: list[str],
    run: Callable[..., Any] = subprocess.run,
) -> str:
    """Move one Project item to a Status option, then re-read the board to verify."""
    if KANBAN_APPROVAL not in approvals:
        raise PermissionError("Kanban card moves require kanban_move approval")
    run(
        [
            "gh",
            "project",
            "item-edit",
            "--id",
            item_id,
            "--project-id",
            project_id,
            "--field-id",
            field_id,
            "--single-select-option-id",
            option_id,
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    listing = run(
        [
            "gh",
            "project",
            "item-list",
            str(project_number),
            "--owner",
            owner,
            "--format",
            "json",
            "--limit",
            "100",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    items = json.loads(listing.stdout)["items"]
    current = next(
        (item.get("status") for item in items if item["id"] == item_id), None
    )
    if current != status:
        raise RuntimeError(f"expected card in {status}, found {current}")
    return current
