"""Offline CrewAI test LLM copied from the official CrewAI test skill."""

from __future__ import annotations

import copy
import json
from collections.abc import Callable
from typing import Any

from crewai import BaseLLM
from crewai.llms.base_llm import llm_call_context
from pydantic import BaseModel, Field, PrivateAttr


class StubLLM(BaseLLM):
    model: str = "stub/deterministic"
    provider: str = "stub"
    responses: list[Any] = Field(default_factory=list)
    responder: Callable[..., Any] | None = None
    default_response: str = "Stub final answer."
    _cursor: list[int] = PrivateAttr(default_factory=lambda: [0])
    _calls: list[dict[str, Any]] = PrivateAttr(default_factory=list)

    def __init__(self, **data: Any) -> None:
        data.setdefault("model", "stub/deterministic")
        data.setdefault("provider", "stub")
        super().__init__(**data)

    @property
    def calls(self) -> list[dict[str, Any]]:
        return self._calls

    def _to_text(self, value: Any) -> str:
        if isinstance(value, BaseModel):
            return value.model_dump_json()
        if isinstance(value, (dict, list)):
            return json.dumps(value)
        return str(value)

    def _next(self, messages: Any, response_model: type[BaseModel] | None) -> str:
        if self._cursor[0] < len(self.responses):
            item = self.responses[self._cursor[0]]
            self._cursor[0] += 1
            if callable(item) and not isinstance(item, type):
                item = item(messages, response_model)
            return self._to_text(item)
        if self.responder is not None:
            return self._to_text(self.responder(messages, response_model))
        return self.default_response

    def call(
        self,
        messages: Any,
        tools: list[dict[str, Any]] | None = None,
        callbacks: list[Any] | None = None,
        available_functions: dict[str, Any] | None = None,
        from_task: Any = None,
        from_agent: Any = None,
        response_model: type[BaseModel] | None = None,
        **kwargs: Any,
    ) -> Any:
        with llm_call_context():
            text = self._next(messages, response_model)
            self._calls.append(
                {
                    "messages": copy.deepcopy(messages),
                    "response_model": response_model,
                    "tools": tools,
                    "response": text,
                }
            )
            return response_model.model_validate_json(text) if response_model else text
