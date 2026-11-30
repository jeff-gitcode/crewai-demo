"""Run the Add Notes API SDLC as a live agent chat.

The chat runbook (``docs/sdlc/add-notes-api-chat-runbook.md``) is the script:
this runner parses its steps, executes each stage in an isolated detached
worktree with a real model, writes every bubble to a JSONL event log that
``scripts/notes_sdlc_chat_view.py`` streams as a chat window, and stops at the
runbook's gates with visibly-marked scripted approvals so an unattended run
still shows where a human would speak.

Nothing here replays a recording. The discovery, specifications, plan, code,
tests, and review in the worktree are produced during the run, and every number
quoted back to the user comes from a command this process executed.

Model protocol: short decisions come back as one JSON object (``say`` plus the
path it wants to touch); file bodies come back as plain text. Wrapping source
code inside JSON escapes it twice and truncates on long files, so only metadata
is ever JSON.

Engines:

``opencode-go``  Claude Haiku 5.5 on OpenCode Go (default; key from
                 ``OPENCODE_GO_API_KEY`` or the ``ocgo`` entry in ~/.copilot/providers.json)
``ollama``   local model over the Ollama HTTP API (``gemma4:e4b``)
``copilot``  the Copilot CLI in non-interactive mode (``-p``); needs quota left

Example::

    python scripts/notes_sdlc_agent.py --engine ollama --model gemma4:e4b \
        --worktree .campaign/live --log .e2e/notes-sdlc-chat.jsonl
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

ROOT = Path(__file__).resolve().parents[1]
RUNBOOK = ROOT / "docs" / "sdlc" / "add-notes-api-chat-runbook.md"
PYTHON = sys.executable

FEATURE = "Add Notes API"
HEADINGS = (
    "Stage",
    "Feature",
    "Outcome",
    "Evidence",
    "Artifact",
    "Remaining Decisions",
    "Next Stage",
    "Stop Reason",
)

DECISION_SYSTEM = """You are a senior engineer running one stage of a software delivery lifecycle.
You work only inside the workspace shown to you: a detached git worktree that
already contains a FastAPI Todo API. Paths are workspace-relative.

Reply with one JSON object and nothing else, no code fences:
{"say": "<one or two sentences you tell the user>", "path": "<workspace-relative path>"}
"""

FILE_SYSTEM = """You are a senior engineer writing one file for a software delivery lifecycle stage.
Write inside a worktree that already contains a FastAPI Todo API.

Reply with the complete file content and nothing else: no prose before or after,
no code fences, no placeholder, no diff, no comment saying the rest is unchanged.
"""

# The contract the generated package must satisfy (requirements N1-N8).
CONTRACT = """Package: notes_api, importable as `from notes_api.api import app`. FastAPI, in-memory dict store, no database.
Endpoints, all JSON:
- POST /notes            body {"title": str, "body": str, "tags": [str]} -> 201, returns the note
- GET  /notes            query limit (1..100, default 20), offset (>=0), tag, q -> 200 {"items": [...], "total": int}
- GET  /notes/{note_id}  -> 200 note, or 404 {"detail": "note not found"}
- PATCH /notes/{note_id} body may contain title, body, tags -> 200 updated note, or 404
- DELETE /notes/{note_id} -> 204, or 404
A note is {"id": uuid4 hex str, "title": str, "body": str, "tags": [str], "created_at": iso str, "updated_at": iso str}.
Validation: blank or missing title -> 422; limit outside 1..100 -> 422; unknown id -> 404.
Search q matches title or body, case-insensitive. tag matches one tag exactly.
"""

TASK_GOALS: dict[int, str] = {
    2: "Record what already exists in the workspace before proposing anything: the Todo API surface, the store, and the test layout.",
    4: "Write the current state, the target state with requirements N1-N8, and the gap analysis for a notes resource, plus security, observability, migration, risks, and open decisions.",
    6: "Write an ordered, test-first implementation plan with affected files, tests per slice, rollback, and acceptance evidence.",
    8: "Record the backlog decision: this run cannot create a public issue without approval, so write the deferral with its reason and re-entry condition.",
    12: "Write the CI workflow for the notes API: pytest, ruff check, ruff format check. Nothing is pushed and nothing is deployed.",
    13: "Write the delivery review covering coverage, security, architecture, performance, test gaps, standards, migration, and rollback, ending in exactly one decision line: Go, Conditional Go, or No-Go.",
    14: "Write the deployment preparation: target environment, image, secrets, migration order, rollback, smoke checks, stop conditions. Nothing is applied.",
    16: "Write the checkpoint with every template field, including Backlog decision, Deployment decision, and Next stage.",
}

DOC_FILES: dict[int, list[str]] = {
    2: ["docs/discovery/notes-api-discovery.md"],
    4: [
        "docs/specs/notes-api-current-state.md",
        "docs/specs/notes-api-target-state.md",
        "docs/specs/notes-api-gap-analysis.md",
    ],
    6: ["docs/plans/notes-api-implementation-plan.md"],
    8: ["docs/backlog/notes-api-backlog-decision.md"],
    12: [".github/workflows/notes-api.yml"],
    13: ["docs/reviews/notes-api-review.md"],
    14: ["docs/deploy/notes-api-deployment-plan.md"],
    16: ["docs/sdlc/notes-api-checkpoint.md"],
}

GATE_FOR_USER_ROW = {5: "Specification", 7: "Plan"}
GATE_TIMEOUT_S = 1800
GATE_AFTER_STEP = {
    8: (
        "Backlog",
        (
            "Backlog: defer the public issue and Project item — this scripted run "
            "creates no public resources; revisit when GitHub mutation is approved."
        ),
    ),
    11: (
        "Implementation review",
        "Implementation approved. Continue to test and CI/CD.",
    ),
    14: ("Deployment", "Deployment: defer — no target environment is approved."),
}
CHECKPOINT_FIELDS = ("Backlog decision:", "Deployment decision:", "Next stage:")
FENCE = re.compile(r"^```[a-zA-Z0-9_+-]*\n(.*?)\n?```$", re.DOTALL)


class EngineError(RuntimeError):
    """The engine could not produce a usable reply."""


# --------------------------------------------------------------------------- #
# Runbook parsing
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Step:
    n: int
    stage: str
    role: str
    says: str
    artifact: str
    gate: str


def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def parse_runbook(path: Path = RUNBOOK) -> tuple[str, str, list[Step], dict[str, str]]:
    """Return the entry prompt, the triage line, the steps, and the gate replies."""
    text = path.read_text(encoding="utf-8")

    entry = re.search(
        r"## Step 0 · user · entry\s*\n\n```text\n(.*?)```", text, re.DOTALL
    )
    if not entry:
        raise ValueError(f"no Step 0 entry prompt in {path}")

    triage = re.search(r"## Step 1 · assistant · triage\s*\n\n((?:>.*\n)+)", text)
    if not triage:
        raise ValueError(f"no Step 1 triage block in {path}")
    triage_text = " ".join(
        line.lstrip("> ").strip()
        for line in triage.group(1).splitlines()
        if line.strip()
    )

    table = re.search(r"## The steps\s*\n(.*?)\n## ", text, re.DOTALL)
    if not table:
        raise ValueError(f"no steps table in {path}")
    steps: list[Step] = []
    for line in table.group(1).splitlines():
        if not line.startswith("| "):
            continue
        cells = _cells(line)
        if len(cells) < 5 or not cells[0].isdigit():
            continue
        steps.append(
            Step(
                n=int(cells[0]),
                stage=cells[1],
                role="user" if cells[1].lower() == "user" else "assistant",
                says=cells[2],
                artifact=cells[3],
                gate=cells[4],
            )
        )
    if not steps:
        raise ValueError(f"no step rows parsed from {path}")

    replies: dict[str, str] = {}
    gate_table = re.search(r"## Gate replies\s*\n(.*?)\n## ", text, re.DOTALL)
    if gate_table:
        for line in gate_table.group(1).splitlines():
            if not line.startswith("| "):
                continue
            cells = _cells(line)
            if len(cells) >= 3 and "`" in cells[1]:
                replies[cells[0]] = cells[1].strip("`")
    return entry.group(1).strip(), triage_text, steps, replies


# --------------------------------------------------------------------------- #
# Engines
# --------------------------------------------------------------------------- #


def extract_json(text: str) -> dict[str, Any]:
    """Parse the first JSON object in a reply, tolerating fences and prose."""
    cleaned = text.strip()
    fence = FENCE.match(cleaned)
    if fence:
        cleaned = fence.group(1).strip()
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start < 0 or end <= start:
            raise EngineError(f"no JSON object in reply: {cleaned[:200]!r}") from None
        try:
            parsed = json.loads(cleaned[start : end + 1])
        except json.JSONDecodeError as exc:
            raise EngineError(
                f"invalid JSON in reply: {exc}: {cleaned[:200]!r}"
            ) from None
    if not isinstance(parsed, dict):
        raise EngineError(f"reply is not a JSON object: {cleaned[:200]!r}")
    return parsed


class Engine(Protocol):
    label: str
    truncated: bool

    def chat(
        self,
        system: str,
        messages: list[dict[str, str]],
        max_tokens: int,
        json_mode: bool = False,
    ) -> str:
        """Return the model reply as text."""


class OllamaEngine:
    """Local model over the Ollama chat API."""

    def __init__(
        self, model: str, host: str = "http://127.0.0.1:11434", timeout: int = 1200
    ):
        self.model = model
        self.host = host.rstrip("/")
        self.timeout = timeout
        self.label = f"ollama/{model}"
        self.truncated = False

    def chat(
        self,
        system: str,
        messages: list[dict[str, str]],
        max_tokens: int,
        json_mode: bool = False,
    ) -> str:
        payload: dict[str, Any] = {
            "model": self.model,
            "stream": False,
            "options": {"temperature": 0.2, "num_predict": max_tokens},
            "messages": [{"role": "system", "content": system}, *messages],
        }
        if json_mode:
            payload["format"] = "json"
        if self.model.startswith("qwen3"):
            payload["think"] = False
        request = urllib.request.Request(
            f"{self.host}/api/chat",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                body = json.load(response)
        except urllib.error.URLError as exc:
            raise EngineError(f"ollama unreachable at {self.host}: {exc}") from None
        self.truncated = body.get("done_reason") == "length"
        return ((body.get("message") or {}).get("content") or "").strip()


OPENCODE_GO_BASE = "https://opencode.ai/inference/go/openai/v1"
COPILOT_PROVIDERS = Path.home() / ".copilot" / "providers.json"


def opencode_go_key() -> str:
    """The OpenCode Go key from the environment, else the Copilot CLI provider entry."""
    key = os.environ.get("OPENCODE_GO_API_KEY", "")
    if key:
        return key
    providers = json.loads(COPILOT_PROVIDERS.read_text(encoding="utf-8"))
    for provider in providers.get("providers", []):
        if provider.get("name") == "ocgo" and provider.get("apiKey"):
            return str(provider["apiKey"])
    raise EngineError("no OpenCode Go key: set OPENCODE_GO_API_KEY")


class OpenCodeGoEngine:
    """OpenCode Go over its OpenAI-compatible chat completions API."""

    def __init__(
        self,
        model: str = "claude-haiku-5-5",
        api_key: str | None = None,
        base_url: str = OPENCODE_GO_BASE,
        timeout: int = 1200,
    ):
        self.model = model
        self.api_key = api_key or opencode_go_key()
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.label = f"opencode-go/{model}"
        self.truncated = False

    def chat(
        self,
        system: str,
        messages: list[dict[str, str]],
        max_tokens: int,
        json_mode: bool = False,
    ) -> str:
        payload: dict[str, Any] = {
            "model": self.model,
            "temperature": 0.2,
            # Reasoning tokens count against max_tokens, so leave room for thinking.
            "max_tokens": max(8000, 4 * max_tokens),
            "messages": [{"role": "system", "content": system}, *messages],
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        request = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(payload).encode(),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
                "User-Agent": "notes-sdlc-agent/1.0",
                "x-opencode-session": "copilot-cli-jeffl",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                body = json.load(response)
        except urllib.error.URLError as exc:
            raise EngineError(f"opencode go unreachable: {exc}") from None
        choice = (body.get("choices") or [{}])[0]
        self.truncated = choice.get("finish_reason") == "length"
        return ((choice.get("message") or {}).get("content") or "").strip()


class CopilotEngine:
    """Copilot CLI in non-interactive mode. Consumes premium quota."""

    def __init__(self, model: str = "auto", timeout: int = 1200):
        self.model = model
        self.timeout = timeout
        self.label = f"copilot/{model}"
        self.truncated = False

    def chat(
        self,
        system: str,
        messages: list[dict[str, str]],
        max_tokens: int,
        json_mode: bool = False,
    ) -> str:
        del max_tokens, json_mode
        prompt = (
            system + "\n\n" + "\n\n".join(message["content"] for message in messages)
        )
        process = subprocess.run(
            [
                "copilot",
                "-p",
                prompt,
                "--allow-all",
                "--model",
                self.model,
                "--output-format",
                "json",
            ],
            check=False,
            capture_output=True,
            text=True,
            timeout=self.timeout,
        )
        texts: list[str] = []
        for line in process.stdout.splitlines():
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            data = event.get("data") or {}
            if event.get("type") == "assistant.message" and data.get("content"):
                texts.append(str(data["content"]))
            if event.get("type") == "session.error":
                raise EngineError(str(data.get("message", "copilot session error")))
        if not texts:
            raise EngineError(
                f"no assistant message from copilot (exit {process.returncode})"
            )
        return texts[-1].strip()


# --------------------------------------------------------------------------- #
# Workspace
# --------------------------------------------------------------------------- #


@dataclass
class CommandResult:
    command: str
    code: int
    output: str

    @property
    def ok(self) -> bool:
        return self.code == 0

    def summary(self, limit: int = 400) -> str:
        text = " ".join(self.output.split())
        if len(text) > limit:
            text = text[: limit - 1] + "…"
        return f"`{self.command}` → exit {self.code}: {text}"


class Workspace:
    """The isolated worktree the run may touch."""

    def __init__(self, root: Path):
        self.root = root.resolve()

    def path_of(self, rel: str) -> Path:
        candidate = (self.root / rel).resolve()
        if candidate != self.root and self.root not in candidate.parents:
            raise ValueError(f"path escapes the worktree: {rel}")
        return candidate

    def write(self, rel: str, content: str) -> str:
        if not content.strip():
            raise ValueError(f"refusing to write an empty file: {rel}")
        target = self.path_of(rel)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content.rstrip() + "\n", encoding="utf-8")
        return f"wrote {rel} ({target.stat().st_size} bytes)"

    def read(self, rel: str, limit: int = 2500) -> str:
        target = self.path_of(rel)
        if not target.is_file():
            return f"{rel} does not exist"
        return target.read_text(encoding="utf-8")[:limit]

    def exists(self, rel: str) -> bool:
        return self.path_of(rel).is_file()

    def run(self, command: str) -> CommandResult:
        prepared = command
        for prefix in ("python", "python3"):
            if command.startswith(f"{prefix} "):
                prepared = f'"{PYTHON}" ' + command[len(prefix) + 1 :]
                break
        # Neutralise the repository addopts (video, screenshots) for generated tests.
        if "-m pytest" in prepared and "-o addopts" not in prepared:
            prepared += ' -o addopts="" -p no:cacheprovider'
        try:
            process = subprocess.run(
                prepared,
                check=False,
                shell=True,
                cwd=self.root,
                capture_output=True,
                text=True,
                timeout=420,
                env={**os.environ, "PYTHONPATH": str(self.root)},
            )
        except subprocess.TimeoutExpired:
            return CommandResult(command, 124, "timed out after 420s")
        return CommandResult(
            command, process.returncode, (process.stdout + process.stderr).strip()
        )

    def listing(self, limit: int = 40) -> str:
        skip = {
            ".git",
            "__pycache__",
            ".venv",
            ".pytest_cache",
            ".ruff_cache",
            ".campaign",
        }
        entries: list[str] = []
        for path in sorted(self.root.rglob("*")):
            parts = path.relative_to(self.root).parts
            if any(part in skip for part in parts):
                continue
            if len(entries) >= limit:
                entries.append("…")
                break
            entries.append("/".join(parts) + ("/" if path.is_dir() else ""))
        return "\n".join(entries)


# --------------------------------------------------------------------------- #
# Chat log
# --------------------------------------------------------------------------- #


ANSI = {
    "user": "\033[1;34m",
    "assistant": "\033[1;32m",
    "tool": "\033[1;33m",
    "error": "\033[1;31m",
    "gate": "\033[1;35m",
}
RESET = "\033[0m"


def render_event(event: dict[str, Any], color: bool) -> str:
    """One chat-style block: a role header, then the first lines of the text."""
    role, kind = event["role"], event["kind"]
    label = "gate" if kind == "gate" else kind if kind == "error" else role
    names = {
        "user": "You",
        "assistant": "Agent",
        "tool": "Tool",
        "error": "Error",
        "gate": "Gate",
    }
    header = (
        f"{names.get(label, label)} · {event['stage'] or 'chat'} · {event['ts']:.0f}s"
    )
    body = [line for line in event["text"].strip().splitlines() if line.strip()]
    lines = body[:6] + (["  …"] if len(body) > 6 else [])
    if color:
        style = ANSI.get(label, "")
        return "\n".join(
            [f"{style}▌ {header}{RESET}", *(f"  {line[:160]}" for line in lines)]
        )
    return "\n".join([f"> {header}", *(f"  {line[:160]}" for line in lines)])


@dataclass
class ChatLog:
    path: Path
    engine: str
    worktree: Path
    seq: int = 0
    started: float = field(default_factory=time.time)
    interactive: bool = False
    terminal: bool = False

    def __post_init__(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text("", encoding="utf-8")
        self.state("running", 0)

    def await_gate(self, step: int, stage: str, gate: str) -> str:
        """Pause at a gate until a reply arrives; return it."""
        if self.terminal:
            self.state(
                "running",
                step,
                awaiting={"step": step, "stage": stage, "gate": gate},
            )
            print(f"\n[gate:{gate}] type your reply and press Enter:", flush=True)
            text = sys.stdin.readline().strip()
            self.emit(step, stage, "user", "gate", text, gate=gate)
            return text
        answered = max((e.get("seq", 0) for e in self.events_after(-1)), default=0)
        self.state(
            "running",
            step,
            awaiting={"step": step, "stage": stage, "gate": gate},
        )
        deadline = time.time() + GATE_TIMEOUT_S
        while time.time() < deadline:
            for event in self.events_after(answered):
                if event.get("kind") == "gate":
                    self.state("running", step)
                    return str(event.get("text", ""))
            time.sleep(0.5)
        raise TimeoutError(f"no reply for gate '{gate}' within {GATE_TIMEOUT_S}s")

    def events_after(self, seq: int) -> list[dict[str, Any]]:
        events: list[dict[str, Any]] = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if event.get("seq", 0) > seq:
                events.append(event)
        return events

    def emit(
        self, step: int, stage: str, role: str, kind: str, text: str, **extra: Any
    ) -> None:
        self.seq += 1
        event = {
            "seq": self.seq,
            "step": step,
            "stage": stage,
            "role": role,
            "kind": kind,
            "text": text,
            "ts": round(time.time() - self.started, 2),
            **extra,
        }
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event) + "\n")
        print(render_event(event, sys.stdout.isatty()), flush=True)

    def state(self, status: str, step: int, **extra: Any) -> None:
        payload = {
            "status": status,
            "step": step,
            "engine": self.engine,
            "worktree": str(self.worktree),
            "elapsed": round(time.time() - self.started, 1),
            **extra,
        }
        self.path.with_suffix(".state.json").write_text(
            json.dumps(payload), encoding="utf-8"
        )


# --------------------------------------------------------------------------- #
# Runner
# --------------------------------------------------------------------------- #


@dataclass
class Evidence:
    files: list[str] = field(default_factory=list)
    commands: list[str] = field(default_factory=list)

    def add(self, item: str) -> None:
        if item not in self.commands:
            self.commands.append(item)

    def render(self) -> str:
        lines = [f"- `{item}`" for item in self.files] + [
            f"- {item}" for item in self.commands
        ]
        return "\n".join(lines) if lines else "- no artifact recorded"


class Runner:
    def __init__(self, engine: Engine, workspace: Workspace, log: ChatLog):
        self.engine = engine
        self.workspace = workspace
        self.log = log
        self.evidence = Evidence()
        self.tests: dict[str, Any] = {}

    # -- chat helpers ---------------------------------------------------- #

    def say(self, step: Step, text: str) -> None:
        self.log.emit(step.n, step.stage, "assistant", "message", text)

    def tool(self, step: Step, name: str, text: str, **extra: Any) -> None:
        self.log.emit(step.n, step.stage, "tool", "tool", text, tool=name, **extra)

    def error(self, step: Step, text: str) -> None:
        self.log.emit(step.n, step.stage, "assistant", "error", text)

    @staticmethod
    def show(result: CommandResult, limit: int = 1500) -> str:
        """The command line and the tail of its real output, as a fenced block."""
        output = result.output.strip()
        if len(output) > limit:
            output = "…" + output[-limit:]
        return f"`{result.command}` → exit {result.code}\n\n```text\n{output}\n```"

    def report(
        self, step: Step, outcome: str, artifact: str, remaining: str, next_stage: str
    ) -> str:
        """The eight headings the skill requires at every stop."""
        gate = step.gate.replace("**", "").strip()
        stop = (
            f"stopped — {gate}"
            if gate.lower().startswith("stop")
            else "no gate on this stage"
        )
        blocks = {
            "Stage": f"{step.n} · {step.stage}",
            "Feature": FEATURE,
            "Outcome": outcome,
            "Evidence": self.evidence.render(),
            "Artifact": artifact,
            "Remaining Decisions": remaining,
            "Next Stage": next_stage,
            "Stop Reason": stop,
        }
        return "\n".join(f"## {name}\n{blocks[name]}" for name in HEADINGS)

    # -- model driving --------------------------------------------------- #

    def decide(self, prompt: str, fallback: str) -> str:
        """Ask for one short JSON decision and return the path it names."""
        reply = self.engine.chat(
            DECISION_SYSTEM, [{"role": "user", "content": prompt}], 320, json_mode=True
        )
        action = extract_json(reply)
        said = str(action.get("say") or "").strip()
        if said:
            self.log.emit(0, "", "tool", "note", said)
        return str(action.get("path") or fallback).strip()

    def body(self, prompt: str, max_tokens: int) -> str:
        text = self.engine.chat(
            FILE_SYSTEM, [{"role": "user", "content": prompt}], max_tokens
        )
        fence = FENCE.match(text.strip())
        return (fence.group(1) if fence else text).strip()

    def produce(
        self, step: Step, goal: str, rel: str, max_tokens: int = 2600, attempts: int = 3
    ) -> bool:
        """Ask for one file until it lands on disk and parses."""
        for attempt in range(attempts):
            self.log.state("running", step.n)
            prompt = (
                f"Stage {step.n} · {step.stage}.\nGoal: {goal}\n\n"
                f"Write the complete content of `{rel}`.\n\n"
                f"Workspace files:\n{self.workspace.listing()}\n"
            )
            if attempt and self.workspace.exists(rel):
                prompt += f"\nCurrent content of `{rel}`:\n{self.workspace.read(rel)}\n"
            text = self.body(prompt, max_tokens + attempt * 1500)
            if self.engine.truncated:
                self.tool(
                    step,
                    "produce",
                    f"{rel}: reply hit the token limit, retrying with more room",
                    path=rel,
                )
                continue
            if not text:
                continue
            if rel.endswith(".py"):
                try:
                    ast.parse(text)
                except SyntaxError as exc:
                    self.tool(
                        step,
                        "produce",
                        f"{rel}: syntax error on attempt {attempt + 1} — {exc.msg} (line {exc.lineno})",
                        path=rel,
                    )
                    continue
            moved = self.workspace.write(rel, text)
            lang = "python" if rel.endswith(".py") else ""
            self.tool(
                step,
                "write_file",
                f"wrote `{moved}`\n\n```{lang}\n{text.rstrip()}\n```",
                path=rel,
            )
            self.evidence.files.append(
                f"{rel} ({self.workspace.path_of(rel).stat().st_size} bytes)"
            )
            return True
        if self.workspace.exists(rel):
            self.tool(
                step, "produce", f"{rel}: kept the last content that parsed", path=rel
            )
            return True
        self.error(step, f"could not produce {rel}")
        return False

    def document(self, step: Step) -> list[str]:
        goal = TASK_GOALS[step.n]
        made = [
            rel
            for rel in DOC_FILES[step.n]
            if self.produce(step, goal, rel, max_tokens=2600, attempts=4)
        ]
        missing = [rel for rel in DOC_FILES[step.n] if rel not in made]
        body = self.report(
            step,
            "Artifacts written during the run and verified on disk."
            if made
            else "Artifact production failed.",
            ", ".join(f"`{item}`" for item in made) or "none",
            "the open decisions recorded inside the artifact",
            self.next_of(step),
        )
        self.say(step, f"{step.says}\n\n{body}")
        return missing

    def measured(
        self, step: Step, outcome: str, remaining: str, next_stage: str
    ) -> None:
        body = self.report(step, outcome, self.evidence.render(), remaining, next_stage)
        self.say(step, f"{step.says}\n\n{body}")

    def next_of(self, step: Step) -> str:
        return "closeout" if step.n >= 16 else "the next runbook step"

    # -- implementation -------------------------------------------------- #

    def implement(self, step: Step) -> None:
        goal = (
            "Implement the notes API test-first. The test module comes first and must fail before "
            "the package exists, then the package makes it pass. " + CONTRACT
        )
        self.produce(step, goal, "tests/test_notes_api.py", max_tokens=5000)

        red = self.run_tests()
        self.tool(
            step,
            "run_tests",
            f"red first\n\n{self.show(red)}",
            command="python -m pytest",
            code=red.code,
        )

        self.workspace.write("notes_api/__init__.py", '"""Notes API package."""')
        self.tool(
            step,
            "write_file",
            "wrote notes_api/__init__.py (26 bytes)",
            path="notes_api/__init__.py",
        )
        for rel in ("notes_api/store.py", "notes_api/api.py"):
            self.produce(step, goal, rel, max_tokens=6000)

        green = red
        for attempt in range(4):
            green = self.run_tests()
            self.tool(
                step,
                "run_tests",
                f"attempt {attempt + 1}\n\n{self.show(green)}",
                command="python -m pytest",
                code=green.code,
            )
            if green.ok or not self.repair(step, green.output):
                break
        self.tests["implementation"] = {
            "code": green.code,
            "output": green.output[-2000:],
        }
        self.evidence.add(
            f"`pytest -q tests/test_notes_api.py` → exit {green.code} ({'green' if green.ok else 'red'})"
        )

        body = self.report(
            step,
            "Notes API written test-first in the worktree; the generated suite "
            + ("passes." if green.ok else "is still red."),
            "`notes_api/{__init__,store,api}.py`, `tests/test_notes_api.py`",
            "persistence and ownership remain recorded open decisions",
            "Stage 6 · Test",
        )
        self.say(step, f"{step.says}\n\n{body}")

    def repair(self, step: Step, failure: str) -> bool:
        choices = ("notes_api/store.py", "notes_api/api.py", "tests/test_notes_api.py")
        target = self.decide(
            "The generated notes API tests fail. Choose the ONE file to rewrite.\n\n"
            "Candidates: " + ", ".join(choices) + "\n\n"
            f"pytest output:\n{failure[-1200:]}\n\n"
            'Reply {"say": "<one short sentence>", "path": "<file to rewrite>"}',
            "notes_api/api.py",
        )
        if target not in choices:
            target = "notes_api/api.py"
        self.tool(step, "repair", f"repair target: {target}", path=target)
        self.produce(
            step,
            "Fix the failure and return the complete corrected file. " + CONTRACT,
            target,
            max_tokens=6000,
            attempts=2,
        )
        return True

    def run_tests(self) -> CommandResult:
        return self.workspace.run("python -m pytest -q tests/test_notes_api.py")


def run(
    engine: Engine, workspace: Workspace, log: ChatLog, only: set[int] | None = None
) -> int:
    entry, triage, steps, replies = parse_runbook()
    runner = Runner(engine, workspace, log)

    log.emit(0, "entry", "user", "message", entry)
    log.emit(
        1,
        "triage",
        "assistant",
        "message",
        f"{triage}\n\n_engine: {engine.label}; worktree: {workspace.root}_",
    )

    started = time.time()
    missing_docs: list[str] = []
    for step in steps:
        if step.n < 2 or (only and step.n not in only):
            continue
        log.state("running", step.n)

        if step.role == "user":
            gate = GATE_FOR_USER_ROW.get(step.n, "Approval")
            if log.interactive:
                log.await_gate(step.n, step.stage, gate)
            else:
                log.emit(
                    step.n,
                    step.stage,
                    "user",
                    "gate",
                    replies.get(gate, "Approve; continue."),
                    gate=gate,
                )
            continue

        if step.n in DOC_FILES:
            missing_docs.extend(runner.document(step))
        elif step.n == 3:
            runner.measured(
                step,
                "Existing API surface, store, and tests read before any proposal.",
                "id scheme, ownership, and pagination defaults recorded for the specification gate",
                "Stage 2 · Specify",
            )
        elif step.n == 9:
            runner.evidence.add(
                "`gh project item-list 2 --owner jeff-gitcode` → not run: no item exists"
            )
            runner.measured(
                step,
                "No Project item exists, so no card transition was attempted and none is claimed.",
                "the Kanban route stays unstarted until a ticket exists",
                "Stage 5 · Implement",
            )
        elif step.n == 10:
            runner.implement(step)
        elif step.n == 11:
            implementation = runner.run_tests()
            workspace.run(
                "python -m ruff check --fix --unsafe-fixes --quiet notes_api tests/test_notes_api.py"
            )
            workspace.run(
                "python -m ruff format --quiet notes_api tests/test_notes_api.py"
            )
            lint = workspace.run(
                "python -m ruff check notes_api tests/test_notes_api.py"
            )
            runner.tool(
                step,
                "run_tests",
                implementation.summary(400),
                command="python -m pytest",
                code=implementation.code,
            )
            runner.tool(
                step,
                "run_lint",
                lint.summary(400),
                command="python -m ruff check",
                code=lint.code,
            )
            runner.tests["acceptance"] = {
                "code": implementation.code,
                "output": implementation.output[-2000:],
            }
            runner.measured(
                step,
                "Focused suite and lint run against the generated package; the command output above is the evidence.",
                "security review of stored user text stays an open decision",
                "Stage 7 · CI/CD",
            )
        elif step.n == 15:
            disposition = (
                "Deployment decision: deferred — local POC only, no target environment approved; "
                "revisit when a host and image registry are approved"
            )
            runner.evidence.add(disposition)
            runner.measured(
                step,
                "Nothing was published and nothing was applied.",
                disposition,
                "Closeout",
            )
        elif step.n == 16:
            runner.document(step)
            checkpoint = workspace.path_of("docs/sdlc/notes-api-checkpoint.md")
            text = (
                checkpoint.read_text(encoding="utf-8") if checkpoint.is_file() else ""
            )
            missing = [name for name in CHECKPOINT_FIELDS if name not in text]
            if missing:
                runner.error(step, f"checkpoint missing: {', '.join(missing)}")
            else:
                runner.tool(
                    step,
                    "checkpoint verified: Backlog decision, Deployment decision, Next stage present",
                )
        else:
            runner.measured(
                step, "Stage executed.", "none recorded", "the next runbook step"
            )

        injected = GATE_AFTER_STEP.get(step.n)
        if injected:
            gate_name, reply = injected
            if log.interactive:
                log.await_gate(step.n, step.stage, gate_name)
            else:
                log.emit(
                    step.n,
                    step.stage,
                    "user",
                    "gate",
                    reply,
                    gate=gate_name,
                )

    if missing_docs:
        log.state(
            "failed",
            16,
            seconds=round(time.time() - started, 1),
            missing=missing_docs,
        )
        return 1
    log.state("done", 16, seconds=round(time.time() - started, 1), tests=runner.tests)
    return 0 if runner.tests.get("acceptance", {}).get("code", 0) == 0 else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--engine",
        choices=("opencode-go", "ollama", "copilot"),
        default="opencode-go",
    )
    parser.add_argument(
        "--model",
        default=None,
        help=(
            "engine model (default: claude-haiku-5-5 for opencode-go, "
            "gemma4:e4b for ollama, auto for copilot)"
        ),
    )
    parser.add_argument(
        "--worktree",
        type=Path,
        required=True,
        help="isolated workspace the run may modify",
    )
    parser.add_argument(
        "--log", type=Path, required=True, help="chat event log (JSONL)"
    )
    parser.add_argument(
        "--only", default="", help="comma-separated step numbers (debugging)"
    )
    parser.add_argument(
        "--interactive",
        action="store_true",
        help="pause at each gate until a reply is typed in the chat UI",
    )
    parser.add_argument(
        "--terminal",
        action="store_true",
        help="pause at each gate and read the reply from this terminal's stdin",
    )
    args = parser.parse_args(argv)

    if not args.worktree.is_dir():
        parser.error(f"worktree does not exist: {args.worktree}")

    engine: Engine
    if args.engine == "opencode-go":
        engine = OpenCodeGoEngine(args.model or "claude-haiku-5-5")
    elif args.engine == "ollama":
        engine = OllamaEngine(args.model or "gemma4:e4b")
    else:
        engine = CopilotEngine(args.model or "auto")
    only = {int(n) for n in args.only.split(",") if n.strip().isdigit()} or None
    log = ChatLog(
        args.log,
        engine.label,
        args.worktree,
        interactive=args.interactive or args.terminal,
        terminal=args.terminal,
    )
    try:
        return run(engine, Workspace(args.worktree), log, only)
    except Exception as exc:
        log.emit(99, "run", "assistant", "error", f"{type(exc).__name__}: {exc}")
        log.state("failed", 99, error=str(exc))
        raise


if __name__ == "__main__":
    raise SystemExit(main())
