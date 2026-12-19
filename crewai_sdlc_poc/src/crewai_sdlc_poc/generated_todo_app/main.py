"""Entrypoint for the generated Todo API."""

from crewai_sdlc_poc.generated_todo_app.fallback import (
    Todo,
    TodoCreate,
    TodoUpdate,
    create_fallback_app,
)


def create_app():
    """Create an isolated deterministic Todo app instance."""
    return create_fallback_app()


app = create_app()

__all__ = ["Todo", "TodoCreate", "TodoUpdate", "app", "create_app"]
