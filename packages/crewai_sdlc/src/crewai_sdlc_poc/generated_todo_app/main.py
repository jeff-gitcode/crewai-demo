"""Entrypoint for the generated Todo API."""

from crewai_sdlc_poc.generated_todo_app.fallback import (
    Todo,
    TodoCreate,
    TodoUpdate,
    select_todo_app,
)


def create_app(llm_app_factory=None, environ=None):
    """Composition root: select fallback or provider-backed Todo app."""
    return select_todo_app(llm_app_factory=llm_app_factory, environ=environ)


app = create_app()

__all__ = ["Todo", "TodoCreate", "TodoUpdate", "app", "create_app"]
